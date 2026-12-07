#pragma once

#include <stddef.h>
#include <stdint.h>

// USB CDC control protocol framing (see docs/architecture.md).
// Wire format: COBS( [type:u8][seq:u8][payload...][crc32:u32 LE] ) + 0x00
// CRC32 (IEEE) covers type..payload.

#define PROTO_MAX_PAYLOAD 16384
#define PROTO_HEADER_LEN 2
#define PROTO_CRC_LEN 4
#define PROTO_MAX_FRAME (PROTO_HEADER_LEN + PROTO_MAX_PAYLOAD + PROTO_CRC_LEN)
// COBS overhead is at most 1 byte per 254 bytes, plus the delimiter.
#define PROTO_MAX_WIRE (PROTO_MAX_FRAME + PROTO_MAX_FRAME / 254 + 2)

// Host -> ESP32 commands
enum {
    CMD_HELLO = 0x01,
    CMD_AP_START = 0x02,
    CMD_AP_STOP = 0x03,
    CMD_SET_ADVERTISEMENT = 0x04,
    CMD_RAW_TX = 0x05,
    CMD_SET_DATA_KEY = 0x06,
    CMD_INSTALL_PAIRWISE_KEY = 0x07,
    CMD_ETH_TX = 0x08,
    CMD_SET_PEER = 0x09,
    CMD_LISTEN = 0x0A,
    CMD_STREAM_DATA = 0x0B,
    CMD_STREAM_CLOSE = 0x0C,
    CMD_STREAM_CREDIT = 0x0D,
    CMD_SET_PROMISCUOUS = 0x0E,
    CMD_DEAUTH = 0x0F,
    CMD_GET_STATS = 0x10,
};

// ESP32 -> host responses / events
enum {
    EVT_ACK = 0x81,
    EVT_STA_CONNECTED = 0x82,
    EVT_STA_DISCONNECTED = 0x83,
    EVT_ETH_RX = 0x84,
    EVT_RAW_RX = 0x85,
    EVT_TCP_ACCEPT = 0x86,
    EVT_STREAM_DATA = 0x87,
    EVT_TCP_CLOSED = 0x88,
    EVT_STREAM_CREDIT = 0x89,
    EVT_LOG = 0x8A,
};

uint32_t proto_crc32(const uint8_t *data, size_t len);

// Encode one message into out (must hold PROTO_MAX_WIRE bytes).
// Returns wire length including the 0x00 delimiter, or 0 on error.
size_t proto_encode(uint8_t type, uint8_t seq, const uint8_t *payload,
                    size_t payload_len, uint8_t *out, size_t out_cap);

// Decode one COBS block (without the trailing 0x00) in place.
// On success returns payload length and sets *type/*seq/*payload.
// Returns -1 on framing/CRC error.
int proto_decode(uint8_t *wire, size_t wire_len, uint8_t *type, uint8_t *seq,
                 const uint8_t **payload);
