#pragma once

#include <stddef.h>
#include <stdint.h>

#include "esp_err.h"

// TCP termination on the ESP32 (lwIP) with stream relay over USB.
// The host logic (lcs 55555 / nim 55556) runs on Windows behind a
// socket-compatible shim; see docs/architecture.md.
//
// Flow control is credit-based in both directions so neither the
// USB link nor the ESP32 buffers can be overrun by bulk data.

#define TCP_RELAY_MAX_CONN 4

esp_err_t tcp_relay_init(void);

// Start listening on a port (55555 / 55556). Accept events are
// reported to the host as EVENT_TCP_ACCEPT with a conn_id.
esp_err_t tcp_relay_listen(uint16_t port);

// Host -> peer stream data. Caller must respect credits granted via
// EVT_STREAM_CREDIT; excess data is rejected with ESP_ERR_NO_MEM.
esp_err_t tcp_relay_send(uint8_t conn_id, const uint8_t *data, size_t len);

esp_err_t tcp_relay_close(uint8_t conn_id);

// Grant receive credit for peer -> host data on a connection.
void tcp_relay_grant_credit(uint8_t conn_id, uint32_t credit);

// Register a static ARP entry for the LDN peer so lwIP does not
// depend on the peer's (ToDS=0) ARP behavior.
esp_err_t tcp_relay_set_peer(const uint8_t ip[4], const uint8_t mac[6]);

// Stop all listeners/connections (AP_STOP).
void tcp_relay_stop_all(void);
