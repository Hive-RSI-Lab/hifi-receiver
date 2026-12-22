/*
 * The Bluetooth (BLE) setup link (hifi.hivelab.ca's BLE.md): Bluedroid's GATT
 * server glued to core/hifi_ble.c, the app image only (CONFIG_HIFI_BLE_SETUP,
 * board/lite-ble). A phone next to the board reads info, pairs with the setup
 * code and sends the owner's signed commands, the same lines as the relay's
 * socket, so the web app sets the board up with no IP address.
 *
 * - One primary service, three characteristics: info (open read), rx (write,
 *   encrypted, key size 16) and tx (notify, its CCCD encrypted).
 * - LE Secure Connections only, Just Works, no bonding: a link that ends up
 *   without SC is dropped.
 * - Advertises only in setup mode and only with no link (hifi_ble.h's rules).
 * - The callbacks run on Bluedroid's task and only post: the lines run on
 *   this file's worker (PSRAM stack), which also ticks once a second.
 * - Registered once and kept, as lab_ble.c: no unregister path.
 */
#include <stdlib.h>
#include <string.h>

#include "esp_bt.h"
#include "esp_bt_main.h"
#include "esp_event.h"
#include "esp_gap_ble_api.h"
#include "esp_gatt_common_api.h"
#include "esp_gatts_api.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_system.h"
#include "esp_task.h"
#include "esp_timer.h"
#include "esp_wifi.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/semphr.h"
#include "freertos/task.h"
#include "led.h"

#include "hifi_api.h"
#include "hifi_ble.h"
#include "hifi_esp.h"
#include "hifi_ws_proto.h"

static const char *TAG = "hifi_ble";

#define APP_ID 0x4853
#define MTU_WANT 247
#define QLEN 4
#define STACK 6144
#define OUT_CAP 4096 /* a reply line (the scan's list is the longest) */

typedef enum { EV_UP, EV_DOWN, EV_SEC, EV_WRITE, EV_LINE } ev_t;

typedef struct {
	uint8_t ev;
	bool ok;
	uint16_t len;
	char data[HIFI_BLE_LINE_MAX + 1];
} item_t;

/* 23e5745f-51ea-4dd3-89d9-45f99143568d, little-endian (the whole 16 bytes
 * reversed); the characteristics replace its last two bytes (byte 0 and 1
 * here): ...5601, ...5602, ...5603 */
#define UUID_BASE 0x43, 0x91, 0xf9, 0x45, 0xd9, 0x89, 0xd3, 0x4d, 0xea, 0x51, 0x5f, 0x74, 0xe5, 0x23
static const uint8_t SVC_UUID[16] = {0x8d, 0x56, UUID_BASE};
static const uint8_t INFO_UUID[16] = {0x01, 0x56, UUID_BASE};
static const uint8_t RX_UUID[16] = {0x02, 0x56, UUID_BASE};
static const uint8_t TX_UUID[16] = {0x03, 0x56, UUID_BASE};

enum { IDX_SVC, IDX_INFO_C, IDX_INFO, IDX_RX_C, IDX_RX, IDX_TX_C, IDX_TX, IDX_TX_CCCD, IDX_N };
static const uint16_t UUID_PRI = ESP_GATT_UUID_PRI_SERVICE, UUID_DECL = ESP_GATT_UUID_CHAR_DECLARE,
		      UUID_CCCD = ESP_GATT_UUID_CHAR_CLIENT_CONFIG;
static const uint8_t P_READ = ESP_GATT_CHAR_PROP_BIT_READ, P_WRITE = ESP_GATT_CHAR_PROP_BIT_WRITE,
		     P_NOTIFY = ESP_GATT_CHAR_PROP_BIT_NOTIFY;
#define ENC (ESP_GATT_PERM_ENCRYPT_KEY_SIZE(16))
static uint8_t cccd_val[2];
static const esp_gatts_attr_db_t DB[IDX_N] = {
	[IDX_SVC] = {{ESP_GATT_AUTO_RSP}, {ESP_UUID_LEN_16, (uint8_t *) &UUID_PRI, ESP_GATT_PERM_READ, 16, 16, (uint8_t *) SVC_UUID}},
	[IDX_INFO_C] = {{ESP_GATT_AUTO_RSP}, {ESP_UUID_LEN_16, (uint8_t *) &UUID_DECL, ESP_GATT_PERM_READ, 1, 1, (uint8_t *) &P_READ}},
	[IDX_INFO] = {{ESP_GATT_RSP_BY_APP}, {ESP_UUID_LEN_128, (uint8_t *) INFO_UUID, ESP_GATT_PERM_READ, HIFI_BLE_INFO_MAX, 0, NULL}},
	[IDX_RX_C] = {{ESP_GATT_AUTO_RSP}, {ESP_UUID_LEN_16, (uint8_t *) &UUID_DECL, ESP_GATT_PERM_READ, 1, 1, (uint8_t *) &P_WRITE}},
	[IDX_RX] = {{ESP_GATT_RSP_BY_APP},
		    {ESP_UUID_LEN_128, (uint8_t *) RX_UUID, ESP_GATT_PERM_WRITE_ENCRYPTED | ENC, HIFI_BLE_LINE_MAX, 0, NULL}},
	[IDX_TX_C] = {{ESP_GATT_AUTO_RSP}, {ESP_UUID_LEN_16, (uint8_t *) &UUID_DECL, ESP_GATT_PERM_READ, 1, 1, (uint8_t *) &P_NOTIFY}},
	[IDX_TX] = {{ESP_GATT_AUTO_RSP}, {ESP_UUID_LEN_128, (uint8_t *) TX_UUID, 0, 1, 0, NULL}},
	[IDX_TX_CCCD] = {{ESP_GATT_AUTO_RSP},
			 {ESP_UUID_LEN_16, (uint8_t *) &UUID_CCCD, ESP_GATT_PERM_READ | ESP_GATT_PERM_WRITE_ENCRYPTED | ENC, 2, 2,
			  cccd_val}},
};

static QueueHandle_t q;
static StaticQueue_t q_ctl;
static StaticTask_t worker_tcb;
static TaskHandle_t worker;
static SemaphoreHandle_t space_sem; /* given when the link stops being congested */
static portMUX_TYPE mux = portMUX_INITIALIZER_UNLOCKED;
static item_t *cb_it, *wk_it;  /* the callbacks' item and the worker's */
static hifi_ble_rx_t *rxb;     /* the callbacks' long-write buffer */
static hifi_ble_snap_t *snap;  /* info, as read (callbacks) */
static hifi_ble_snap_t *next;  /* info, as the worker last built it */
static char *out;              /* the worker's reply line */
static uint8_t *frame;

static esp_gatt_if_t gif_s = ESP_GATT_IF_NONE;
static uint16_t h_svc, h_info, h_rx, h_tx, h_cccd;
static bool cbs, table;
static volatile bool linked, encrypted, notify_on, congested, adv_on, hold_req;
static volatile uint16_t conn_id, mtu = HIFI_BLE_MTU_MIN;
static uint8_t peer[6];

/* the worker's own */
static hifi_ble_link_t lk;
static hifi_ble_setup_t setup;
static bool booted;
static char dev[13], name4[16];

static uint64_t ms(void) { return (uint64_t) (esp_timer_get_time() / 1000); }

/* on Bluedroid's task */
static void post(ev_t ev, bool ok, const char *data, size_t n) {
	item_t *it = cb_it;
	it->ev = ev;
	it->ok = ok;
	it->len = (uint16_t) (n > HIFI_BLE_LINE_MAX ? HIFI_BLE_LINE_MAX : n);
	if (data && it->len) memcpy(it->data, data, it->len);
	it->data[it->len] = 0;
	if (xQueueSend(q, it, 0) != pdTRUE) ESP_LOGW(TAG, "queue full");
}

/* ------------------------------------------------------------- advertising */

static esp_ble_adv_params_t adv_params = {
	.adv_int_min = 0xA0, /* 100 ms */
	.adv_int_max = 0x140, /* 200 ms */
	.adv_type = ADV_TYPE_IND,
	.own_addr_type = BLE_ADDR_TYPE_PUBLIC,
	.channel_map = ADV_CHNL_ALL,
	.adv_filter_policy = ADV_FILTER_ALLOW_SCAN_ANY_CON_ANY,
};

static void adv_set(bool on) {
	if (on == adv_on) return;
	adv_on = on;
	if (!on) {
		esp_ble_gap_stop_advertising();
		return;
	}
	/* flags and the service UUID (21 of 31 bytes); the name in the scan response */
	uint8_t raw[3 + 18], *p = raw;
	*p++ = 2, *p++ = ESP_BLE_AD_TYPE_FLAG, *p++ = ESP_BLE_ADV_FLAG_GEN_DISC | ESP_BLE_ADV_FLAG_BREDR_NOT_SPT;
	*p++ = 17, *p++ = ESP_BLE_AD_TYPE_128SRV_CMPL;
	memcpy(p, SVC_UUID, 16);
	uint8_t sr[2 + 9];
	size_t n = strlen(name4);
	sr[0] = (uint8_t) (n + 1), sr[1] = ESP_BLE_AD_TYPE_NAME_CMPL;
	memcpy(sr + 2, name4, n);
	esp_ble_gap_config_scan_rsp_data_raw(sr, 2 + n);
	/* advertising starts when the data is set (gap_cb) */
	if (esp_ble_gap_config_adv_data_raw(raw, sizeof(raw)) != ESP_OK) adv_on = false;
}

static void gap_cb(esp_gap_ble_cb_event_t event, esp_ble_gap_cb_param_t *p) {
	switch (event) {
	case ESP_GAP_BLE_ADV_DATA_RAW_SET_COMPLETE_EVT:
		if (adv_on && !linked) esp_ble_gap_start_advertising(&adv_params);
		break;
	case ESP_GAP_BLE_ADV_START_COMPLETE_EVT:
		if (p->adv_start_cmpl.status != ESP_BT_STATUS_SUCCESS) adv_on = false;
		else if (!adv_on || linked) esp_ble_gap_stop_advertising(); /* a start queued before a stop */
		break;
	case ESP_GAP_BLE_SEC_REQ_EVT:
		esp_ble_gap_security_rsp(p->ble_security.ble_req.bd_addr, true);
		break;
	case ESP_GAP_BLE_AUTH_CMPL_EVT: {
		/* SC only: anything less (or a failure) drops the link */
		bool ok = p->ble_security.auth_cmpl.success && (p->ble_security.auth_cmpl.auth_mode & ESP_LE_AUTH_REQ_SC_ONLY);
		if (!linked || memcmp(p->ble_security.auth_cmpl.bd_addr, peer, 6)) break;
		encrypted = ok;
		if (!ok) esp_ble_gap_disconnect(peer);
		post(EV_SEC, ok, NULL, 0);
		break;
	}
	default:
		break;
	}
}

/* ------------------------------------------------------------------ server */

static void rsp(esp_gatt_if_t gif, esp_ble_gatts_cb_param_t *p, esp_gatt_status_t st, esp_gatt_rsp_t *r) {
	esp_ble_gatts_send_response(gif, p->write.conn_id, p->write.trans_id, st, r);
}

static void on_read(esp_gatt_if_t gif, esp_ble_gatts_cb_param_t *p) {
	static esp_gatt_rsp_t r;
	memset(&r, 0, sizeof(r));
	r.attr_value.handle = p->read.handle;
	r.attr_value.offset = p->read.offset;
	const char *d;
	size_t n;
	if (p->read.offset == 0) {
		portENTER_CRITICAL(&mux);
		*snap = *next;
		portEXIT_CRITICAL(&mux);
	}
	if (!hifi_ble_snap_read(snap, p->read.offset, mtu, &d, &n)) {
		esp_ble_gatts_send_response(gif, p->read.conn_id, p->read.trans_id, ESP_GATT_INVALID_OFFSET, NULL);
		return;
	}
	if (n > sizeof(r.attr_value.value)) n = sizeof(r.attr_value.value);
	memcpy(r.attr_value.value, d, n);
	r.attr_value.len = (uint16_t) n;
	esp_ble_gatts_send_response(gif, p->read.conn_id, p->read.trans_id, ESP_GATT_OK, &r);
}

static esp_gatt_status_t rx_status(hifi_ble_rx_err_t e) {
	return e == HIFI_BLE_RX_OK ? ESP_GATT_OK : e == HIFI_BLE_RX_OFFSET ? ESP_GATT_INVALID_OFFSET : ESP_GATT_INVALID_ATTR_LEN;
}

static void on_write(esp_gatt_if_t gif, esp_ble_gatts_cb_param_t *p) {
	if (p->write.handle == h_cccd) {
		if (p->write.len == 2) notify_on = p->write.value[0] & 1;
		return; /* auto-answered */
	}
	if (p->write.handle != h_rx) return;
	post(EV_WRITE, true, NULL, 0);
	if (!p->write.is_prep) {
		hifi_ble_rx_err_t e = hifi_ble_rx_write(rxb, p->write.value, p->write.len);
		if (p->write.need_rsp) rsp(gif, p, rx_status(e), NULL);
		if (e == HIFI_BLE_RX_OK) post(EV_LINE, true, rxb->buf, rxb->len);
		return;
	}
	hifi_ble_rx_err_t e = hifi_ble_rx_prep(rxb, p->write.offset, p->write.value, p->write.len);
	static esp_gatt_rsp_t r;
	memset(&r, 0, sizeof(r));
	r.attr_value.handle = p->write.handle;
	r.attr_value.offset = p->write.offset;
	r.attr_value.len = p->write.len;
	memcpy(r.attr_value.value, p->write.value, p->write.len);
	rsp(gif, p, rx_status(e), &r);
}

static void gatts_cb(esp_gatts_cb_event_t event, esp_gatt_if_t gif, esp_ble_gatts_cb_param_t *p) {
	switch (event) {
	case ESP_GATTS_REG_EVT:
		if (p->reg.app_id != APP_ID || p->reg.status != ESP_GATT_OK) break;
		gif_s = gif;
		esp_ble_gatts_create_attr_tab(DB, gif, IDX_N, 0);
		break;
	case ESP_GATTS_CREAT_ATTR_TAB_EVT:
		if (p->add_attr_tab.status == ESP_GATT_OK && p->add_attr_tab.num_handle == IDX_N) {
			h_svc = p->add_attr_tab.handles[IDX_SVC];
			h_info = p->add_attr_tab.handles[IDX_INFO];
			h_rx = p->add_attr_tab.handles[IDX_RX];
			h_tx = p->add_attr_tab.handles[IDX_TX];
			h_cccd = p->add_attr_tab.handles[IDX_TX_CCCD];
			esp_ble_gatts_start_service(h_svc);
		}
		break;
	case ESP_GATTS_START_EVT:
		if (p->start.status == ESP_GATT_OK && p->start.service_handle == h_svc) table = true;
		break;
	case ESP_GATTS_CONNECT_EVT:
		if (gif != gif_s) break;
		if (linked) { /* one link: BTDM_CTRL_BLE_MAX_CONN=1 should make this rare */
			esp_ble_gap_disconnect(p->connect.remote_bda);
			break;
		}
		linked = true;
		encrypted = notify_on = congested = false;
		adv_on = false; /* a connect ends advertising */
		conn_id = p->connect.conn_id;
		memcpy(peer, p->connect.remote_bda, 6);
		hifi_ble_rx_reset(rxb);
		esp_ble_set_encryption(peer, ESP_BLE_SEC_ENCRYPT_NO_MITM);
		post(EV_UP, true, NULL, 0);
		break;
	case ESP_GATTS_DISCONNECT_EVT:
		if (gif != gif_s || !linked || p->disconnect.conn_id != conn_id) break;
		linked = encrypted = notify_on = false;
		mtu = HIFI_BLE_MTU_MIN;
		hifi_ble_rx_reset(rxb);
		xSemaphoreGive(space_sem);
		post(EV_DOWN, true, NULL, 0);
		break;
	case ESP_GATTS_MTU_EVT:
		if (linked && p->mtu.conn_id == conn_id) mtu = p->mtu.mtu;
		break;
	case ESP_GATTS_READ_EVT:
		if (gif == gif_s && p->read.handle == h_info && p->read.need_rsp) on_read(gif, p);
		break;
	case ESP_GATTS_WRITE_EVT:
		if (gif == gif_s && linked && p->write.conn_id == conn_id) on_write(gif, p);
		break;
	case ESP_GATTS_EXEC_WRITE_EVT:
		if (gif != gif_s || p->exec_write.conn_id != conn_id) break;
		esp_ble_gatts_send_response(gif, p->exec_write.conn_id, p->exec_write.trans_id, ESP_GATT_OK, NULL);
		if (hifi_ble_rx_exec(rxb, p->exec_write.exec_write_flag == ESP_GATT_PREP_WRITE_EXEC))
			post(EV_LINE, true, rxb->buf, rxb->len);
		break;
	case ESP_GATTS_CONGEST_EVT:
		congested = p->congest.congested;
		if (!congested) xSemaphoreGive(space_sem);
		break;
	default:
		break;
	}
}

/* ------------------------------------------------------------- Wi-Fi join */

/* the join asked for (POST /api/v1/wifi, over BLE or the LAN) and how it went:
 * the info's joining or fail-with-reason (hifi_ble_join_*). The event loop's
 * task writes it, the worker reads it. */
static hifi_ble_join_t join;
static portMUX_TYPE join_mux = portMUX_INITIALIZER_UNLOCKED;
static volatile bool ev_wifi, ev_ip;

static bool join_is(const uint8_t *ssid, size_t n) {
	return join.st == HIFI_BLE_JOIN_ON && strlen(join.ssid) == n && !memcmp(join.ssid, ssid, n);
}

static void on_net(void *arg, esp_event_base_t base, int32_t id, void *data) {
	uint64_t now = ms();
	if (base == WIFI_EVENT && id == WIFI_EVENT_STA_CONNECTED) {
		wifi_event_sta_connected_t *e = data;
		portENTER_CRITICAL(&join_mux);
		if (join_is(e->ssid, e->ssid_len)) hifi_ble_join_assoc(&join, now);
		portEXIT_CRITICAL(&join_mux);
	} else if (base == WIFI_EVENT && id == WIFI_EVENT_STA_DISCONNECTED) {
		wifi_event_sta_disconnected_t *e = data;
		portENTER_CRITICAL(&join_mux);
		if (join_is(e->ssid, e->ssid_len)) hifi_ble_join_disc(&join, e->reason, now);
		portEXIT_CRITICAL(&join_mux);
	} else if (base == IP_EVENT && id == IP_EVENT_STA_GOT_IP) {
		wifi_ap_record_t ap;
		bool got = esp_wifi_sta_get_ap_info(&ap) == ESP_OK;
		portENTER_CRITICAL(&join_mux);
		hifi_ble_join_ip(&join, got && !strncmp((const char *) ap.ssid, join.ssid, sizeof(ap.ssid)), now);
		portEXIT_CRITICAL(&join_mux);
	}
}

/* from the worker's tick, until the default event loop takes them */
static void ev_register(void) {
	if (!ev_wifi) ev_wifi = esp_event_handler_register(WIFI_EVENT, ESP_EVENT_ANY_ID, on_net, NULL) == ESP_OK;
	if (!ev_ip) ev_ip = esp_event_handler_register(IP_EVENT, IP_EVENT_STA_GOT_IP, on_net, NULL) == ESP_OK;
}

void hifi_ble_esp_join(const char *ssid) {
	portENTER_CRITICAL(&join_mux);
	hifi_ble_join_start(&join, ssid, ms());
	portEXIT_CRITICAL(&join_mux);
}

/* ------------------------------------------------------------------ worker */

static void rnd16(uint8_t r[HIFI_BLE_NONCE_BYTES]) { esp_fill_random(r, HIFI_BLE_NONCE_BYTES); }

/* info as the next read will see it */
static void build_info(void) {
	static hifi_info_t hi; /* the name is read again whenever no phone is linked */
	static bool have_hi;
	if (!have_hi || !lk.up) {
		hifi_ops.info(&hi);
		have_hi = true;
	}
	bool owner, window, conf, up;
	hifi_remote_ble_state(dev, &owner, &window);
	hifi_remote_up(&conf, &up);
	wifi_config_t wc;
	wifi_ap_record_t ap;
	bool saved = esp_wifi_get_config(WIFI_IF_STA, &wc) == ESP_OK && wc.sta.ssid[0];
	bool sta = hifi_net_ip(NULL, 0) && esp_wifi_sta_get_ap_info(&ap) == ESP_OK;
	char ssid[33];
	snprintf(ssid, sizeof(ssid), "%s", sta ? (const char *) ap.ssid : saved ? (const char *) wc.sta.ssid : "");
	hifi_ble_wifi_t wifi = sta ? HIFI_BLE_WIFI_STA : saved ? HIFI_BLE_WIFI_JOINING : HIFI_BLE_WIFI_NONE;
	const char *reason = NULL;
	portENTER_CRITICAL(&join_mux);
	hifi_ble_join_state_t js = hifi_ble_join_check(&join, ms());
	if (js != HIFI_BLE_JOIN_IDLE) { /* a join asked for: its network, joining or failed */
		wifi = js == HIFI_BLE_JOIN_FAIL ? HIFI_BLE_WIFI_FAIL : HIFI_BLE_WIFI_JOINING;
		reason = js == HIFI_BLE_JOIN_FAIL ? join.reason : NULL;
		snprintf(ssid, sizeof(ssid), "%s", join.ssid);
	}
	portEXIT_CRITICAL(&join_mux);
	hifi_ble_info_t in = {
		.dev = dev, .model = hi.model, .name = hi.name, .fw = hi.fw,
		.owner = owner, .window = window, .relay = up,
		.wifi = wifi, .reason = reason,
		.ssid = ssid[0] ? ssid : NULL,
		.nonce = lk.up ? lk.nonce : "",
	};
	static hifi_ble_snap_t s;
	int n = hifi_ble_info_json(&in, s.buf, sizeof(s.buf));
	s.len = n > 0 ? (size_t) n : 0;
	s.have = n > 0;
	portENTER_CRITICAL(&mux);
	*next = s;
	portEXIT_CRITICAL(&mux);
}

/* one line out on tx, in frames */
static void send_line(char *buf, size_t n) {
	if (!linked || !encrypted || !notify_on) return;
	n = hifi_ws_tag(buf, n, OUT_CAP, "reply");
	if (!n) return;
	hifi_ble_tx_t t;
	hifi_ble_tx_start(&t, buf, n);
	size_t f;
	uint16_t m = mtu;
	while ((f = hifi_ble_tx_next(&t, m, frame, MTU_WANT)) > 0) {
		for (int tries = 0; linked && congested && tries < 50; tries++) xSemaphoreTake(space_sem, pdMS_TO_TICKS(100));
		if (!linked) return;
		if (esp_ble_gatts_send_indicate(gif_s, conn_id, h_tx, (uint16_t) f, frame, false) != ESP_OK) {
			ESP_LOGW(TAG, "notify refused");
			return;
		}
	}
}

static uint64_t blink_until;

static void run_line(const item_t *it) {
	hifi_ble_line_t kind = hifi_ble_line_kind(it->data, it->len);
	int st;
	if (kind == HIFI_BLE_LINE_HELLO) {
		bool blink = hifi_ble_link_hello(&lk, ms());
		st = blink ? 200 : 429;
		if (blink) {
			if (!blink_until) led_blink_pushed(LED_GREEN, 150, 150);
			blink_until = ms() + 3000;
			hifi_chime_hello();
		}
		snprintf(out, OUT_CAP, "{\"status\":%d}", st);
	} else {
		st = hifi_remote_ble_line(it->data, it->len, lk.nonce, out, OUT_CAP);
		hifi_ble_link_result(&lk, kind, st);
	}
	send_line(out, strlen(out));
}

static void tick(void) {
	uint64_t now = ms();
	if (!booted) {
		wifi_config_t wc;
		if (esp_wifi_get_config(WIFI_IF_STA, &wc) != ESP_OK) return; /* Wi-Fi isn't up yet */
		hifi_ble_setup_boot(&setup, now, wc.sta.ssid[0] != 0, false);
		booted = true;
	}
	if (!ev_wifi || !ev_ip) ev_register();
	if (hold_req) {
		hold_req = false;
		bool was = setup.on;
		hifi_ble_setup_hold(&setup, now);
		if (!was && lk.up) {
			uint8_t r[HIFI_BLE_NONCE_BYTES];
			rnd16(r);
			hifi_ble_link_renonce(&lk, r);
		}
	}
	bool conf, up;
	hifi_remote_up(&conf, &up);
	bool on = hifi_ble_setup_check(&setup, now, lk.up, lk.owner_in, up);
	if (lk.up) {
		hifi_ble_drop_t d = hifi_ble_link_check(&lk, now, on);
		if (d != HIFI_BLE_KEEP) {
			ESP_LOGI(TAG, "dropping the link (%d)", (int) d);
			esp_ble_gap_disconnect(peer);
		}
	}
	if (blink_until && now >= blink_until) {
		led_unpush(LED_GREEN);
		blink_until = 0;
	}
	build_info();
	if (table) adv_set(on && !linked);
}

static void task_main(void *arg) {
	uint64_t last = 0;
	for (;;) {
		if (xQueueReceive(q, wk_it, pdMS_TO_TICKS(250)) == pdTRUE) {
			uint64_t now = ms();
			switch (wk_it->ev) {
			case EV_UP: {
				uint8_t r[HIFI_BLE_NONCE_BYTES];
				rnd16(r);
				hifi_ble_link_up(&lk, now, r);
				build_info();
				break;
			}
			case EV_DOWN:
				hifi_ble_link_down(&lk);
				hifi_ble_setup_link_down(&setup, now);
				break;
			case EV_SEC:
				ESP_LOGI(TAG, "link %s", wk_it->ok ? "encrypted (SC)" : "refused: not SC");
				break;
			case EV_WRITE:
				hifi_ble_link_write(&lk, now);
				break;
			case EV_LINE:
				if (lk.up) run_line(wk_it);
				break;
			}
		}
		if (ms() - last >= 1000) {
			last = ms();
			tick();
		}
	}
}

/* ------------------------------------------------------------------- start */

/* the callbacks, the security rules and the GATT app; again until Bluedroid is up */
static bool reg(void) {
	if (esp_bluedroid_get_status() != ESP_BLUEDROID_STATUS_ENABLED) return false;
	if (!cbs) {
		if (esp_ble_gap_register_callback(gap_cb) != ESP_OK || esp_ble_gatts_register_callback(gatts_cb) != ESP_OK) return false;
		esp_ble_gatt_set_local_mtu(MTU_WANT);
		esp_ble_auth_req_t auth = ESP_LE_AUTH_REQ_SC_ONLY; /* SC, no bonding, no MITM (no screen) */
		esp_ble_io_cap_t io = ESP_IO_CAP_NONE;
		uint8_t ks = 16, keys = ESP_BLE_ENC_KEY_MASK | ESP_BLE_ID_KEY_MASK, only = ESP_BLE_ONLY_ACCEPT_SPECIFIED_AUTH_ENABLE;
		esp_ble_gap_set_security_param(ESP_BLE_SM_AUTHEN_REQ_MODE, &auth, 1);
		esp_ble_gap_set_security_param(ESP_BLE_SM_IOCAP_MODE, &io, 1);
		esp_ble_gap_set_security_param(ESP_BLE_SM_MAX_KEY_SIZE, &ks, 1);
		esp_ble_gap_set_security_param(ESP_BLE_SM_MIN_KEY_SIZE, &ks, 1);
		esp_ble_gap_set_security_param(ESP_BLE_SM_SET_INIT_KEY, &keys, 1);
		esp_ble_gap_set_security_param(ESP_BLE_SM_SET_RSP_KEY, &keys, 1);
		esp_ble_gap_set_security_param(ESP_BLE_SM_ONLY_ACCEPT_SPECIFIED_SEC_AUTH, &only, 1);
		cbs = true;
	}
	if (gif_s == ESP_GATT_IF_NONE) esp_ble_gatts_app_register(APP_ID);
	else if (!h_svc) esp_ble_gatts_create_attr_tab(DB, gif_s, IDX_N, 0);
	return true;
}

static void reg_task(void *arg) {
	/* Bluedroid comes up with the A2DP sink, a few seconds after boot */
	for (int i = 0; i < 120 && !table; i++) {
		reg();
		vTaskDelay(pdMS_TO_TICKS(1000));
	}
	if (!table) ESP_LOGW(TAG, "the GATT service didn't start: no setup link");
	vTaskDelete(NULL);
}

void hifi_ble_esp_start(void) {
	if (worker) return;
	const uint32_t ps = MALLOC_CAP_SPIRAM;
	uint8_t *qmem = heap_caps_malloc(QLEN * sizeof(item_t), ps);
	StackType_t *stack = heap_caps_malloc(STACK, ps);
	cb_it = heap_caps_calloc(1, sizeof(item_t), ps);
	wk_it = heap_caps_calloc(1, sizeof(item_t), ps);
	rxb = heap_caps_calloc(1, sizeof(*rxb), ps);
	snap = heap_caps_calloc(1, sizeof(*snap), ps);
	next = heap_caps_calloc(1, sizeof(*next), ps);
	out = heap_caps_malloc(OUT_CAP, ps);
	frame = heap_caps_malloc(MTU_WANT, ps);
	space_sem = xSemaphoreCreateBinary();
	if (!qmem || !stack || !cb_it || !wk_it || !rxb || !snap || !next || !out || !frame || !space_sem) {
		ESP_LOGE(TAG, "out of memory: no setup link");
		return; /* what was taken stays: this runs once, at boot */
	}
	snprintf(name4, sizeof(name4), "HiFi-XXXX");
	char d[13];
	bool o, w;
	hifi_remote_ble_state(d, &o, &w);
	size_t n = strlen(d);
	if (n >= 4) snprintf(name4, sizeof(name4), "HiFi-%s", d + n - 4);
	for (char *c = name4 + 5; *c; c++)
		if (*c >= 'a' && *c <= 'f') *c -= 32;
	q = xQueueCreateStatic(QLEN, sizeof(item_t), qmem, &q_ctl);
	worker = xTaskCreateStaticPinnedToCore(task_main, "hifi_ble", STACK, NULL, ESP_TASK_PRIO_MIN + 4, stack, &worker_tcb, 0);
	xTaskCreatePinnedToCore(reg_task, "hifi_ble_reg", 3072, NULL, ESP_TASK_PRIO_MIN + 2, NULL, 0);
}

/* a - + hold (hifi_main.c's pair_poll): setup mode for the window's 90 s */
void hifi_ble_esp_hold(void) {
	hold_req = true; /* the worker's next tick takes it (the button task can't use post's item) */
}
