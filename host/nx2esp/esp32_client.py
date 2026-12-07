"""ESP32 control client over USB CDC (pyserial).

Owns the serial port, command/ACK matching, and event dispatch.
Higher layers (radio_backend, virtual_socket) register callbacks
for the events they care about.
"""

from __future__ import annotations

import logging
import queue
import struct
import threading
from collections.abc import Callable

from . import proto

LOG = logging.getLogger("esp32_client")

EventCallback = Callable[[bytes], None]


class Esp32Error(RuntimeError):
    pass


class Esp32Client:
    def __init__(self, port: str, baudrate: int = 921600) -> None:
        # Import here so --help and unit tests work without pyserial.
        import serial  # type: ignore[import-not-found]

        self._serial = serial.Serial(
            port, baudrate, timeout=0.1, write_timeout=30)
        try:
            # Windows: default driver buffers are tiny; bulk USB
            # writes stall on them. No-op elsewhere.
            self._serial.set_buffer_size(rx_size=1 << 20,
                                         tx_size=1 << 20)
        except Exception:
            pass
        self._reader = proto.FrameReader()
        self._seq = 0
        self._seq_lock = threading.Lock()
        self._write_lock = threading.Lock()
        self._pending: dict[int, tuple[threading.Event, list]] = {}
        self._callbacks: dict[int, list[EventCallback]] = {}
        self._stop = threading.Event()
        self._rx_thread_id = None
        # Event callbacks run on their OWN thread, never on the RX
        # thread. Root cause of the 2026-12-06 20:27 JST gate-2
        # failure: _dispatch() invoked callbacks inline on the RX
        # thread, and the callbacks issued blocking commands
        # (install_pairwise_key / eth_tx) whose ACKs only the RX
        # thread could read -- a self-deadlock that burned the
        # full 5 s command timeout every time, delaying the LDN
        # AuthResponse past the Switch's patience (2211-0256).
        self._event_queue: queue.Queue = queue.Queue()
        self._event_thread = threading.Thread(
            target=self._event_loop, name="esp32-events", daemon=True
        )
        self._event_thread.start()
        self._thread = threading.Thread(
            target=self._rx_loop, name="esp32-rx", daemon=True
        )
        self._thread.start()

    # -- event registration -------------------------------------------------
    def on(self, event_type: int, callback: EventCallback) -> None:
        self._callbacks.setdefault(event_type, []).append(callback)

    # -- commands -------------------------------------------------------------
    def command(
        self, type_: int, payload: bytes = b"", timeout: float = 5.0
    ) -> bytes:
        """Send a command and wait for its ACK. Returns ACK extra data."""
        if threading.get_ident() == self._rx_thread_id:
            # Would self-deadlock: the ACK is read by this thread.
            raise Esp32Error(
                "command() called from RX thread (would deadlock)"
            )
        with self._seq_lock:
            self._seq = (self._seq + 1) & 0xFF or 1
            seq = self._seq
        event = threading.Event()
        result: list = []
        self._pending[seq] = (event, result)
        try:
            self._send(type_, seq, payload)
            if not event.wait(timeout):
                raise Esp32Error(f"command 0x{type_:02x} timed out")
            status, extra = result[0]
            if status != 0:
                raise Esp32Error(
                    f"command 0x{type_:02x} failed with status {status}"
                )
            return extra
        finally:
            self._pending.pop(seq, None)

    def send_noack(self, type_: int, payload: bytes = b"") -> None:
        self._send(type_, 0, payload)

    def _send(self, type_: int, seq: int, payload: bytes) -> None:
        wire = proto.encode(type_, seq, payload)
        with self._write_lock:
            self._serial.write(wire)

    # -- typed helpers ---------------------------------------------------------
    def hello(self, retries: int = 3) -> dict:
        # Right after flashing the board may still be in download
        # mode / re-enumerating USB; retry a few times before
        # giving up (user then presses RST for normal boot).
        import time as _time
        last_exc = None
        for attempt in range(1, retries + 1):
            try:
                extra = self.command(proto.CMD_HELLO, b"\x01")
                break
            except Exception as exc:
                last_exc = exc
                LOG.warning("HELLO attempt %d/%d failed: %s",
                            attempt, retries, exc)
                if attempt < retries:
                    _time.sleep(1.0)
        else:
            raise Esp32Error(
                "HELLO timed out after retries; press RST (EN) "
                "for normal boot, wait a few seconds, retry"
            ) from last_exc
        # extra: fw_version string + AP MAC[6] + chip model:u8
        mac = extra[-7:-1]
        return {
            "fw_version": extra[:-7].decode("utf-8", errors="replace"),
            "ap_mac": ":".join(f"{b:02x}" for b in mac),
            "chip_model": extra[-1],
        }

    def ap_start(self, channel: int, ssid: bytes, host_ip: str) -> None:
        import socket as _socket

        payload = (
            bytes((channel, len(ssid)))
            + ssid
            + _socket.inet_aton(host_ip)
        )
        self.command(proto.CMD_AP_START, payload, timeout=20.0)

    def ap_stop(self) -> None:
        self.command(proto.CMD_AP_STOP)

    def set_advertisement(self, frame: bytes, interval_ms: int = 100) -> None:
        self.command(
            proto.CMD_SET_ADVERTISEMENT,
            struct.pack("<H", interval_ms) + frame,
        )

    def stop_advertisement(self) -> None:
        self.command(proto.CMD_SET_ADVERTISEMENT, struct.pack("<H", 0))

    def raw_tx(self, frame: bytes) -> None:
        self.command(proto.CMD_RAW_TX, frame)

    def set_data_key(self, key: bytes) -> None:
        # Session key only; never log it.
        if len(key) != 16:
            raise ValueError("data key must be 16 bytes")
        self.command(proto.CMD_SET_DATA_KEY, key)

    def install_pairwise_key(self, mac: bytes) -> bool | None:
        """Install pairwise key; return authorization result.

        Gate-2 firmware returns one extra byte (1 = station
        authorization reported success). Older firmware returns
        nothing, reported as None.
        """
        extra = self.command(proto.CMD_INSTALL_PAIRWISE_KEY, mac)
        if not extra:
            return None
        return bool(extra[0])

    def eth_tx(self, frame: bytes) -> None:
        self.command(proto.CMD_ETH_TX, frame)

    def set_peer(self, ip: str, mac: bytes) -> None:
        import socket as _socket

        self.command(proto.CMD_SET_PEER, _socket.inet_aton(ip) + mac)

    def listen(self, port: int) -> None:
        self.command(proto.CMD_LISTEN, struct.pack("<H", port))

    def set_promiscuous(self, enable: bool, filter_flags: int) -> None:
        self.command(
            proto.CMD_SET_PROMISCUOUS,
            bytes((1 if enable else 0, filter_flags)),
        )

    def deauth(self, mac: bytes) -> None:
        self.command(proto.CMD_DEAUTH, mac)

    def get_stats(self) -> dict:
        extra = self.command(proto.CMD_GET_STATS)
        adv_count, free_heap, running = struct.unpack("<III", extra[:12])
        stats = {
            "advertisement_count": adv_count,
            "free_heap": free_heap,
            "ap_running": bool(running),
        }
        # Gate-2 firmware appends RX counters; tolerate absence.
        if len(extra) >= 32:
            rx_88b7, rx_888e, rx_arp, rx_ipv4, promisc = struct.unpack(
                "<IIIII", extra[12:32]
            )
            stats.update(
                rx_88b7=rx_88b7,
                rx_888e=rx_888e,
                rx_arp=rx_arp,
                rx_ipv4=rx_ipv4,
                promisc_forwarded=promisc,
            )
        return stats

    # -- RX loop ----------------------------------------------------------------
    def _event_loop(self) -> None:
        while True:
            item = self._event_queue.get()
            if item is None:
                return
            type_, payload = item
            for callback in self._callbacks.get(type_, []):
                try:
                    callback(payload)
                except Exception:
                    LOG.exception(
                        "event callback failed type=0x%02x", type_
                    )

    def _rx_loop(self) -> None:
        self._rx_thread_id = threading.get_ident()
        while not self._stop.is_set():
            try:
                data = self._serial.read(65536)
            except Exception as exc:  # serial disconnect etc.
                LOG.error("serial read failed: %s", exc)
                break
            if not data:
                continue
            for type_, seq, payload in self._reader.feed(data):
                self._dispatch(type_, seq, payload)

    def _dispatch(self, type_: int, seq: int, payload: bytes) -> None:
        if type_ == proto.EVT_ACK:
            if len(payload) < 5:
                return
            (status,) = struct.unpack("<i", payload[1:5])
            pending = self._pending.get(seq)
            if pending is not None:
                event, result = pending
                result.append((status, payload[5:]))
                event.set()
            return
        if type_ == proto.EVT_LOG:
            LOG.info("[esp32] %s", payload.decode("utf-8", errors="replace"))
            return
        # Never run callbacks here: they issue blocking commands
        # whose ACKs this RX thread must read (see __init__).
        self._event_queue.put((type_, payload))

    def close(self) -> None:
        self._stop.set()
        self._event_queue.put(None)
        try:
            self._serial.close()
        except Exception:
            pass
