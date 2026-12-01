#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "hifi_b64.h"
#include "hifi_json.h"
#include "hifi_remote.h"

static int hexval(char c) {
	if (c >= '0' && c <= '9') return c - '0';
	if (c >= 'a' && c <= 'f') return c - 'a' + 10;
	if (c >= 'A' && c <= 'F') return c - 'A' + 10;
	return -1;
}

static bool parse_key(const char *p, size_t n, uint8_t out[32]) {
	if (n != 64) return false;
	uint8_t k[32];
	for (size_t i = 0; i < 32; i++) {
		int hi = hexval(p[2 * i]), lo = hexval(p[2 * i + 1]);
		if (hi < 0 || lo < 0) return false;
		k[i] = (uint8_t) (hi << 4 | lo);
	}
	memcpy(out, k, 32);
	return true;
}

bool hifi_remote_parse_key(const char *hex, uint8_t out[32]) {
	return hex && parse_key(hex, strlen(hex), out);
}

void hifi_remote_set_owner(hifi_remote_t *r, const uint8_t key[32]) {
	r->has_owner = key != NULL;
	if (key) memcpy(r->owner, key, 32);
	else memset(r->owner, 0, 32);
	r->owner_last_id = 0;
	r->owner_id_saved = 0;
	r->save |= HIFI_REMOTE_SAVE_OWNER_ID;
}

void hifi_remote_owner_resume(hifi_remote_t *r, uint64_t saved) {
	r->owner_id_saved = saved;
	r->owner_last_id = saved ? saved + HIFI_OWNER_ID_STEP : 0;
}

int hifi_remote_set_keys(hifi_remote_t *r, const char *list) {
	r->nkeys = 0;
	const char *p = list ? list : "";
	while (*p && r->nkeys < HIFI_REMOTE_KEYS_MAX) {
		size_t n = strcspn(p, ", ");
		if (parse_key(p, n, r->keys[r->nkeys])) r->nkeys++;
		p += n;
		while (*p == ',' || *p == ' ') p++;
	}
	return r->nkeys;
}

void hifi_remote_dev_id(const uint8_t mac[6], char out[13]) {
	snprintf(out, 13, "%02x%02x%02x%02x%02x%02x", mac[0], mac[1], mac[2], mac[3], mac[4], mac[5]);
}

/* {"id":N,"body":{"error":"..."},"status":S} */
static int reject(hifi_remote_t *r, uint64_t id, int status, const char *why, char *out, size_t cap) {
	r->rejected++;
	snprintf(out, cap, "{\"id\":%llu,\"body\":{\"error\":\"%s\"},\"status\":%d}", (unsigned long long) id, why, status);
	return status;
}

/* ------------------------------------------------------------------ pairing */

void hifi_remote_owner_window(hifi_remote_t *r, uint64_t now_ms) {
	r->window_until_ms = now_ms + HIFI_OWNER_WINDOW_MS;
	r->window = true;
	r->pending = false; /* a new hold starts a new race */
}

bool hifi_remote_window_open(hifi_remote_t *r, uint64_t now_ms) {
	if (r->window && now_ms >= r->window_until_ms) r->window = false;
	return r->window;
}

bool hifi_remote_owner_hex(const hifi_remote_t *r, char out[65]) {
	out[0] = '\0';
	if (!r->has_owner) return false;
	for (int i = 0; i < 32; i++) snprintf(out + 2 * i, 3, "%02x", r->owner[i]);
	return true;
}

/* a pairing line: one JSON object, no signature line, with a "pair" key */
bool hifi_remote_is_pair(const char *msg, size_t len) {
	while (len && (msg[len - 1] == '\n' || msg[len - 1] == '\r')) len--;
	if (!len || len > 512 || msg[0] != '{' || memchr(msg, '\n', len)) return false;
	char line[513];
	memcpy(line, msg, len);
	line[len] = '\0';
	char k[80];
	return hj_get_str_fit(line, "pair", k, sizeof(k)) != HJ_STR_NONE;
}

/* the same time whether the code is right or not */
static bool code_eq(const char *a, const char *b) {
	size_t na = strlen(a), nb = strlen(b);
	unsigned d = na != nb;
	for (size_t i = 0; i < nb && i < 6; i++) d |= (unsigned char) a[i < na ? i : 0] ^ (unsigned char) b[i];
	return !d && nb == 6;
}

int hifi_remote_pair(hifi_remote_t *r, const char *msg, size_t len, uint64_t now_ms, char *out, size_t cap) {
	if (!hifi_remote_is_pair(msg, len)) return reject(r, 0, 400, "not a pairing line", out, cap);
	while (len && (msg[len - 1] == '\n' || msg[len - 1] == '\r')) len--;
	char line[513];
	memcpy(line, msg, len);
	line[len] = '\0';
	double idd = 0;
	uint64_t id = hj_get_num(line, "id", &idd) && idd > 0 && idd < 18446744073709551616.0 ? (uint64_t) idd : 0;
	char hex[80] = "", code[16] = "";
	uint8_t k[32];
	if (hj_get_str_fit(line, "pair", hex, sizeof(hex)) != HJ_STR_OK || !hifi_remote_parse_key(hex, k))
		return reject(r, id, 400, "pair must be the key: 64 hex digits", out, cap);
	hj_get_str_fit(line, "code", code, sizeof(code));
	bool open = hifi_remote_window_open(r, now_ms);
	/* a held key not sent again in time is dropped, and blocks nothing */
	if (r->pending && !open && now_ms >= r->pending_until_ms) r->pending = false;

	/* the setup code, while it lasts, pairs at once, whatever is held */
	if (code[0] && r->code[0] && r->code_fails < HIFI_OWNER_CODE_TRIES) {
		if (code_eq(code, r->code)) goto take;
		r->code_fails++;
		r->save |= HIFI_REMOTE_SAVE_CODE_FAILS;
		return reject(r, id, 403, "wrong code", out, cap);
	}
	if (r->pending) {
		if (memcmp(k, r->pending_key, 32)) {
			/* two keys for one hold: neither is taken, whichever came first */
			r->pending = false;
			r->window = false;
			return reject(r, id, 403, "two keys tried to pair: hold - and + on the receiver again", out, cap);
		}
		if (!open) goto take;
	} else if (open) {
		/* hold the key until the window closes */
		r->pending = true;
		memcpy(r->pending_key, k, 32);
		r->pending_until_ms = r->window_until_ms + HIFI_OWNER_TAKE_MS;
	}
	if (open) {
		snprintf(out, cap, "{\"id\":%llu,\"body\":{\"pairing\":true,\"wait_ms\":%u},\"status\":202}",
			 (unsigned long long) id, (unsigned) (r->window_until_ms - now_ms));
		return 202;
	}
	if (!code[0]) return reject(r, id, 403, "hold - and + on the receiver, then pair", out, cap);
	if (!r->code[0]) return reject(r, id, 403, "this receiver is paired: hold - and + on it, then pair", out, cap);
	return reject(r, id, 403, "too many wrong codes: hold - and + on the receiver, then pair", out, cap);
take:
	hifi_remote_set_owner(r, k);
	r->code[0] = '\0'; /* the setup code is for the first pairing only */
	r->window = false;
	r->pending = false;
	snprintf(out, cap, "{\"id\":%llu,\"body\":{\"paired\":true,\"dev\":\"%s\"},\"status\":200}",
		 (unsigned long long) id, r->dev);
	return 200;
}

size_t hifi_remote_reply_cap(const char *msg, size_t len) {
	/* only the path matters; the envelope's first line is short enough to scan */
	const char *nl = memchr(msg, '\n', len);
	size_t n = nl ? (size_t) (nl - msg) : len;
	char *line = malloc(n + 1);
	if (!line) return 4096;
	memcpy(line, msg, n);
	line[n] = '\0';
	char path[64] = "";
	const char *body = NULL;
	size_t blen = 0;
	hj_get_str(line, "path", path, sizeof(path));
	char *b = NULL;
	if (hj_get_raw(line, "body", &body, &blen) && (b = malloc(blen + 1))) {
		memcpy(b, body, blen);
		b[blen] = '\0';
	}
	size_t cap = hifi_api_reply_cap(path, b) + 64;
	free(b);
	free(line);
	return cap;
}

/* a and b equal, in a time that doesn't depend on where they differ */
static bool same_nonce(const char *a, const char *b) {
	size_t na = strlen(a), nb = strlen(b);
	unsigned char d = na != nb;
	for (size_t i = 0; i < na && i < nb; i++) d |= (unsigned char) (a[i] ^ b[i]);
	return !d;
}

int hifi_remote_handle(hifi_remote_t *r, const hifi_ops_t *ops, const char *msg, size_t len,
		       int64_t now_s, const char *nonce, char *out, size_t cap) {
	const char *nl = memchr(msg, '\n', len);
	if (!nl) return reject(r, 0, 401, "unsigned command", out, cap);
	size_t n = (size_t) (nl - msg);
	const char *sig64 = nl + 1;
	size_t slen = len - n - 1;
	while (slen && (sig64[slen - 1] == '\n' || sig64[slen - 1] == '\r')) slen--;

	char *line = malloc(n + 1);
	if (!line) return reject(r, 0, 500, "out of memory", out, cap);
	memcpy(line, msg, n);
	line[n] = '\0';

	double idd = 0;
	/* range-checked before the cast: an unsigned id past 2^64 is undefined */
	uint64_t id = hj_get_num(line, "id", &idd) && idd > 0 && idd < 18446744073709551616.0 ? (uint64_t) idd : 0;
	int st;
	uint8_t sig[64];
	bool good = false;
	if (hifi_b64_decode(sig64, slen, sig, sizeof(sig)) != 64) {
		st = reject(r, id, 401, "bad signature", out, cap);
		goto done;
	}
	if ((!r->nkeys && !r->has_owner) || !r->verify) {
		st = reject(r, id, 401, "no trusted key in this build", out, cap);
		goto done;
	}
	for (int k = 0; k < r->nkeys && !good; k++) good = r->verify(r->keys[k], (const uint8_t *) line, n, sig);
	bool owner = false;
	if (!good && r->has_owner) good = owner = r->verify(r->owner, (const uint8_t *) line, n, sig);
	if (!good) {
		st = reject(r, id, 401, "bad signature", out, cap);
		goto done;
	}
	uint64_t *last = owner ? &r->owner_last_id : &r->last_id;

	/* signed by the Hive or the owner: now it is safe to read */
	double v = 0, ts = 0;
	char dev[16] = "", method[8] = "", path[64] = "";
	/* the line must itself be a v1 command (compact JSON, "v" first): a signature the key made over any
	 * other text (a sign-in string, a pair line) can never be replayed as a command */
	if (strncmp(line, "{\"v\":1,", 7) || !hj_get_num(line, "v", &v) || v != 1 || !id || !hj_get_str(line, "method", method, sizeof(method)) ||
	    !hj_get_str(line, "path", path, sizeof(path))) {
		st = reject(r, id, 400, "not a v1 command", out, cap);
		goto done;
	}
	if (!hj_get_str(line, "dev", dev, sizeof(dev)) || strcmp(dev, r->dev)) {
		st = reject(r, id, 401, "not for this board", out, cap);
		goto done;
	}
	/* a line for one Bluetooth link ("n", BLE.md) runs on that link only, and
	 * over Bluetooth only the owner's lines run, carrying the link's nonce */
	const char *nraw = NULL;
	size_t nrawlen = 0;
	bool has_n = hj_get_raw(line, "n", &nraw, &nrawlen);
	if (!nonce && has_n) {
		st = reject(r, id, 400, "a Bluetooth line runs only on its own link", out, cap);
		goto done;
	}
	if (nonce) {
		char n_[40] = "";
		if (!owner) {
			st = reject(r, id, 403, "only the owner's commands come over Bluetooth", out, cap);
			goto done;
		}
		if (!nonce[0] || hj_get_str_fit(line, "n", n_, sizeof(n_)) != HJ_STR_OK || !same_nonce(n_, nonce)) {
			st = reject(r, id, 401, "not this link's nonce: read info and sign again", out, cap);
			goto done;
		}
	}
	/* without the clock, ts can't be checked and an owner's old command could
	 * be sent again: the owner waits for it (the Hive's ids are its own). On a
	 * Bluetooth link the nonce stands in: it is new for each link */
	if (owner && now_s <= 0 && !nonce) {
		st = reject(r, id, 409, "the board's clock isn't set yet: try again in a moment", out, cap);
		goto done;
	}
	if (id <= *last) {
		st = reject(r, id, 409, "stale id", out, cap);
		goto done;
	}
	if (now_s > 0 && (!hj_get_num(line, "ts", &ts) || fabs(ts - (double) now_s) > HIFI_REMOTE_TS_SLACK)) {
		st = reject(r, id, 409, "ts too far from the board's clock", out, cap);
		goto done;
	}
	*last = id; /* taken even if it fails below: a replay of it is still stale */
	if (owner && id > r->owner_id_saved + HIFI_OWNER_ID_STEP) {
		r->owner_id_saved = id; /* written down before the next restart's stale line moves past it */
		r->save |= HIFI_REMOTE_SAVE_OWNER_ID;
	}
	/* pairing goes by its own line (hifi_remote_pair), never by a command */
	if (!strncmp(path, "/api/v1/owner", 13) && (!path[13] || path[13] == '?')) {
		st = reject(r, id, 403, "pairing goes by a pair line, not a command", out, cap);
		goto done;
	}
	if (owner && !strncmp(path, "/api/v1/ota/", 12)) {
		st = reject(r, id, 403, "firmware is uploaded over USB or by the Hive", out, cap);
		goto done;
	}

	const char *braw = NULL;
	size_t blen = 0;
	char *body = NULL;
	if (hj_get_raw(line, "body", &braw, &blen) && strncmp(braw, "null", 4)) {
		if (!(body = malloc(blen + 1))) {
			st = reject(r, id, 500, "out of memory", out, cap);
			goto done;
		}
		memcpy(body, braw, blen);
		body[blen] = '\0';
	}
	int pre = snprintf(out, cap, "{\"id\":%llu,\"body\":", (unsigned long long) id);
	if (pre < 0 || (size_t) pre + 32 >= cap) {
		free(body);
		st = reject(r, id, 500, "reply buffer too small", out, cap);
		goto done;
	}
	r->accepted++; /* counted once, as accepted or as rejected */
	st = hifi_api_handle_from(ops, owner ? HIFI_SRC_LAN : HIFI_SRC_TRUSTED, method, path, body, out + pre,
				  cap - pre - 20);
	size_t used = strlen(out);
	snprintf(out + used, cap - used, ",\"status\":%d}", st);
	free(body);
done:
	free(line);
	return st;
}
