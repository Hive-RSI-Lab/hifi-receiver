/*
 * The Bluetooth (BLE) setup link's plain-C side (hifi.hivelab.ca's BLE.md):
 * what esp/ glues to Bluedroid's GATT server, kept here so the host tests
 * run it with no radio.
 *
 * - tx frames: a reply line is cut into notifications of at most MTU - 3
 *   bytes, each 1 header byte (bit 7: the line's last frame; bits 6..0: a
 *   sequence number from 0, mod 128), then data.
 * - rx: one write is one line, at most HIFI_BLE_LINE_MAX bytes. A plain
 *   write is the whole line; a long write arrives as prepares (each at the
 *   offset gathered so far) and an execute, which ends the line or drops it.
 * - info: the open characteristic, one JSON object of at most
 *   HIFI_BLE_INFO_MAX bytes, built when a read starts at offset 0 and served
 *   from that copy for the rest of a long read, so it can't tear.
 * - the link's rules: a new nonce for each link, the first-line deadline, the
 *   idle drop, and the drop when setup mode ends with no owner signed in.
 * - setup mode: when the board advertises at all.
 */
#pragma once

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#define HIFI_BLE_LINE_MAX 512          /* rx's largest line (ESP_GATT_MAX_ATTR_LEN) */
#define HIFI_BLE_INFO_MAX 400          /* info's largest JSON */
#define HIFI_BLE_MTU_MIN 23            /* the MTU until the phone asks for more */
#define HIFI_BLE_NONCE_BYTES 16
#define HIFI_BLE_NONCE_HEX (2 * HIFI_BLE_NONCE_BYTES)
#define HIFI_BLE_FIRST_LINE_MS 10000   /* a link must send a valid line this soon */
#define HIFI_BLE_CONFIRM_MS 60000      /* or, after its one hello, this soon after it */
#define HIFI_BLE_IDLE_MS 120000        /* any link is dropped after this long with no write */
#define HIFI_BLE_SETUP_IDLE_MS 900000  /* setup with no Wi-Fi ends after 15 min with no link */
#define HIFI_BLE_HOLD_MS 90000         /* setup from a hold: HIFI_OWNER_WINDOW_MS + HIFI_OWNER_TAKE_MS */

/* ---- tx frames ---- */

#define HIFI_BLE_FRAME_LAST 0x80

typedef struct {
	const char *line;
	size_t len, off;
	uint8_t seq;
	bool done;
} hifi_ble_tx_t;

void hifi_ble_tx_start(hifi_ble_tx_t *t, const char *line, size_t len);
/* The line's next frame into out (cap at least mtu - 3; an mtu under 23 counts
 * as 23). Returns its length, or 0 once the last frame has gone (or cap is too
 * small for a header and a byte). An empty line is one frame: the header alone. */
size_t hifi_ble_tx_next(hifi_ble_tx_t *t, uint16_t mtu, uint8_t *out, size_t cap);

/* ---- rx: writes into lines ---- */

typedef enum {
	HIFI_BLE_RX_OK = 0,
	HIFI_BLE_RX_OFFSET, /* answer ESP_GATT_INVALID_OFFSET */
	HIFI_BLE_RX_LEN,    /* answer ESP_GATT_INVALID_ATTR_LEN */
} hifi_ble_rx_err_t;

typedef struct {
	char buf[HIFI_BLE_LINE_MAX + 1];
	size_t len;
	bool prep; /* a long write is being gathered */
} hifi_ble_rx_t;

void hifi_ble_rx_reset(hifi_ble_rx_t *rx);
/* A plain write: the whole line, now in rx->buf (NUL-ended) and rx->len. It
 * drops a long write in progress. Over HIFI_BLE_LINE_MAX: HIFI_BLE_RX_LEN. */
hifi_ble_rx_err_t hifi_ble_rx_write(hifi_ble_rx_t *rx, const uint8_t *data, size_t n);
/* One prepare of a long write. An offset that isn't the count gathered so far,
 * or a total past HIFI_BLE_LINE_MAX, drops the buffer and is refused. */
hifi_ble_rx_err_t hifi_ble_rx_prep(hifi_ble_rx_t *rx, uint16_t offset, const uint8_t *data, size_t n);
/* The execute: with commit, true when a line is ready in rx->buf; a cancel (or
 * an execute with nothing gathered) drops the buffer and returns false. */
bool hifi_ble_rx_exec(hifi_ble_rx_t *rx, bool commit);

/* ---- info ---- */

typedef enum {
	HIFI_BLE_WIFI_NONE = 0,
	HIFI_BLE_WIFI_JOINING,
	HIFI_BLE_WIFI_STA,
	HIFI_BLE_WIFI_FAIL,
} hifi_ble_wifi_t;

typedef struct {
	const char *dev, *model, *name, *fw;
	bool owner, window, relay;
	hifi_ble_wifi_t wifi;
	const char *ssid;   /* NULL: none */
	const char *reason; /* with HIFI_BLE_WIFI_FAIL: "auth", "no_ap" or "no_ip"; NULL otherwise */
	const char *nonce;  /* the link's, HIFI_BLE_NONCE_HEX digits */
} hifi_ble_info_t;

/* {"v":1,"dev","model","name","fw","owner","window","wifi":{"state","ssid","reason"},
 * "relay","nonce"} into out. If it would pass HIFI_BLE_INFO_MAX the ssid is
 * left out, then the name. Returns the length, or -1 if it still doesn't fit
 * (or cap is too small). */
int hifi_ble_info_json(const hifi_ble_info_t *in, char *out, size_t cap);

typedef struct {
	char buf[HIFI_BLE_INFO_MAX + 1];
	size_t len;
	bool have;
} hifi_ble_snap_t;

/* A read of info at offset: at 0 the caller has just rebuilt snap (have set);
 * past 0 it is served from that copy. Gives the part from offset, at most
 * mtu - 1 bytes (a read response's room). false (ESP_GATT_INVALID_OFFSET) for
 * an offset past the end or with no copy. */
bool hifi_ble_snap_read(const hifi_ble_snap_t *s, uint16_t offset, uint16_t mtu, const char **p, size_t *n);

/* ---- the link ---- */

void hifi_ble_nonce_hex(const uint8_t rnd[HIFI_BLE_NONCE_BYTES], char out[HIFI_BLE_NONCE_HEX + 1]);

typedef enum {
	HIFI_BLE_LINE_CMD = 0, /* to hifi_remote_handle with the link's nonce (junk gets its 400) */
	HIFI_BLE_LINE_HELLO,   /* {"t":"hello"}: blink and tone, answer 200 */
	HIFI_BLE_LINE_PAIR,    /* to owner_pair, under owner_lock */
} hifi_ble_line_t;

hifi_ble_line_t hifi_ble_line_kind(const char *msg, size_t len);

typedef enum {
	HIFI_BLE_KEEP = 0,
	HIFI_BLE_DROP_NO_LINE, /* no valid line in time */
	HIFI_BLE_DROP_IDLE,    /* no write for HIFI_BLE_IDLE_MS */
	HIFI_BLE_DROP_SETUP,   /* setup mode ended and no owner signed in */
} hifi_ble_drop_t;

typedef struct {
	bool up;
	uint64_t since_ms, last_write_ms, deadline_ms;
	bool hello;    /* its one hello has been answered */
	bool valid;    /* a pair line was taken (200 or 202) or an owner's command ran */
	bool owner_in; /* an owner's command ran on this link */
	char nonce[HIFI_BLE_NONCE_HEX + 1];
} hifi_ble_link_t;

/* A phone connected: a new nonce from 16 random bytes. */
void hifi_ble_link_up(hifi_ble_link_t *l, uint64_t now_ms, const uint8_t rnd[HIFI_BLE_NONCE_BYTES]);
/* Setup mode started again under a live link: a new nonce. */
void hifi_ble_link_renonce(hifi_ble_link_t *l, const uint8_t rnd[HIFI_BLE_NONCE_BYTES]);
void hifi_ble_link_down(hifi_ble_link_t *l);
/* Any write on rx (a prepare included). */
void hifi_ble_link_write(hifi_ble_link_t *l, uint64_t now_ms);
/* A hello: true if the board should blink (the link's first only; a second is
 * answered 429 and moves nothing). The first moves the first-line deadline to
 * HIFI_BLE_CONFIRM_MS after it, so the person has time to look and answer. */
bool hifi_ble_link_hello(hifi_ble_link_t *l, uint64_t now_ms);
/* What a pair line or a command answered. */
void hifi_ble_link_result(hifi_ble_link_t *l, hifi_ble_line_t kind, int status);
/* Whether to drop the link now. */
hifi_ble_drop_t hifi_ble_link_check(const hifi_ble_link_t *l, uint64_t now_ms, bool setup_on);

/* ---- setup mode ---- */

typedef struct {
	bool on;
	bool by_hold;          /* started by a - + hold: ends with the window and its take time */
	uint64_t since_ms;     /* when it started */
	uint64_t no_link_ms;   /* when the last link went (or setup started) */
} hifi_ble_setup_t;

/* At boot: on with no Wi-Fi saved, or with the hold's boot flag. */
void hifi_ble_setup_boot(hifi_ble_setup_t *s, uint64_t now_ms, bool wifi_saved, bool hold_flag);
/* A hold on a board that already runs BLE (no restart needed). */
void hifi_ble_setup_hold(hifi_ble_setup_t *s, uint64_t now_ms);
/* The link went down (the 15 minutes with no link count from here). */
void hifi_ble_setup_link_down(hifi_ble_setup_t *s, uint64_t now_ms);
/* Advances the clock; returns s->on. Ends a no-Wi-Fi setup when the board has
 * reached the relay or after HIFI_BLE_SETUP_IDLE_MS with no link; a hold's
 * after HIFI_BLE_HOLD_MS, unless an owner is signed in on a live link. */
bool hifi_ble_setup_check(hifi_ble_setup_t *s, uint64_t now_ms, bool link_up, bool owner_in, bool relay_up);

/* ---- a Wi-Fi join's outcome ---- */

/* The info's wifi state for a join asked for over BLE or POST /api/v1/wifi:
 * joining until an address arrives on that network, else fail with why. The
 * page shows "wrong password" or "network not found" from the reason. */
/* The wifi-manager tries a new network once (WIFI_CONNECTING_NEW_STATE: one esp_wifi_connect,
 * then back to the old ssid on the first lost-connection), so one refusal or one
 * not-found for the asked network is the answer. */
#define HIFI_BLE_JOIN_AUTH_N 1        /* auth refusals: the password */
#define HIFI_BLE_JOIN_NO_AP_N 1       /* scans that didn't find it */
#define HIFI_BLE_JOIN_NO_IP_MS 20000  /* associated, no address by then: no_ip */
#define HIFI_BLE_JOIN_MS 45000        /* no address by then: fail (the page waits 90 s) */
#define HIFI_BLE_JOIN_KEEP_MS 300000  /* a fail shows this long, or until the next join */

typedef enum {
	HIFI_BLE_JOIN_IDLE = 0, /* no join asked for: the info says what the radio does */
	HIFI_BLE_JOIN_ON,       /* joining ssid */
	HIFI_BLE_JOIN_FAIL,     /* ssid failed for reason */
} hifi_ble_join_state_t;

typedef struct {
	hifi_ble_join_state_t st;
	char ssid[33];
	const char *reason;   /* with FAIL: "auth", "no_ap", "no_ip" or NULL (unknown) */
	uint64_t since_ms;    /* the join (or the fail) started */
	uint64_t assoc_ms;    /* associated, waiting for an address; 0: not */
	uint8_t auth, no_ap;  /* disconnects of each kind since the join started */
} hifi_ble_join_t;

/* The kind of an ESP-IDF wifi_err_reason_t (numbers, so the core stays
 * host-built): "auth", "no_ap" or NULL. */
const char *hifi_ble_join_reason(int wifi_reason);
/* A new join for ssid: clears a fail before it. */
void hifi_ble_join_start(hifi_ble_join_t *j, const char *ssid, uint64_t now_ms);
/* WIFI_EVENT_STA_CONNECTED, WIFI_EVENT_STA_DISCONNECTED (with its reason) and
 * IP_EVENT_STA_GOT_IP (on: the ssid joined is the one asked for). */
void hifi_ble_join_assoc(hifi_ble_join_t *j, uint64_t now_ms);
void hifi_ble_join_disc(hifi_ble_join_t *j, int wifi_reason, uint64_t now_ms);
void hifi_ble_join_ip(hifi_ble_join_t *j, bool on, uint64_t now_ms);
/* Advances the clock; returns the state. */
hifi_ble_join_state_t hifi_ble_join_check(hifi_ble_join_t *j, uint64_t now_ms);
