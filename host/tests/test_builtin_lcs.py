import os
import struct
import sys
import threading

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from nx2esp import compare_builtin, lcs_protocol as lcs


def test_advertise_data_layout():
    data = lcs.build_lcs_advertise_data(
        nickname="PCUpdater", session_token=0x12345678,
        accept_join=True, current_members=2, max_members=8,
        lobby_state=2, carrier_title_id=0x0100152000022000,
        carrier_app_version=0, carrier_size=0,
        carrier_display_version="3.0.4")
    assert len(data) == 256
    assert data[0] == 0x13 and data[1] == 1 and data[2] == 2
    assert data[3] == 8 and data[4] == 1 and data[6] == 2
    assert struct.unpack_from(">I", data, 0x10)[0] == 0x12345678
    assert data[0x17:0x17 + 9] == b"PCUpdater"
    assert data[0xD8] == 4
    assert struct.unpack_from(">Q", data, 0xE0)[0] == 0x0100152000022000
    assert data[0xF0:0xF5] == b"3.0.4"


def _join_payload(nickname="Test Switch 2"):
    payload = bytearray(0x188)
    payload[1] = 1
    nick = nickname.encode()
    payload[3:3 + len(nick)] = nick
    payload[0x88 + 0x0C:0x88 + 0x10] = (0x58507640).to_bytes(4, "little")
    payload[0x88 + 0x1B] = 1
    return bytes(payload) + bytes(range(0x88))


def test_parse_join_and_builders():
    client = lcs.parse_join_payload(_join_payload())
    assert client.nickname == "Test Switch 2"
    assert client.app_count == 1
    assert client.peer_version == 0x58507640
    assert client.has_exfat is False
    assert client.platform == 1
    assert client.app_block == bytes(range(0x88))

    ack = lcs.build_join_ack(2)
    assert ack[:8] == struct.pack(">BBHI", 0x10, 0x07, 0, 4)
    assert struct.unpack(">I", ack[8:])[0] == 2

    lobby = lcs.build_lobby_state_broadcast(
        [(1, "PCUpdater"), (2, client.nickname)],
        app_block=client.app_block)
    tag, msg_id, _pad, length = struct.unpack(">BBHI", lobby[:8])
    assert (tag, msg_id) == (0x10, 0x09)
    assert length == 8 + 0x88 + 2 * 0x8C
    assert lobby[8] == 1 and lobby[9] == 2

    assign = lcs.build_assign_receiver("169.254.31.1", 1, bytes(256))
    assert struct.unpack(">BBHI", assign[:8]) == (0x10, 0x10, 0, 0x110)
    assert assign[8] == 2 and assign[9] == 0x14
    assert assign[12:16] == bytes((169, 254, 31, 1))


class FakeConn:
    def __init__(self, incoming=b""):
        self.incoming = bytearray(incoming)
        self.sent = bytearray()

    def recv(self, size):
        chunk = bytes(self.incoming[:size])
        del self.incoming[:size]
        return chunk

    def sendall(self, data):
        self.sent += data

    def settimeout(self, _timeout):
        pass

    def close(self):
        pass


def test_recv_framing_and_clean_close():
    conn = FakeConn(lcs.frame_message(0x06, b"\x00\x00\x00\x01"))
    assert lcs.recv_lcs_message(conn) == (0x06, b"\x00\x00\x00\x01")
    assert lcs.recv_lcs_message(FakeConn()) is None


def test_server_sequence_synthetic():
    """Full lobby sequence against a scripted peer (no hardware)."""
    incoming = b"".join([
        lcs.frame_message(lcs.MSG_CLIENT_JOIN, _join_payload()),
        lcs.frame_message(lcs.MSG_CLIENT_RESYNC_JOIN, _join_payload()),
        lcs.frame_message(lcs.MSG_PHASE_ACK, bytes(260)),
        lcs.frame_message(lcs.MSG_ASSIGN_ACK, bytes(260)),
        lcs.frame_message(lcs.MSG_TRANSFER_DONE),
    ])
    conn = FakeConn(incoming)
    events = []
    server = lcs.LcsHostServer(
        bind_ip="169.254.31.1", sender_ip="169.254.31.1",
        delivery_info=bytes(256), host_nickname="PCUpdater",
        auto_start=True,
        on_client_joined=lambda _c: events.append("joined"),
        on_transfer_started=lambda: events.append("started"),
        on_client_left=lambda: events.append("left"))
    server._handle_client(conn, threading.Event())
    assert events == ["joined", "started", "left"]
    # Sent: ACK, lobby, start, phase, assign -- in that order.
    sent = bytes(conn.sent)
    ids = []
    while sent:
        _tag, msg_id, _pad, length = struct.unpack(">BBHI", sent[:8])
        ids.append(msg_id)
        sent = sent[8 + length:]
    assert ids == [0x07, 0x09, 0x0A, 0x0C, 0x10], ids


def test_compare_lcs_same_implementation_passes():
    results = compare_builtin.compare_lcs(lcs, lcs)
    assert results and all(ok for _n, ok in results), results


if __name__ == "__main__":
    test_advertise_data_layout()
    test_parse_join_and_builders()
    test_recv_framing_and_clean_close()
    test_server_sequence_synthetic()
    test_compare_lcs_same_implementation_passes()
    print("builtin lcs ok")
