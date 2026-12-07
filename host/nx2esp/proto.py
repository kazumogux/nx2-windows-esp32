"""USB CDC control protocol framing (see docs/architecture.md).

Wire format: COBS( [type:u8][seq:u8][payload...][crc32:u32 LE] ) + 0x00
CRC32 (IEEE) covers type..payload. Mirror of firmware/main/proto.c.
"""

from __future__ import annotations

import binascii
import struct

MAX_PAYLOAD = 16384

# Host -> ESP32 commands
CMD_HELLO = 0x01
CMD_AP_START = 0x02
CMD_AP_STOP = 0x03
CMD_SET_ADVERTISEMENT = 0x04
CMD_RAW_TX = 0x05
CMD_SET_DATA_KEY = 0x06
CMD_INSTALL_PAIRWISE_KEY = 0x07
CMD_ETH_TX = 0x08
CMD_SET_PEER = 0x09
CMD_LISTEN = 0x0A
CMD_STREAM_DATA = 0x0B
CMD_STREAM_CLOSE = 0x0C
CMD_STREAM_CREDIT = 0x0D
CMD_SET_PROMISCUOUS = 0x0E
CMD_DEAUTH = 0x0F
CMD_GET_STATS = 0x10

# ESP32 -> host responses / events
EVT_ACK = 0x81
EVT_STA_CONNECTED = 0x82
EVT_STA_DISCONNECTED = 0x83
EVT_ETH_RX = 0x84
EVT_RAW_RX = 0x85
EVT_TCP_ACCEPT = 0x86
EVT_STREAM_DATA = 0x87
EVT_TCP_CLOSED = 0x88
EVT_STREAM_CREDIT = 0x89
EVT_LOG = 0x8A


def _cobs_encode(data: bytes) -> bytes:
    # Chunked (not per-byte): bulk delivery pushes ~770 MB through
    # here, a Python per-byte loop caps host throughput.
    out = bytearray()
    i, n = 0, len(data)
    while True:
        z = data.find(b"\x00", i, min(n, i + 254))
        if z < 0:
            end = min(n, i + 254)
            out.append(end - i + 1)
            out += data[i:end]
            i = end
            if i >= n:
                break
        else:
            out.append(z - i + 1)
            out += data[i:z]
            i = z + 1
            if i > n:
                break
            if i == n:
                out.append(1)
                break
    return bytes(out)


def _cobs_decode(data: bytes) -> bytes:
    out = bytearray()
    i = 0
    while i < len(data):
        code = data[i]
        i += 1
        if code == 0 or i + code - 1 > len(data):
            raise ValueError("invalid COBS block")
        out.extend(data[i : i + code - 1])
        i += code - 1
        if code < 0xFF and i < len(data):
            out.append(0)
    return bytes(out)


def encode(type_: int, seq: int, payload: bytes = b"") -> bytes:
    if len(payload) > MAX_PAYLOAD:
        raise ValueError(f"payload too large: {len(payload)}")
    body = bytes((type_, seq)) + payload
    crc = binascii.crc32(body) & 0xFFFFFFFF
    return _cobs_encode(body + struct.pack("<I", crc)) + b"\x00"


def decode(wire: bytes) -> tuple[int, int, bytes]:
    """Decode one COBS block without the trailing 0x00."""
    plain = _cobs_decode(wire)
    if len(plain) < 6:
        raise ValueError("frame too short")
    body, crc_raw = plain[:-4], plain[-4:]
    (want_crc,) = struct.unpack("<I", crc_raw)
    if binascii.crc32(body) & 0xFFFFFFFF != want_crc:
        raise ValueError("CRC mismatch")
    return body[0], body[1], body[2:]


class FrameReader:
    """Incremental splitter: feed bytes, get complete messages."""

    def __init__(self) -> None:
        self._buf = bytearray()

    def feed(self, data: bytes) -> list[tuple[int, int, bytes]]:
        messages = []
        self._buf.extend(data)
        while True:
            idx = self._buf.find(b"\x00")
            if idx < 0:
                break
            block = bytes(self._buf[:idx])
            del self._buf[: idx + 1]
            if not block:
                continue
            try:
                messages.append(decode(block))
            except ValueError:
                # Drop corrupt frames; resync at next delimiter.
                continue
        return messages
