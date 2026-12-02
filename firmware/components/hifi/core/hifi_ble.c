#include "hifi_ble.h"

#include <stdio.h>
#include <string.h>

#include "hifi_json.h"
#include "hifi_remote.h"

/* ---- tx frames ---- */

void hifi_ble_tx_start(hifi_ble_tx_t *t, const char *line, size_t len) {
	*t = (hifi_ble_tx_t){.line = line, .len = line ? len : 0};
}

size_t hifi_ble_tx_next(hifi_ble_tx_t *t, uint16_t mtu, uint8_t *out, size_t cap) {
	if (t->done) return 0;
	if (mtu < HIFI_BLE_MTU_MIN) mtu = HIFI_BLE_MTU_MIN;
	size_t room = (size_t) mtu - 3;
	if (room > cap) room = cap;
	if (room < 2) return 0;
	size_t n = t->len - t->off;
	if (n > room - 1) n = room - 1;
	bool last = t->off + n == t->len;
	out[0] = (uint8_t) ((t->seq & 0x7f) | (last ? HIFI_BLE_FRAME_LAST : 0));
	if (n) memcpy(out + 1, t->line + t->off, n);
	t->off += n;
	t->seq = (uint8_t) ((t->seq + 1) & 0x7f);
	t->done = last;
	return n + 1;
}

/* ---- rx ---- */

void hifi_ble_rx_reset(hifi_ble_rx_t *rx) {
	rx->len = 0;
	rx->prep = false;
	rx->buf[0] = 0;
}

hifi_ble_rx_err_t hifi_ble_rx_write(hifi_ble_rx_t *rx, const uint8_t *data, size_t n) {
	hifi_ble_rx_reset(rx);
	if (n > HIFI_BLE_LINE_MAX) return HIFI_BLE_RX_LEN;
	if (n) memcpy(rx->buf, data, n);
	rx->len = n;
	rx->buf[n] = 0;
	return HIFI_BLE_RX_OK;
}

hifi_ble_rx_err_t hifi_ble_rx_prep(hifi_ble_rx_t *rx, uint16_t offset, const uint8_t *data, size_t n) {
	if (!rx->prep) {
		rx->len = 0;
		rx->prep = true;
	}
	if (offset != rx->len) {
		hifi_ble_rx_reset(rx);
		return HIFI_BLE_RX_OFFSET;
	}
	if (n > HIFI_BLE_LINE_MAX - rx->len) {
		hifi_ble_rx_reset(rx);
		return HIFI_BLE_RX_LEN;
	}
	if (n) memcpy(rx->buf + rx->len, data, n);
	rx->len += n;
	return HIFI_BLE_RX_OK;
}

bool hifi_ble_rx_exec(hifi_ble_rx_t *rx, bool commit) {
	bool ok = commit && rx->prep;
	if (!ok) {
		hifi_ble_rx_reset(rx);
		return false;
	}
	rx->prep = false;
	rx->buf[rx->len] = 0;
	return true;
}

/* ---- info ---- */

static const char *wifi_state(hifi_ble_wifi_t w) {
	switch (w) {
	case HIFI_BLE_WIFI_JOINING: return "joining";
	case HIFI_BLE_WIFI_STA: return "sta";
	case HIFI_BLE_WIFI_FAIL: return "fail";
	default: return "none";
	}
}

static int info_try(const hifi_ble_info_t *in, bool ssid, bool name, char *out, size_t cap) {
	hj_t j;
	hj_init(&j, out, cap);
	hj_obj(&j, NULL);
	hj_int(&j, "v", 1);
	hj_str(&j, "dev", in->dev ? in->dev : "");
	hj_str(&j, "model", in->model ? in->model : "");
	hj_str(&j, "name", name && in->name ? in->name : "");
	hj_str(&j, "fw", in->fw ? in->fw : "");
	hj_bool(&j, "owner", in->owner);
	hj_bool(&j, "window", in->window);
	hj_obj(&j, "wifi");
	hj_str(&j, "state", wifi_state(in->wifi));
	if (ssid && in->ssid) hj_str(&j, "ssid", in->ssid);
	if (in->wifi == HIFI_BLE_WIFI_FAIL && in->reason) hj_str(&j, "reason", in->reason);
	hj_obj_end(&j);
	hj_bool(&j, "relay", in->relay);
	hj_str(&j, "nonce", in->nonce ? in->nonce : "");
	hj_obj_end(&j);
	if (j.overflow || j.len > HIFI_BLE_INFO_MAX) return -1;
	return (int) j.len;
}

int hifi_ble_info_json(const hifi_ble_info_t *in, char *out, size_t cap) {
	int n = info_try(in, true, true, out, cap);
	if (n < 0) n = info_try(in, false, true, out, cap);
	if (n < 0) n = info_try(in, false, false, out, cap);
	if (n < 0 && cap) out[0] = 0;
	return n;
}

bool hifi_ble_snap_read(const hifi_ble_snap_t *s, uint16_t offset, uint16_t mtu, const char **p, size_t *n) {
	if (!s->have || offset > s->len) return false;
	if (mtu < HIFI_BLE_MTU_MIN) mtu = HIFI_BLE_MTU_MIN;
	size_t room = (size_t) mtu - 1;
	size_t left = s->len - offset;
	*p = s->buf + offset;
	*n = left < room ? left : room;
	return true;
}

/* ---- the link ---- */

void hifi_ble_nonce_hex(const uint8_t rnd[HIFI_BLE_NONCE_BYTES], char out[HIFI_BLE_NONCE_HEX + 1]) {
	static const char hx[] = "0123456789abcdef";
	for (int i = 0; i < HIFI_BLE_NONCE_BYTES; i++) {
		out[2 * i] = hx[rnd[i] >> 4];
		out[2 * i + 1] = hx[rnd[i] & 15];
	}
	out[HIFI_BLE_NONCE_HEX] = 0;
}

hifi_ble_line_t hifi_ble_line_kind(const char *msg, size_t len) {
	if (hifi_remote_is_pair(msg, len)) return HIFI_BLE_LINE_PAIR;
	/* a hello is short and one object; a command has its signature after a newline */
	char tmp[64], t[8];
	if (len < sizeof(tmp) && !memchr(msg, 0, len)) {
		memcpy(tmp, msg, len);
		tmp[len] = 0;
		if (hj_valid_object(tmp) && hj_get_str_fit(tmp, "t", t, sizeof(t)) == HJ_STR_OK && !strcmp(t, "hello"))
			return HIFI_BLE_LINE_HELLO;
	}
	return HIFI_BLE_LINE_CMD;
}

void hifi_ble_link_up(hifi_ble_link_t *l, uint64_t now_ms, const uint8_t rnd[HIFI_BLE_NONCE_BYTES]) {
	*l = (hifi_ble_link_t){.up = true, .since_ms = now_ms, .last_write_ms = now_ms,
			       .deadline_ms = now_ms + HIFI_BLE_FIRST_LINE_MS};
	hifi_ble_nonce_hex(rnd, l->nonce);
}

void hifi_ble_link_renonce(hifi_ble_link_t *l, const uint8_t rnd[HIFI_BLE_NONCE_BYTES]) {
	hifi_ble_nonce_hex(rnd, l->nonce);
}

void hifi_ble_link_down(hifi_ble_link_t *l) { *l = (hifi_ble_link_t){0}; }

void hifi_ble_link_write(hifi_ble_link_t *l, uint64_t now_ms) {
	if (l->up) l->last_write_ms = now_ms;
}

bool hifi_ble_link_hello(hifi_ble_link_t *l, uint64_t now_ms) {
	if (!l->up || l->hello) return false;
	l->hello = true;
	if (!l->valid) l->deadline_ms = now_ms + HIFI_BLE_CONFIRM_MS;
	return true;
}

void hifi_ble_link_result(hifi_ble_link_t *l, hifi_ble_line_t kind, int status) {
	if (!l->up) return;
	if (kind == HIFI_BLE_LINE_PAIR && (status == 200 || status == 202)) l->valid = true;
	/* over BLE only the owner's lines run, so a 200 is the owner signed in */
	if (kind == HIFI_BLE_LINE_CMD && status == 200) l->valid = l->owner_in = true;
}

hifi_ble_drop_t hifi_ble_link_check(const hifi_ble_link_t *l, uint64_t now_ms, bool setup_on) {
	if (!l->up) return HIFI_BLE_KEEP;
	if (!l->valid && now_ms >= l->deadline_ms) return HIFI_BLE_DROP_NO_LINE;
	if (now_ms - l->last_write_ms >= HIFI_BLE_IDLE_MS) return HIFI_BLE_DROP_IDLE;
	if (!setup_on && !l->owner_in) return HIFI_BLE_DROP_SETUP;
	return HIFI_BLE_KEEP;
}

/* ---- setup mode ---- */

void hifi_ble_setup_boot(hifi_ble_setup_t *s, uint64_t now_ms, bool wifi_saved, bool hold_flag) {
	*s = (hifi_ble_setup_t){.on = !wifi_saved || hold_flag, .by_hold = wifi_saved && hold_flag,
				.since_ms = now_ms, .no_link_ms = now_ms};
}

void hifi_ble_setup_hold(hifi_ble_setup_t *s, uint64_t now_ms) {
	if (s->on && !s->by_hold) return; /* a no-Wi-Fi setup already runs, and lasts longer */
	*s = (hifi_ble_setup_t){.on = true, .by_hold = true, .since_ms = now_ms, .no_link_ms = now_ms};
}

void hifi_ble_setup_link_down(hifi_ble_setup_t *s, uint64_t now_ms) { s->no_link_ms = now_ms; }

bool hifi_ble_setup_check(hifi_ble_setup_t *s, uint64_t now_ms, bool link_up, bool owner_in, bool relay_up) {
	if (!s->on) return false;
	if (s->by_hold) {
		if (now_ms - s->since_ms >= HIFI_BLE_HOLD_MS && !(link_up && owner_in)) s->on = false;
	} else if (relay_up) {
		s->on = false;
	} else if (!link_up && now_ms - s->no_link_ms >= HIFI_BLE_SETUP_IDLE_MS) {
		s->on = false;
	}
	return s->on;
}

/* ---- a Wi-Fi join's outcome ---- */

const char *hifi_ble_join_reason(int r) {
	switch (r) {
	case 15:  /* WIFI_REASON_4WAY_HANDSHAKE_TIMEOUT: a wrong WPA2 key */
	case 202: /* WIFI_REASON_AUTH_FAIL */
	case 204: /* WIFI_REASON_HANDSHAKE_TIMEOUT */
		return "auth";
	case 201: /* WIFI_REASON_NO_AP_FOUND */
	case 210: /* ..._W_COMPATIBLE_SECURITY */
	case 211: /* ..._IN_AUTHMODE_THRESHOLD */
	case 212: /* ..._IN_RSSI_THRESHOLD */
		return "no_ap";
	default:
		return NULL;
	}
}

static void join_fail(hifi_ble_join_t *j, const char *reason, uint64_t now_ms) {
	j->st = HIFI_BLE_JOIN_FAIL;
	j->reason = reason;
	j->since_ms = now_ms;
	j->assoc_ms = 0;
}

void hifi_ble_join_start(hifi_ble_join_t *j, const char *ssid, uint64_t now_ms) {
	memset(j, 0, sizeof(*j));
	j->st = HIFI_BLE_JOIN_ON;
	snprintf(j->ssid, sizeof(j->ssid), "%s", ssid ? ssid : "");
	j->since_ms = now_ms;
}

void hifi_ble_join_assoc(hifi_ble_join_t *j, uint64_t now_ms) {
	if (j->st == HIFI_BLE_JOIN_ON) j->assoc_ms = now_ms ? now_ms : 1;
}

void hifi_ble_join_disc(hifi_ble_join_t *j, int wifi_reason, uint64_t now_ms) {
	if (j->st != HIFI_BLE_JOIN_ON) return;
	j->assoc_ms = 0;
	const char *k = hifi_ble_join_reason(wifi_reason);
	if (!k) return;
	if (k[0] == 'a') {
		if (++j->auth >= HIFI_BLE_JOIN_AUTH_N) join_fail(j, "auth", now_ms);
	} else if (++j->no_ap >= HIFI_BLE_JOIN_NO_AP_N) {
		join_fail(j, "no_ap", now_ms);
	}
}

void hifi_ble_join_ip(hifi_ble_join_t *j, bool on, uint64_t now_ms) {
	(void) now_ms;
	if (on) j->st = HIFI_BLE_JOIN_IDLE; /* joined: the info says sta from here */
	else if (j->st == HIFI_BLE_JOIN_ON) j->assoc_ms = 0; /* an address on another network (the old one, fallen back to) */
}

hifi_ble_join_state_t hifi_ble_join_check(hifi_ble_join_t *j, uint64_t now_ms) {
	if (j->st == HIFI_BLE_JOIN_ON) {
		if (j->assoc_ms && now_ms - j->assoc_ms >= HIFI_BLE_JOIN_NO_IP_MS)
			join_fail(j, "no_ip", now_ms);
		else if (now_ms - j->since_ms >= HIFI_BLE_JOIN_MS)
			join_fail(j, j->auth ? "auth" : j->no_ap ? "no_ap" : NULL, now_ms);
	} else if (j->st == HIFI_BLE_JOIN_FAIL && now_ms - j->since_ms >= HIFI_BLE_JOIN_KEEP_MS) {
		j->st = HIFI_BLE_JOIN_IDLE;
	}
	return j->st;
}
