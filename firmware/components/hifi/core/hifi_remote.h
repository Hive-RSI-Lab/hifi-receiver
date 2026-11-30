/*
 * The remote channel's commands (docs/remote.md, "The remote channel"): the
 * board takes a signed command off the relay, checks it, runs it through the
 * test API and builds the reply. The MQTT client and the Ed25519 check are
 * the board's (esp/hifi_relay.c, libsodium); this is the logic between them,
 * tested on a PC.
 */
#pragma once

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "hifi_api.h"

#define HIFI_REMOTE_KEYS_MAX 2   /* the Hive's signing keys: one, plus one while rotating */
#define HIFI_REMOTE_TS_SLACK 600 /* seconds a command's ts may be off once the clock is set */

/* hifi_verify_fn (an Ed25519 check) comes from hifi_ota.h, through hifi_api.h */

typedef struct {
	char dev[13];       /* the board's id: its Wi-Fi MAC, lower-case hex, no colons */
	uint8_t keys[HIFI_REMOTE_KEYS_MAX][32];
	int nkeys;
	hifi_verify_fn verify;
	uint64_t last_id;   /* the newest command taken; ids only go up */
	/* the person's own phone (hifi.hivelab.ca pairing): its key, and an id
	 * clock of its own so it and the Hive can't make each other's ids stale */
	uint8_t owner[32];
	bool has_owner;
	uint64_t owner_last_id;
	/* how a new owner may pair (hifi_remote_pair): the setup code (6 digits,
	 * "" once used), its wrong tries, and the window a - + hold opens */
	char code[7];
	uint8_t code_fails;
	bool window;
	uint32_t window_until_ms;
	/* a key that asked in the window, not taken yet (see hifi_remote_pair) */
	bool pending;
	uint8_t pending_key[32];
	uint32_t pending_until_ms;
	uint32_t accepted, rejected;
} hifi_remote_t;

/* Reads a key list "hex64[,hex64]" (the build's HIFI_HIVE_PUBKEY); returns
 * how many were taken. Anything that isn't 64 hex digits is skipped. */
int hifi_remote_set_keys(hifi_remote_t *r, const char *list);

/* Reads one key, 64 hex digits; returns false for anything else. */
bool hifi_remote_parse_key(const char *hex, uint8_t out[32]);

/* Sets the owner's key, or clears it (NULL). Owner commands run with the
 * LAN's rights (HIFI_SRC_LAN: what a phone on the home Wi-Fi may do), and
 * never upload firmware (ota/). Their id clock starts again from 0. */
void hifi_remote_set_owner(hifi_remote_t *r, const uint8_t key[32]);

/*
 * Pairing an owner (hifi.hivelab.ca): an unsigned line
 *   {"pair":"<64 hex>","code":"123456","id":N}
 * (code and id optional). With the setup code it is taken at once (the
 * code is then used up; after HIFI_OWNER_CODE_TRIES wrong codes the code is
 * refused until a restart). In the window a - + hold opens, it is taken in
 * two steps, so a key racing the person's for the same window can't win:
 *  - the first line holds the key (202 {"pairing":true,"wait_ms":N}) and
 *    cuts the window to HIFI_OWNER_SETTLE_MS from then;
 *  - the same key sent again once the window has closed (within
 *    HIFI_OWNER_TAKE_MS after) is taken: 200;
 *  - a line from any other key before then refuses both and closes the
 *    window: 403 (hold - and + again).
 * Writes {"id":N,"body":{...},"status":S} and returns S: 200 paired (the key
 * is in r->owner: save it, and drop the code), 202 wait wait_ms and send it
 * again, 403 not allowed now, 400 not a pairing line. now_ms is any
 * millisecond clock.
 */
#define HIFI_OWNER_WINDOW_MS 60000
#define HIFI_OWNER_SETTLE_MS 10000
#define HIFI_OWNER_TAKE_MS 60000
#define HIFI_OWNER_CODE_TRIES 10
bool hifi_remote_is_pair(const char *msg, size_t len);
int hifi_remote_pair(hifi_remote_t *r, const char *msg, size_t len, uint32_t now_ms, char *out, size_t cap);
/* Opens the pairing window for HIFI_OWNER_WINDOW_MS (a - + hold). */
void hifi_remote_owner_window(hifi_remote_t *r, uint32_t now_ms);
/* Whether the window is open now (it closes itself on time). */
bool hifi_remote_window_open(hifi_remote_t *r, uint32_t now_ms);
/* The owner's key as 64 hex digits (out 65 bytes); false when there is none. */
bool hifi_remote_owner_hex(const hifi_remote_t *r, char out[65]);

/* Formats a MAC's 6 bytes as the board's id. */
void hifi_remote_dev_id(const uint8_t mac[6], char out[13]);

/*
 * One message from <prefix>/<dev>/cmd (len bytes, not NUL-terminated).
 * Writes the reply {"id":N,"body":{...},"status":S} into out and returns S.
 * now_s is Unix time, or 0 while the board's clock isn't set. A rejected
 * command (401 bad or missing signature, wrong dev; 409 old id or ts too far
 * off; 400 not a command) has no effect.
 */
int hifi_remote_handle(hifi_remote_t *r, const hifi_ops_t *ops, const char *msg, size_t len,
		       int64_t now_s, char *out, size_t cap);

/* The reply buffer a message needs (a capture is large). */
size_t hifi_remote_reply_cap(const char *msg, size_t len);
