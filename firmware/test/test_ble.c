/* the Bluetooth setup link's plain-C side (core/hifi_ble.c; hifi-site's BLE.md) */
#include <stdlib.h>

#include "check.h"
#include "hifi_ble.h"
#include "hifi_json.h"
#include "hifi_remote.h"

/* The page's side of tx: frames back into a line. Returns the line's length,
 * or -1 on a sequence that skips, a frame after the last, or no last frame. */
static int unframe(const uint8_t frames[][256], const size_t *lens, int nf, char *out, size_t cap) {
	size_t n = 0;
	for (int i = 0; i < nf; i++) {
		if (lens[i] < 1) return -1;
		if ((frames[i][0] & 0x7f) != (i & 0x7f)) return -1;
		bool last = frames[i][0] & HIFI_BLE_FRAME_LAST;
		if (last != (i == nf - 1)) return -1;
		if (n + lens[i] - 1 > cap) return -1;
		memcpy(out + n, frames[i] + 1, lens[i] - 1);
		n += lens[i] - 1;
	}
	return nf ? (int) n : -1;
}

static uint8_t fr[1200][256];
static size_t frl[1200];

static int send_all(const char *line, size_t len, uint16_t mtu, size_t cap) {
	hifi_ble_tx_t t;
	hifi_ble_tx_start(&t, line, len);
	int nf = 0;
	size_t n;
	while (nf < 1200 && (n = hifi_ble_tx_next(&t, mtu, fr[nf], cap)) > 0) frl[nf++] = n;
	return nf;
}

static void test_tx(void) {
	static char line[20000], back[20000];
	for (size_t i = 0; i < sizeof(line); i++) line[i] = (char) ('a' + i % 26);

	/* a short line: one frame, seq 0, last */
	CHECK(send_all("{\"t\":\"reply\"}", 13, 23, 256) == 1);
	CHECK(frl[0] == 14 && fr[0][0] == 0x80);

	/* at MTU 23 each frame is at most 20 bytes, 19 of them data */
	int nf = send_all(line, 100, 23, 256);
	CHECK(nf == 6); /* 19*5 = 95, then 5 */
	for (int i = 0; i < nf; i++) CHECK(frl[i] <= 20);
	CHECK(fr[0][0] == 0 && fr[4][0] == 4 && fr[5][0] == (0x80 | 5));
	CHECK(unframe(fr, frl, nf, back, sizeof(back)) == 100 && !memcmp(back, line, 100));

	/* exactly fills frames: no empty frame after it */
	nf = send_all(line, 38, 23, 256);
	CHECK(nf == 2 && frl[1] == 20 && fr[1][0] == 0x81);

	/* MTU 247: 243 data bytes a frame; a scan reply of several frames */
	nf = send_all(line, 2000, 247, 256);
	CHECK(nf == 9); /* 243*8 = 1944, then 56 */
	for (int i = 0; i < nf; i++) CHECK(frl[i] <= 244);
	CHECK(unframe(fr, frl, nf, back, sizeof(back)) == 2000 && !memcmp(back, line, 2000));

	/* the sequence wraps at 128 */
	nf = send_all(line, 19 * 130, 23, 256);
	CHECK(nf == 130);
	CHECK(fr[127][0] == 127 && fr[128][0] == 0 && fr[129][0] == (0x80 | 1));
	CHECK(unframe(fr, frl, nf, back, sizeof(back)) == 19 * 130 && !memcmp(back, line, 19 * 130));

	/* an MTU under 23 counts as 23; a cap under MTU - 3 bounds the frame */
	nf = send_all(line, 40, 5, 256);
	CHECK(nf == 3 && frl[0] == 20);
	nf = send_all(line, 40, 247, 11);
	CHECK(nf == 4 && frl[0] == 11 && frl[3] == 11);
	CHECK(send_all(line, 40, 247, 1) == 0); /* no room for a byte */

	/* an empty line is one header-only frame */
	nf = send_all("", 0, 23, 256);
	CHECK(nf == 1 && frl[0] == 1 && fr[0][0] == 0x80);

	/* the page drops a line whose sequence skips */
	nf = send_all(line, 100, 23, 256);
	fr[2][0] = 3;
	CHECK(unframe(fr, frl, nf, back, sizeof(back)) == -1);
}

static void test_rx(void) {
	hifi_ble_rx_t rx;
	hifi_ble_rx_reset(&rx);
	static uint8_t big[600];
	for (size_t i = 0; i < sizeof(big); i++) big[i] = (uint8_t) ('A' + i % 26);

	/* a plain write is the whole line */
	CHECK(hifi_ble_rx_write(&rx, (const uint8_t *) "{\"t\":\"hello\"}", 13) == HIFI_BLE_RX_OK);
	CHECK(rx.len == 13 && !strcmp(rx.buf, "{\"t\":\"hello\"}") && !rx.prep);
	CHECK(hifi_ble_rx_write(&rx, big, 512) == HIFI_BLE_RX_OK && rx.len == 512 && rx.buf[512] == 0);
	CHECK(hifi_ble_rx_write(&rx, big, 513) == HIFI_BLE_RX_LEN && rx.len == 0);

	/* a long write: prepares at the offsets so far, then execute */
	CHECK(hifi_ble_rx_prep(&rx, 0, big, 18) == HIFI_BLE_RX_OK);
	CHECK(hifi_ble_rx_prep(&rx, 18, big + 18, 18) == HIFI_BLE_RX_OK);
	CHECK(hifi_ble_rx_prep(&rx, 36, big + 36, 4) == HIFI_BLE_RX_OK);
	CHECK(hifi_ble_rx_exec(&rx, true));
	CHECK(rx.len == 40 && !memcmp(rx.buf, big, 40) && rx.buf[40] == 0 && !rx.prep);

	/* up to 512 in pieces of 18 (MTU 23: 23 - 5) */
	size_t off = 0;
	bool ok = true;
	while (off < 512) {
		size_t n = 512 - off < 18 ? 512 - off : 18;
		ok &= hifi_ble_rx_prep(&rx, (uint16_t) off, big + off, n) == HIFI_BLE_RX_OK;
		off += n;
	}
	CHECK(ok && hifi_ble_rx_exec(&rx, true) && rx.len == 512 && !memcmp(rx.buf, big, 512));

	/* past 512: refused at once, buffer dropped */
	off = 0;
	ok = true;
	while (off + 18 <= 504) {
		ok &= hifi_ble_rx_prep(&rx, (uint16_t) off, big + off, 18) == HIFI_BLE_RX_OK;
		off += 18;
	}
	CHECK(ok && off == 504);
	CHECK(hifi_ble_rx_prep(&rx, (uint16_t) off, big + off, 9) == HIFI_BLE_RX_LEN);
	CHECK(rx.len == 0 && !rx.prep);
	CHECK(!hifi_ble_rx_exec(&rx, true)); /* nothing gathered */

	/* a wrong offset: refused, dropped; a gap and a repeat alike */
	CHECK(hifi_ble_rx_prep(&rx, 0, big, 18) == HIFI_BLE_RX_OK);
	CHECK(hifi_ble_rx_prep(&rx, 20, big + 20, 18) == HIFI_BLE_RX_OFFSET && !rx.prep && rx.len == 0);
	CHECK(hifi_ble_rx_prep(&rx, 0, big, 18) == HIFI_BLE_RX_OK);
	CHECK(hifi_ble_rx_prep(&rx, 0, big, 18) == HIFI_BLE_RX_OFFSET);
	CHECK(hifi_ble_rx_prep(&rx, 5, big, 18) == HIFI_BLE_RX_OFFSET); /* a first prepare not at 0 */
	CHECK(!hifi_ble_rx_exec(&rx, true));

	/* a cancel drops the line */
	CHECK(hifi_ble_rx_prep(&rx, 0, big, 18) == HIFI_BLE_RX_OK);
	CHECK(!hifi_ble_rx_exec(&rx, false) && rx.len == 0 && !rx.prep);
	/* then a new long write starts clean */
	CHECK(hifi_ble_rx_prep(&rx, 0, big + 1, 3) == HIFI_BLE_RX_OK && hifi_ble_rx_exec(&rx, true));
	CHECK(rx.len == 3 && !memcmp(rx.buf, big + 1, 3));

	/* a link drop mid-write: reset drops it; the next execute finds nothing */
	CHECK(hifi_ble_rx_prep(&rx, 0, big, 18) == HIFI_BLE_RX_OK);
	hifi_ble_rx_reset(&rx);
	CHECK(!hifi_ble_rx_exec(&rx, true) && rx.len == 0);

	/* a plain write in the middle of a long one drops the long one */
	CHECK(hifi_ble_rx_prep(&rx, 0, big, 18) == HIFI_BLE_RX_OK);
	CHECK(hifi_ble_rx_write(&rx, (const uint8_t *) "x", 1) == HIFI_BLE_RX_OK && rx.len == 1 && !rx.prep);
	CHECK(!hifi_ble_rx_exec(&rx, true));
}

static void test_info(void) {
	char out[512];
	const char *nonce = "00112233445566778899aabbccddeeff";
	hifi_ble_info_t in = {.dev = "a0b1c2d3e4f5", .model = "lite", .name = "Kitchen", .fw = "1.4.2-lite",
			      .owner = false, .window = true, .relay = false, .wifi = HIFI_BLE_WIFI_NONE, .nonce = nonce};
	int n = hifi_ble_info_json(&in, out, sizeof(out));
	CHECK(n > 0 && (size_t) n == strlen(out) && n <= HIFI_BLE_INFO_MAX);
	CHECK_STR(out, "{\"v\":1,\"dev\":\"a0b1c2d3e4f5\",\"model\":\"lite\",\"name\":\"Kitchen\",\"fw\":\"1.4.2-lite\","
		       "\"owner\":false,\"window\":true,\"wifi\":{\"state\":\"none\"},\"relay\":false,"
		       "\"nonce\":\"00112233445566778899aabbccddeeff\"}");
	CHECK(hj_valid_object(out));

	/* joining, then failed with a reason; the reason only with fail */
	in.wifi = HIFI_BLE_WIFI_JOINING;
	in.ssid = "Home \"5G\"";
	in.reason = "auth";
	CHECK(hifi_ble_info_json(&in, out, sizeof(out)) > 0);
	CHECK_HAS(out, "\"wifi\":{\"state\":\"joining\",\"ssid\":\"Home \\\"5G\\\"\"}");
	in.wifi = HIFI_BLE_WIFI_FAIL;
	CHECK(hifi_ble_info_json(&in, out, sizeof(out)) > 0);
	CHECK_HAS(out, "\"state\":\"fail\",\"ssid\":\"Home \\\"5G\\\"\",\"reason\":\"auth\"}");
	in.wifi = HIFI_BLE_WIFI_STA;
	in.relay = in.owner = true;
	CHECK(hifi_ble_info_json(&in, out, sizeof(out)) > 0);
	CHECK_HAS(out, "\"state\":\"sta\"");
	CHECK(!strstr(out, "reason"));
	CHECK_HAS(out, "\"owner\":true");
	CHECK_HAS(out, "\"relay\":true");

	/* the worst case stays within 400: 32 control bytes in the ssid and a long
	 * name escape to 6 bytes each; the ssid goes first, then the name */
	char ssid[33], name[65];
	memset(ssid, 1, 32);
	ssid[32] = 0;
	memset(name, 2, 64);
	name[64] = 0;
	in.ssid = ssid;
	in.name = name;
	n = hifi_ble_info_json(&in, out, sizeof(out));
	CHECK(n > 0 && n <= HIFI_BLE_INFO_MAX && hj_valid_object(out));
	CHECK(!strstr(out, "\"ssid\""));
	CHECK_HAS(out, "\"name\":\"\"");
	CHECK_HAS(out, nonce);
	/* a name that fits stays when only the ssid had to go */
	name[30] = 0;
	n = hifi_ble_info_json(&in, out, sizeof(out));
	CHECK(n > 0 && n <= HIFI_BLE_INFO_MAX && !strstr(out, "\"ssid\""));
	CHECK_HAS(out, "\"name\":\"\\u0002\\u0002");
	/* a short name and the escaped ssid both fit */
	in.name = "Den";
	n = hifi_ble_info_json(&in, out, sizeof(out));
	CHECK(n > 0 && n <= HIFI_BLE_INFO_MAX && strstr(out, "\"ssid\":\"\\u0001"));
	CHECK_HAS(out, "\"name\":\"Den\"");
	/* a plain 32-byte ssid fits */
	memset(ssid, 'w', 32);
	n = hifi_ble_info_json(&in, out, sizeof(out));
	CHECK(n > 0 && strstr(out, "\"ssid\":\"wwwwwwwwwwwwwwwwwwwwwwwwwwwwwwww\""));
	/* a cap too small: -1, and out empty */
	CHECK(hifi_ble_info_json(&in, out, 50) == -1 && out[0] == 0);
	/* NULL fields are empty strings, never a crash */
	hifi_ble_info_t none = {0};
	CHECK(hifi_ble_info_json(&none, out, sizeof(out)) > 0 && hj_valid_object(out));

	/* the snapshot: a long read served from the copy made at offset 0, so a
	 * change between read blobs can't tear it */
	hifi_ble_snap_t s = {0};
	const char *p;
	size_t pn;
	CHECK(!hifi_ble_snap_read(&s, 0, 23, &p, &pn)); /* no copy yet */
	in = (hifi_ble_info_t){.dev = "a0b1c2d3e4f5", .model = "lite", .name = "Kitchen", .fw = "1.4.2-lite",
			       .wifi = HIFI_BLE_WIFI_JOINING, .ssid = "Home", .nonce = nonce};
	n = hifi_ble_info_json(&in, s.buf, sizeof(s.buf));
	CHECK(n > 0);
	s.len = (size_t) n;
	s.have = true;
	char first[512];
	memcpy(first, s.buf, s.len + 1);
	char got[512];
	size_t gn = 0;
	CHECK(hifi_ble_snap_read(&s, 0, 23, &p, &pn) && pn == 22);
	memcpy(got, p, pn);
	gn = pn;
	/* the state changes mid-read; the board doesn't rebuild past offset 0 */
	in.wifi = HIFI_BLE_WIFI_STA;
	while (gn < s.len) {
		CHECK(hifi_ble_snap_read(&s, (uint16_t) gn, 23, &p, &pn) && pn > 0 && pn <= 22);
		memcpy(got + gn, p, pn);
		gn += pn;
	}
	got[gn] = 0;
	CHECK_STR(got, first);
	CHECK(hifi_ble_snap_read(&s, (uint16_t) s.len, 23, &p, &pn) && pn == 0); /* the end: empty */
	CHECK(!hifi_ble_snap_read(&s, (uint16_t) (s.len + 1), 23, &p, &pn));   /* past it */
	CHECK(hifi_ble_snap_read(&s, 0, 512, &p, &pn) && pn == s.len);
}

static void test_link(void) {
	uint8_t r1[16], r2[16];
	for (int i = 0; i < 16; i++) {
		r1[i] = (uint8_t) (i * 17);
		r2[i] = (uint8_t) (255 - i);
	}
	char hx[33];
	hifi_ble_nonce_hex(r1, hx);
	CHECK_STR(hx, "00112233445566778899aabbccddeeff");

	/* line kinds */
	CHECK(hifi_ble_line_kind("{\"t\":\"hello\"}", 13) == HIFI_BLE_LINE_HELLO);
	CHECK(hifi_ble_line_kind("{ \"t\" : \"hello\" }", 17) == HIFI_BLE_LINE_HELLO);
	CHECK(hifi_ble_line_kind("{\"t\":\"hellox\"}", 14) == HIFI_BLE_LINE_CMD);
	CHECK(hifi_ble_line_kind("{\"t\":\"hello\"", 12) == HIFI_BLE_LINE_CMD);
	CHECK(hifi_ble_line_kind("{\"t\":\"hello\"}\0x", 15) == HIFI_BLE_LINE_CMD);
	const char *pair = "{\"id\":1,\"pair\":\"" "0011223344556677889900112233445566778899001122334455667788990011" "\",\"code\":\"123456\"}";
	CHECK(hifi_ble_line_kind(pair, strlen(pair)) == HIFI_BLE_LINE_PAIR);
	CHECK(hifi_ble_line_kind("{\"v\":1,\"n\":\"x\"}\nsig", 19) == HIFI_BLE_LINE_CMD);
	CHECK(hifi_ble_line_kind("", 0) == HIFI_BLE_LINE_CMD);

	hifi_ble_link_t l = {0};
	CHECK(hifi_ble_link_check(&l, 1000, true) == HIFI_BLE_KEEP); /* no link */

	/* a link that sends nothing valid is dropped at 10 s */
	hifi_ble_link_up(&l, 1000, r1);
	CHECK(l.up && !strcmp(l.nonce, "00112233445566778899aabbccddeeff"));
	hifi_ble_link_write(&l, 5000);
	hifi_ble_link_result(&l, HIFI_BLE_LINE_PAIR, 403); /* a refused pair isn't valid */
	hifi_ble_link_result(&l, HIFI_BLE_LINE_CMD, 401);
	CHECK(hifi_ble_link_check(&l, 10999, true) == HIFI_BLE_KEEP);
	CHECK(hifi_ble_link_check(&l, 11000, true) == HIFI_BLE_DROP_NO_LINE);

	/* a taken pair line keeps it; then the idle drop after 2 min with no write */
	hifi_ble_link_up(&l, 1000, r1);
	hifi_ble_link_write(&l, 3000);
	hifi_ble_link_result(&l, HIFI_BLE_LINE_PAIR, 202);
	CHECK(l.valid && !l.owner_in);
	CHECK(hifi_ble_link_check(&l, 60000, true) == HIFI_BLE_KEEP);
	CHECK(hifi_ble_link_check(&l, 3000 + HIFI_BLE_IDLE_MS - 1, true) == HIFI_BLE_KEEP);
	CHECK(hifi_ble_link_check(&l, 3000 + HIFI_BLE_IDLE_MS, true) == HIFI_BLE_DROP_IDLE);
	/* with no owner signed in, the end of setup mode drops it */
	CHECK(hifi_ble_link_check(&l, 4000, false) == HIFI_BLE_DROP_SETUP);
	/* an owner's command signs in: setup's end no longer drops it */
	hifi_ble_link_result(&l, HIFI_BLE_LINE_CMD, 200);
	CHECK(l.owner_in && hifi_ble_link_check(&l, 4000, false) == HIFI_BLE_KEEP);
	CHECK(hifi_ble_link_check(&l, 3000 + HIFI_BLE_IDLE_MS, false) == HIFI_BLE_DROP_IDLE);

	/* the code route: a hello gives the person time to look and say yes, once */
	hifi_ble_link_up(&l, 1000, r2);
	CHECK(strcmp(l.nonce, hx) != 0); /* a new link, a new nonce */
	CHECK(hifi_ble_link_hello(&l, 2000));
	CHECK(hifi_ble_link_check(&l, 11000, true) == HIFI_BLE_KEEP);
	CHECK(!hifi_ble_link_hello(&l, 50000)); /* the second hello neither blinks nor extends */
	hifi_ble_link_write(&l, 50000);
	CHECK(hifi_ble_link_check(&l, 2000 + HIFI_BLE_CONFIRM_MS - 1, true) == HIFI_BLE_KEEP);
	CHECK(hifi_ble_link_check(&l, 2000 + HIFI_BLE_CONFIRM_MS, true) == HIFI_BLE_DROP_NO_LINE);
	/* a hello after a valid line still blinks once but moves nothing */
	hifi_ble_link_up(&l, 1000, r2);
	hifi_ble_link_result(&l, HIFI_BLE_LINE_PAIR, 200);
	uint64_t dl = l.deadline_ms;
	CHECK(hifi_ble_link_hello(&l, 3000) && l.deadline_ms == dl);

	/* a new setup mode under a live link: a new nonce, the rest kept */
	hifi_ble_link_renonce(&l, r1);
	CHECK(!strcmp(l.nonce, hx) && l.valid);

	/* down: everything forgotten; results and writes on no link change nothing */
	hifi_ble_link_down(&l);
	CHECK(!l.up && !l.valid && l.nonce[0] == 0);
	hifi_ble_link_result(&l, HIFI_BLE_LINE_CMD, 200);
	hifi_ble_link_write(&l, 9);
	CHECK(!l.owner_in && l.last_write_ms == 0 && !hifi_ble_link_hello(&l, 1));
}

static void test_setup(void) {
	hifi_ble_setup_t s;
	/* Wi-Fi saved and no flag: off, and a check keeps it off */
	hifi_ble_setup_boot(&s, 0, true, false);
	CHECK(!s.on && !hifi_ble_setup_check(&s, 1000, false, false, false));

	/* no Wi-Fi saved: on until the relay is reached */
	hifi_ble_setup_boot(&s, 0, false, false);
	CHECK(s.on && !s.by_hold);
	CHECK(hifi_ble_setup_check(&s, 60000, true, true, false));
	CHECK(!hifi_ble_setup_check(&s, 61000, true, true, true));
	/* or 15 min with no link, counted from the last link's end */
	hifi_ble_setup_boot(&s, 0, false, false);
	CHECK(hifi_ble_setup_check(&s, HIFI_BLE_SETUP_IDLE_MS - 1, false, false, false));
	hifi_ble_setup_boot(&s, 0, false, false);
	CHECK(hifi_ble_setup_check(&s, HIFI_BLE_SETUP_IDLE_MS + 5, true, false, false)); /* a link is up */
	hifi_ble_setup_link_down(&s, HIFI_BLE_SETUP_IDLE_MS + 5);
	CHECK(hifi_ble_setup_check(&s, 2 * HIFI_BLE_SETUP_IDLE_MS, false, false, false));
	CHECK(!hifi_ble_setup_check(&s, 2 * HIFI_BLE_SETUP_IDLE_MS + 5, false, false, false));
	hifi_ble_setup_boot(&s, 0, false, false);
	CHECK(!hifi_ble_setup_check(&s, HIFI_BLE_SETUP_IDLE_MS, false, false, false));
	/* a power-up starts it again */
	hifi_ble_setup_boot(&s, 0, false, false);
	CHECK(s.on);

	/* the hold's boot flag on a board with Wi-Fi: on for the window and take time */
	CHECK(HIFI_BLE_HOLD_MS == HIFI_OWNER_WINDOW_MS + HIFI_OWNER_TAKE_MS);
	hifi_ble_setup_boot(&s, 500, true, true);
	CHECK(s.on && s.by_hold);
	CHECK(hifi_ble_setup_check(&s, 500 + HIFI_BLE_HOLD_MS - 1, false, false, true)); /* the relay doesn't end it */
	CHECK(!hifi_ble_setup_check(&s, 500 + HIFI_BLE_HOLD_MS, true, false, true));    /* a link with no owner: ends */
	/* unless an owner has signed in on a live link; it ends when that link goes */
	hifi_ble_setup_boot(&s, 500, true, true);
	CHECK(hifi_ble_setup_check(&s, 500 + HIFI_BLE_HOLD_MS + 60000, true, true, true));
	CHECK(!hifi_ble_setup_check(&s, 500 + HIFI_BLE_HOLD_MS + 61000, false, true, true));
	/* the hold's flag with no Wi-Fi saved: the no-Wi-Fi setup, which lasts longer */
	hifi_ble_setup_boot(&s, 0, false, true);
	CHECK(s.on && !s.by_hold);

	/* a hold while BLE already runs: a new hold setup, or nothing if no-Wi-Fi setup runs */
	hifi_ble_setup_boot(&s, 0, true, false);
	hifi_ble_setup_hold(&s, 1000);
	CHECK(s.on && s.by_hold && s.since_ms == 1000);
	hifi_ble_setup_hold(&s, 50000); /* a second hold starts the 90 s again */
	CHECK(hifi_ble_setup_check(&s, 50000 + HIFI_BLE_HOLD_MS - 1, false, false, true));
	hifi_ble_setup_boot(&s, 0, false, false);
	hifi_ble_setup_hold(&s, 1000);
	CHECK(s.on && !s.by_hold && s.since_ms == 0);
}

static void test_join(void) {
	hifi_ble_join_t j;
	memset(&j, 0, sizeof(j));
	CHECK(hifi_ble_join_check(&j, 1000) == HIFI_BLE_JOIN_IDLE);
	CHECK(!strcmp(hifi_ble_join_reason(15), "auth") && !strcmp(hifi_ble_join_reason(202), "auth"));
	CHECK(!strcmp(hifi_ble_join_reason(201), "no_ap") && !strcmp(hifi_ble_join_reason(211), "no_ap"));
	CHECK(hifi_ble_join_reason(8) == NULL); /* ASSOC_LEAVE: leaving the old network */

	/* a wrong password: HIFI_BLE_JOIN_AUTH_N auth refusals (one: the manager tries a new network once) */
	hifi_ble_join_start(&j, "Home", 1000);
	CHECK(j.st == HIFI_BLE_JOIN_ON && !strcmp(j.ssid, "Home"));
	hifi_ble_join_disc(&j, 8, 1100); /* the old network let go: no count */
	CHECK(hifi_ble_join_check(&j, 1100) == HIFI_BLE_JOIN_ON);
	for (int i = 1; i < HIFI_BLE_JOIN_AUTH_N; i++) {
		hifi_ble_join_disc(&j, 15, 3000);
		CHECK(hifi_ble_join_check(&j, 3000) == HIFI_BLE_JOIN_ON);
	}
	hifi_ble_join_disc(&j, 202, 6000);
	CHECK(hifi_ble_join_check(&j, 6000) == HIFI_BLE_JOIN_FAIL && !strcmp(j.reason, "auth"));
	hifi_ble_join_disc(&j, 201, 7000); /* after the fail: nothing changes */
	CHECK(!strcmp(j.reason, "auth"));
	CHECK(hifi_ble_join_check(&j, 6000 + HIFI_BLE_JOIN_KEEP_MS - 1) == HIFI_BLE_JOIN_FAIL);
	CHECK(hifi_ble_join_check(&j, 6000 + HIFI_BLE_JOIN_KEEP_MS) == HIFI_BLE_JOIN_IDLE);

	/* not found: HIFI_BLE_JOIN_NO_AP_N scans */
	hifi_ble_join_start(&j, "Away", 0);
	for (int i = 0; i < HIFI_BLE_JOIN_NO_AP_N; i++) hifi_ble_join_disc(&j, 201, 1000 * (i + 1));
	CHECK(j.st == HIFI_BLE_JOIN_FAIL && !strcmp(j.reason, "no_ap"));
	/* a new join clears it */
	hifi_ble_join_start(&j, "Home", 9000);
	CHECK(j.st == HIFI_BLE_JOIN_ON && j.reason == NULL && j.auth == 0 && j.no_ap == 0);

	/* associated with no address: no_ip */
	hifi_ble_join_assoc(&j, 10000);
	CHECK(hifi_ble_join_check(&j, 10000 + HIFI_BLE_JOIN_NO_IP_MS - 1) == HIFI_BLE_JOIN_ON);
	CHECK(hifi_ble_join_check(&j, 10000 + HIFI_BLE_JOIN_NO_IP_MS) == HIFI_BLE_JOIN_FAIL && !strcmp(j.reason, "no_ip"));

	/* an address on the network asked for: joined */
	hifi_ble_join_start(&j, "Home", 0);
	hifi_ble_join_assoc(&j, 2000);
	hifi_ble_join_ip(&j, true, 3000);
	CHECK(hifi_ble_join_check(&j, 100000) == HIFI_BLE_JOIN_IDLE);
	/* a late address on it also clears a fail */
	hifi_ble_join_start(&j, "Home", 0);
	CHECK(hifi_ble_join_check(&j, HIFI_BLE_JOIN_MS) == HIFI_BLE_JOIN_FAIL && j.reason == NULL); /* nothing heard: unknown */
	hifi_ble_join_ip(&j, true, HIFI_BLE_JOIN_MS + 1);
	CHECK(j.st == HIFI_BLE_JOIN_IDLE);

	/* fell back to the old network with nothing counted heard: still a fail for this one, by the clock */
	hifi_ble_join_start(&j, "Home", 0);
	hifi_ble_join_disc(&j, 8, 1000);
	hifi_ble_join_assoc(&j, 5000);
	hifi_ble_join_ip(&j, false, 6000);
	CHECK(hifi_ble_join_check(&j, 6000 + HIFI_BLE_JOIN_NO_IP_MS) == HIFI_BLE_JOIN_ON); /* not no_ip: it has an address, elsewhere */
	CHECK(hifi_ble_join_check(&j, HIFI_BLE_JOIN_MS) == HIFI_BLE_JOIN_FAIL && j.reason == NULL);
}

int main(void) {
	test_tx();
	test_rx();
	test_info();
	test_link();
	test_setup();
	test_join();
	return check_report("ble");
}
