"""Socket-compatible shim over the ESP32 TCP relay.

The LCS lobby and nim delivery logic expect real TCP sockets bound
to the LDN host IP (169.254.x.1), which does not exist as a Windows
interface. Instead, TCP is terminated by lwIP on the ESP32 and
streams are relayed over USB; this module presents that as
socket-like objects so the protocol logic can run unmodified
(see docs/radio-interface.md).

Only the subset used by those modules is implemented:
socket(AF_INET, SOCK_STREAM), setsockopt, bind, listen, accept,
settimeout, recv, sendall, close.
"""

from __future__ import annotations

import logging
import socket as _socket
import struct
import threading
import time

from . import proto
from .esp32_client import Esp32Client

LOG = logging.getLogger("virtual_socket")

AF_INET = _socket.AF_INET
SOCK_STREAM = _socket.SOCK_STREAM
SOL_SOCKET = _socket.SOL_SOCKET
SO_REUSEADDR = _socket.SO_REUSEADDR

_STREAM_CHUNK = 16384 - 1  # CMD_STREAM_DATA payload minus conn_id


class _Hub:
    """Routes ESP32 stream events to VirtualSocket instances."""

    def __init__(self, client: Esp32Client) -> None:
        self.client = client
        self._listeners: dict[int, VirtualSocket] = {}
        self._conns: dict[int, VirtualSocket] = {}
        self._lock = threading.Lock()
        client.on(proto.EVT_TCP_ACCEPT, self._on_accept)
        client.on(proto.EVT_STREAM_DATA, self._on_data)
        client.on(proto.EVT_TCP_CLOSED, self._on_closed)
        client.on(proto.EVT_STREAM_CREDIT, self._on_credit)

    def register_listener(self, port: int, listener: "VirtualSocket") -> None:
        with self._lock:
            self._listeners[port] = listener
        self.client.listen(port)

    def _on_accept(self, payload: bytes) -> None:
        conn_id = payload[0]
        (port,) = struct.unpack("<H", payload[1:3])
        peer_ip = _socket.inet_ntoa(payload[3:7])
        (peer_port,) = struct.unpack("<H", payload[7:9])
        conn = VirtualSocket(self, conn_id=conn_id)
        conn._peer = (peer_ip, peer_port)
        with self._lock:
            self._conns[conn_id] = conn
            listener = self._listeners.get(port)
        if listener is not None:
            listener._accept_queue_put(conn)
        else:
            LOG.warning("accept on unregistered port %d", port)
            conn.close()

    def _on_data(self, payload: bytes) -> None:
        conn_id, data = payload[0], payload[1:]
        with self._lock:
            conn = self._conns.get(conn_id)
        if conn is not None:
            conn._rx_put(data)

    def _on_closed(self, payload: bytes) -> None:
        conn_id = payload[0]
        with self._lock:
            conn = self._conns.pop(conn_id, None)
        if conn is not None:
            conn._rx_close()

    def _on_credit(self, payload: bytes) -> None:
        conn_id = payload[0]
        (credit,) = struct.unpack("<I", payload[1:5])
        with self._lock:
            conn = self._conns.get(conn_id)
        if conn is not None:
            conn._add_credit(credit)


class VirtualSocket:
    def __init__(
        self, hub: _Hub, conn_id: int | None = None
    ) -> None:
        self._hub = hub
        self._conn_id = conn_id
        self._peer: tuple[str, int] | None = None
        self._timeout: float | None = None
        self._rx_buf = bytearray()
        self._rx_cond = threading.Condition()
        self._rx_closed = False
        self._accept_queue: list[VirtualSocket] = []
        self._accept_cond = threading.Condition()
        self._credit = 0
        self._credit_cond = threading.Condition()
        self._closed = False
        # Send coalescing (Nagle-cork analogue): the delivery
        # code sends a
        # 16-byte reply header then the payload as separate
        # sendall() calls. Forwarded separately, the header becomes
        # a tiny TCP segment and the payload waits on delayed-ACK /
        # Nagle interaction (~0.5 s per 4 KiB content observed
        # 2026-12-06 23:32 JST). Buffer until a full USB chunk or
        # a 2 ms idle timer, and flush before recv()/close().
        self._tx_buf = bytearray()
        self._tx_lock = threading.Lock()
        # Serializes whole flushes: the 2 ms cork timer, recv()
        # and sendall() can all flush concurrently; without this
        # two flushes interleave 16 KiB chunks on the wire and
        # scramble the TCP byte stream (nim then stalls waiting
        # for content that never validates).
        self._flush_lock = threading.Lock()
        self.tx_bytes = 0  # bytes handed to the ESP32 (progress)
        self._tx_timer: threading.Timer | None = None

    # -- listener side ---------------------------------------------------
    def setsockopt(self, *args) -> None:
        pass

    def bind(self, address: tuple[str, int]) -> None:
        self._bind_addr = address

    def listen(self, backlog: int = 1) -> None:
        self._hub.register_listener(self._bind_addr[1], self)

    def accept(self) -> tuple["VirtualSocket", tuple[str, int]]:
        with self._accept_cond:
            while not self._accept_queue:
                if not self._accept_cond.wait(self._timeout):
                    raise TimeoutError("accept timed out")
            conn = self._accept_queue.pop(0)
        assert conn._peer is not None
        return conn, conn._peer

    def _accept_queue_put(self, conn: "VirtualSocket") -> None:
        with self._accept_cond:
            self._accept_queue.append(conn)
            self._accept_cond.notify()

    # -- connection side ---------------------------------------------------
    def settimeout(self, timeout: float | None) -> None:
        self._timeout = timeout

    def recv(self, bufsize: int) -> bytes:
        self._flush_tx()
        with self._rx_cond:
            while not self._rx_buf and not self._rx_closed:
                if not self._rx_cond.wait(self._timeout):
                    raise TimeoutError("recv timed out")
            data = bytes(self._rx_buf[:bufsize])
            del self._rx_buf[:bufsize]
        if data:
            # Return credit so the ESP32 may forward more.
            self._hub.client.send_noack(
                proto.CMD_STREAM_CREDIT,
                bytes((self._conn_id,)) + struct.pack("<I", len(data)),
            )
        return data

    def sendall(self, data: bytes) -> None:
        with self._tx_lock:
            self._tx_buf += data
            if len(self._tx_buf) < _STREAM_CHUNK:
                if self._tx_timer is None:
                    self._tx_timer = threading.Timer(
                        0.002, self._flush_tx)
                    self._tx_timer.daemon = True
                    self._tx_timer.start()
                return
        self._flush_tx()

    def _flush_tx(self) -> None:
        with self._flush_lock:
            self._flush_tx_locked()

    def _flush_tx_locked(self) -> None:
        with self._tx_lock:
            if self._tx_timer is not None:
                self._tx_timer.cancel()
                self._tx_timer = None
            data = bytes(self._tx_buf)
            self._tx_buf.clear()
        view = memoryview(data)
        while view:
            chunk = bytes(view[:_STREAM_CHUNK])
            self._wait_credit(len(chunk))
            self._hub.client.send_noack(
                proto.CMD_STREAM_DATA, bytes((self._conn_id,)) + chunk
            )
            self.tx_bytes += len(chunk)
            view = view[len(chunk) :]

    def close(self) -> None:
        if self._closed:
            return
        try:
            self._flush_tx()
        except Exception:
            pass
        self._closed = True
        if self._conn_id is not None:
            self._hub.client.send_noack(
                proto.CMD_STREAM_CLOSE, bytes((self._conn_id,))
            )
            self._rx_close()

    # -- hub callbacks -------------------------------------------------------
    def _rx_put(self, data: bytes) -> None:
        with self._rx_cond:
            self._rx_buf.extend(data)
            self._rx_cond.notify()

    def _rx_close(self) -> None:
        with self._rx_cond:
            self._rx_closed = True
            self._rx_cond.notify_all()
        with self._credit_cond:
            self._credit_cond.notify_all()

    def _add_credit(self, credit: int) -> None:
        with self._credit_cond:
            self._credit += credit
            self._credit_cond.notify_all()

    def _wait_credit(self, needed: int, stall_timeout: float = 120.0) -> None:
        start = time.monotonic()
        deadline = start + stall_timeout
        last_log = start
        with self._credit_cond:
            while self._credit < needed and not self._rx_closed:
                now = time.monotonic()
                if now - last_log >= 10.0:
                    last_log = now
                    LOG.warning(
                        "stream credit wait conn=%s credit=%d "
                        "needed=%d waited=%.0fs tx_bytes=%d",
                        self._conn_id, self._credit, needed,
                        now - start, self.tx_bytes)
                if now >= deadline:
                    raise TimeoutError(
                        "stream credit stall: peer/ESP32 not draining "
                        f"for {stall_timeout:.0f}s, aborting delivery")
                self._credit_cond.wait(timeout=5.0)
            if self._rx_closed and self._credit < needed:
                raise ConnectionResetError("connection closed by peer")
            self._credit -= needed


class SocketShim:
    """Drop-in replacement for the `socket` module reference inside
    lcs_host (and any code creating listening sockets the same way).
    """

    AF_INET = AF_INET
    SOCK_STREAM = SOCK_STREAM
    SOL_SOCKET = SOL_SOCKET
    SO_REUSEADDR = SO_REUSEADDR
    timeout = TimeoutError

    def __init__(self, client: Esp32Client) -> None:
        self._hub = _Hub(client)

    def socket(self, family: int, type_: int) -> VirtualSocket:
        if family != AF_INET or type_ != SOCK_STREAM:
            raise ValueError("only AF_INET/SOCK_STREAM is supported")
        return VirtualSocket(self._hub)

    # Pass through helpers some modules may use.
    inet_aton = staticmethod(_socket.inet_aton)
    inet_ntoa = staticmethod(_socket.inet_ntoa)
