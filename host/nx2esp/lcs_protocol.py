"""Self-written LCS lobby protocol (stage 2 PC_SERVER replacement).

Written from the protocol layout documented in LCS_PROTOCOL.md
(256-byte LcsAdvertiseData, 8-byte framing on TCP 55555, message
IDs and payload shapes) plus the message sequence observed in
successful hardware logs (JOIN -> ACK/lobby -> 0x18 -> 0x0d ->
0x10 trigger -> 0x11 -> 0x1a).  It does not contain PC_SERVER
code; the legacy user-supplied ``lcs_host.py`` remains the
default and this module is opt-in (``--builtin-lcs``) until
``compare_builtin`` byte-compares it against the legacy module
on the operator's PC and a hardware round validates it.

Secret extraction (``nx1_keys.py``) is intentionally not
replaced here: no public specification in this project covers
deriving the four RAM secrets from prod.keys + a Switch 1 dump,
and guessing that derivation could silently break key material.
"""

from __future__ import annotations

import logging
import socket
import struct
import threading
from dataclasses import dataclass

LOG = logging.getLogger("lcs_host")

LCS_CTRL_PORT = 55555
FRAME_TAG = 0x10
ADVERTISE_VERSION = 0x13
MAX_PAYLOAD = 1024 * 1024

MSG_CLIENT_JOIN = 0x05
MSG_CLIENT_LEAVE = 0x06
MSG_JOIN_ACK = 0x07
MSG_ERROR = 0x08
MSG_LOBBY_STATE = 0x09
MSG_START_COMM = 0x0A
MSG_PHASE = 0x0C
MSG_PHASE_ACK = 0x0D
MSG_ASSIGN_SENDER = 0x0E
MSG_ASSIGN_RECEIVER = 0x10
MSG_ASSIGN_ACK = 0x11
MSG_CLIENT_RESYNC_JOIN = 0x18
MSG_TRANSFER_DONE = 0x1A

_JOIN_BASE_LEN = 0x188
_DELIVERY_INFO_OFF = 0x88
_DELIVERY_INFO_LEN = 256
_NICKNAME_LEN = 0x81


def build_lcs_advertise_data(*, nickname: str, session_token: int,
                             accept_join: bool, current_members: int,
                             max_members: int = 8, lobby_state: int = 0,
                             carrier_title_id: int = 0,
                             carrier_app_version: int = 0,
                             carrier_size: int = 0,
                             carrier_display_version: str = "") -> bytes:
    """256-byte LcsAdvertiseData (layout per LCS_PROTOCOL.md)."""
    data = bytearray(256)
    data[0x00] = ADVERTISE_VERSION
    data[0x01] = 1 if accept_join else 0
    data[0x02] = current_members & 0xFF
    data[0x03] = max_members & 0xFF
    data[0x04] = 1 if carrier_title_id else 0  # app_count
    data[0x06] = lobby_state & 0xFF
    struct.pack_into(">I", data, 0x10, session_token & 0xFFFFFFFF)
    nick = nickname.encode("utf-8")[:127]
    data[0x17:0x17 + len(nick)] = nick
    if carrier_title_id:
        data[0xD8] = 4
        struct.pack_into(">I", data, 0xDC,
                         carrier_app_version & 0xFFFFFFFF)
        struct.pack_into(">Q", data, 0xE0,
                         carrier_title_id & 0xFFFFFFFFFFFFFFFF)
        struct.pack_into(">Q", data, 0xE8,
                         carrier_size & 0xFFFFFFFFFFFFFFFF)
        display = carrier_display_version.encode("utf-8")[:15]
        data[0xF0:0xF0 + len(display)] = display
    return bytes(data)


def frame_message(msg_id: int, payload: bytes = b"") -> bytes:
    return struct.pack(">BBHI", FRAME_TAG, msg_id & 0xFF, 0,
                       len(payload)) + payload


def _recv_exact(conn, size: int) -> bytes | None:
    chunks = []
    remaining = size
    while remaining:
        chunk = conn.recv(remaining)
        if not chunk:
            if not chunks and remaining == size:
                return None  # clean close at a boundary
            raise ConnectionError("LCS peer closed mid-message")
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def recv_lcs_message(conn) -> tuple[int, bytes] | None:
    """Read one framed LCS message; None on clean peer close."""
    header = _recv_exact(conn, 8)
    if header is None:
        return None
    tag, msg_id, _pad, payload_len = struct.unpack(">BBHI", header)
    if tag != FRAME_TAG:
        raise ValueError(f"bad LCS frame tag 0x{tag:02x}")
    if payload_len > MAX_PAYLOAD:
        raise ValueError(f"LCS payload too large: {payload_len}")
    payload = _recv_exact(conn, payload_len) if payload_len else b""
    if payload is None:
        raise ConnectionError("LCS peer closed mid-payload")
    return msg_id, payload


@dataclass
class JoinClient:
    nickname: str
    app_count: int
    flag: int
    delivery_info: bytes
    app_block: bytes
    peer_version: int | None
    has_exfat: bool | None
    platform: int | None


def parse_join_payload(payload: bytes) -> JoinClient:
    """Parse JOIN (0x05) / resync JOIN (0x18) payload.

    Layout: [0]=flag, [1]=app_count, [2]=0, [3..0x83]=nickname,
    [0x88..0x187]=256B NsSystemDeliveryInfo, then the app block
    (echoed back in lobby state).  Delivery-info fields use the
    same offsets this project writes in delivery_protocol:
    has_exfat at +0x08, version (LE) at +0x0C, platform +0x1B.
    """
    if len(payload) < _JOIN_BASE_LEN:
        raise ValueError(f"JOIN payload too short: {len(payload)}")
    nickname = payload[3:3 + _NICKNAME_LEN].split(b"\x00")[0]
    info = payload[_DELIVERY_INFO_OFF:
                   _DELIVERY_INFO_OFF + _DELIVERY_INFO_LEN]
    return JoinClient(
        nickname=nickname.decode("utf-8", "replace"),
        app_count=payload[1],
        flag=payload[0],
        delivery_info=info,
        app_block=payload[_JOIN_BASE_LEN:],
        peer_version=struct.unpack_from("<I", info, 0x0C)[0],
        has_exfat=bool(info[0x08]),
        platform=info[0x1B],
    )


def build_join_ack(member_id: int) -> bytes:
    return frame_message(MSG_JOIN_ACK,
                         struct.pack(">I", member_id & 0xFFFFFFFF))


def build_lobby_state_broadcast(members, app_block: bytes | None = None,
                                app_count: int = 1) -> bytes:
    """Lobby state: 8B header, app block, 0x8C-byte member entries."""
    if app_block is None:
        app_block = bytes(0x88)
    payload = bytearray()
    payload += bytes((app_count & 0xFF, len(members) & 0xFF))
    payload += bytes(6)
    payload += app_block
    for member_id, nickname in members:
        entry = bytearray(0x8C)
        struct.pack_into(">I", entry, 0, member_id & 0xFFFFFFFF)
        nick = nickname.encode("utf-8")[:_NICKNAME_LEN - 1]
        entry[11:11 + len(nick)] = nick
        payload += entry
    return frame_message(MSG_LOBBY_STATE, bytes(payload))


def build_start_comm() -> bytes:
    return frame_message(MSG_START_COMM)


def build_phase_notification(phase: int = 2) -> bytes:
    return frame_message(MSG_PHASE, bytes((phase & 0xFF, 0, 0, 0)))


def build_assign_receiver(sender_ip: str, sender_member_id: int,
                          delivery_info: bytes) -> bytes:
    """0x10 SystemUpdate receiver assignment (0x110-byte payload)."""
    if len(delivery_info) != _DELIVERY_INFO_LEN:
        raise ValueError("delivery_info must be 256 bytes")
    payload = bytearray(0x110)
    payload[0] = 2       # role: receiver
    payload[1] = 0x14
    payload[4:8] = socket.inet_aton(sender_ip)
    struct.pack_into(">I", payload, 8, sender_member_id & 0xFFFFFFFF)
    payload[16:16 + _DELIVERY_INFO_LEN] = delivery_info
    return frame_message(MSG_ASSIGN_RECEIVER, bytes(payload))


class LcsHostServer:
    """LCS lobby host: JOIN, lobby state, delivery trigger.

    ``socket`` is module-global so the ESP32 virtual-socket shim
    can be injected exactly as with the legacy module
    (``modules.lcs_host.socket = shim`` in ldn_host).
    """

    def __init__(self, *, bind_ip: str, sender_ip: str,
                 delivery_info: bytes, host_nickname: str = "PCUpdater",
                 port: int = LCS_CTRL_PORT, auto_start: bool = False,
                 on_client_joined=None, on_transfer_started=None,
                 on_client_left=None) -> None:
        self.bind_ip = bind_ip
        self.sender_ip = sender_ip
        self.delivery_info = delivery_info
        self.host_nickname = host_nickname
        self.port = port
        self.auto_start = auto_start
        self.on_client_joined = on_client_joined
        self.on_transfer_started = on_transfer_started
        self.on_client_left = on_client_left

    def serve(self, once: bool = False,
              stop_event: threading.Event | None = None) -> None:
        sock_mod = globals()["socket"]
        listener = sock_mod.socket(sock_mod.AF_INET,
                                   sock_mod.SOCK_STREAM)
        listener.setsockopt(sock_mod.SOL_SOCKET,
                            sock_mod.SO_REUSEADDR, 1)
        listener.bind((self.bind_ip, self.port))
        listener.listen(2)
        listener.settimeout(0.5)
        LOG.info("LcsHost listening on %s:%d (sender_ip=%s)",
                 self.bind_ip, self.port, self.sender_ip)
        try:
            while stop_event is None or not stop_event.is_set():
                try:
                    conn, addr = listener.accept()
                except TimeoutError:
                    continue
                LOG.info("LCS TCP connection from %s", addr)
                try:
                    self._handle_client(conn, stop_event)
                except Exception:
                    LOG.exception("LCS client error")
                finally:
                    try:
                        conn.close()
                    except Exception:
                        pass
                if once:
                    return
        finally:
            try:
                listener.close()
            except Exception:
                pass

    def _read_until(self, conn, wanted: int, phase: str,
                    stop_event) -> bool:
        """Read messages until ``wanted``; False if peer left."""
        while stop_event is None or not stop_event.is_set():
            try:
                msg = recv_lcs_message(conn)
            except TimeoutError:
                continue
            if msg is None:
                LOG.info("LCS peer closed connection (%s)", phase)
                return False
            msg_id, payload = msg
            LOG.info("Received %s client msg 0x%02x (len=%d)",
                     phase, msg_id, len(payload))
            if msg_id == wanted:
                return True
            if msg_id == MSG_CLIENT_LEAVE:
                return False
        return False

    def _handle_client(self, conn, stop_event) -> None:
        conn.settimeout(1.0)
        client = None
        while stop_event is None or not stop_event.is_set():
            try:
                msg = recv_lcs_message(conn)
            except TimeoutError:
                continue
            if msg is None:
                return
            msg_id, payload = msg
            if msg_id in (MSG_CLIENT_JOIN, MSG_CLIENT_RESYNC_JOIN):
                client = parse_join_payload(payload)
                break
            LOG.info("LCS msg 0x%02x before JOIN (ignored)", msg_id)
        if client is None:
            return
        LOG.info("Client JOIN: nick=%r apps=%d peer_ver=0x%08x "
                 "plat=%s has_exfat=%s", client.nickname,
                 client.app_count, client.peer_version or 0,
                 client.platform,
                 int(bool(client.has_exfat)))
        conn.sendall(build_join_ack(2))
        members = [(1, self.host_nickname), (2, client.nickname)]
        conn.sendall(build_lobby_state_broadcast(
            members, app_block=client.app_block or None,
            app_count=1 if client.app_block else 1))
        LOG.info("Sent JOIN ACK (member_id=2) + Lobby State (0x09)")
        if self.on_client_joined is not None:
            self.on_client_joined(client)
        if not self.auto_start:
            LOG.info("lcs: Lobby ready! Press Enter to trigger "
                     "Switch 2 update")
            input()
        conn.sendall(build_start_comm())
        if not self._read_until(conn, MSG_CLIENT_RESYNC_JOIN,
                                "pre-0x0c", stop_event):
            self._left()
            return
        conn.sendall(build_phase_notification(2))
        if not self._read_until(conn, MSG_PHASE_ACK,
                                "pre-0x10", stop_event):
            self._left()
            return
        if self.on_transfer_started is not None:
            self.on_transfer_started()
        conn.sendall(build_assign_receiver(
            self.sender_ip, 1, self.delivery_info))
        LOG.info("Sent SystemUpdate trigger (msg 0x10 -> %s:55556); "
                 "waiting for Ready/Leave...", self.sender_ip)
        while stop_event is None or not stop_event.is_set():
            try:
                msg = recv_lcs_message(conn)
            except TimeoutError:
                continue
            if msg is None:
                break
            msg_id, payload = msg
            LOG.info("Received post-trigger client msg 0x%02x",
                     msg_id)
            if msg_id in (MSG_CLIENT_LEAVE, MSG_TRANSFER_DONE):
                break
        self._left()

    def _left(self) -> None:
        if self.on_client_left is not None:
            self.on_client_left()
