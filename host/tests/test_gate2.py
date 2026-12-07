import os
import struct
import sys
import types

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from nx2esp import proto
from nx2esp.ldn_host import LdnHost
from nx2esp.radio_backend import Esp32RadioBackend


class FakeClient:
    def __init__(self):
        self.callbacks = {}
        self.calls = []

    def on(self, event_type, cb):
        self.callbacks[event_type] = cb

    def install_pairwise_key(self, mac):
        self.calls.append(("install_pairwise", mac))
        return True

    def set_data_key(self, key):
        self.calls.append(("set_data_key", len(key)))

    def set_promiscuous(self, enable, flags):
        self.calls.append(("set_promiscuous", enable, flags))

    def eth_tx(self, frame):
        self.calls.append(("eth_tx", frame))


def fake_ldn():
    ldn = types.SimpleNamespace()
    ldn.ACCEPT_ALL = 0
    ldn.PLATFORM_OUNCE = 1

    class KD:
        def __init__(self, secrets_obj):
            pass

        def derive_data_key(self, server_random, passphrase):
            return b"\x00" * 16

    class ParticipantInfo:
        def __init__(self, **kw):
            self.connected = kw.get("connected", False)

    ldn.LdnKeyDerivation = KD
    ldn.ParticipantInfo = ParticipantInfo
    return ldn


def make_backend():
    client = FakeClient()
    secrets_obj = types.SimpleNamespace(lcs_passphrase=b"\x00" * 16)
    backend = Esp32RadioBackend(
        client=client,
        ldn=fake_ldn(),
        channel=1,
        secrets_obj=secrets_obj,
        application_data=b"\x00" * 256,
    )
    return client, backend


def test_gate1_never_installs_pairwise():
    client, backend = make_backend()
    assert not backend.join_enabled
    backend._on_sta_connected(b"\x02\x00\x00\x00\x00\x01\x01")
    assert not any(c[0] == "install_pairwise" for c in client.calls)


def test_gate2_host_never_sends_pairwise_command():
    client, backend = make_backend()
    backend.enable_join()
    assert backend.join_enabled
    assert ("set_data_key", 16) in client.calls
    # promiscuous flags: ToDS0 | ToDS1
    assert ("set_promiscuous", True, 0x01 | 0x04 | 0x02) in client.calls
    backend._on_sta_connected(b"\x02\x00\x00\x00\x00\x01\x01")
    # Firmware installs pairwise on AP_STACONNECTED; host sending
    # CMD 0x07 from the event path self-deadlocked the RX thread
    # for 5 s (2026-12-06 20:27 JST). Host must not send it.
    assert not any(c[0] == "install_pairwise" for c in client.calls)


def test_observation_forbidden_messages():
    host = LdnHost.__new__(LdnHost)
    sent = []

    class Conn:
        def sendall(self, data):
            sent.append(data)

    # JOIN ACK (0x07) and lobby state (0x09) are allowed.
    host._obs_send(Conn(), bytes([0x10, 0x07]) + b"\x00" * 10)
    host._obs_send(Conn(), bytes([0x10, 0x09]) + b"\x00" * 10)
    assert len(sent) == 2
    # Start / phase / assign-sender / assign-sysupdate are refused.
    for msg_id in (0x0A, 0x0C, 0x0E, 0x10):
        try:
            host._obs_send(Conn(), bytes([0x10, msg_id]) + b"\x00" * 10)
        except RuntimeError:
            pass
        else:
            raise AssertionError(f"msg 0x{msg_id:02x} not refused")
    assert len(sent) == 2


def test_stats_gate2_layout():
    # Mirror of firmware CMD_GET_STATS extra layout parsing.
    extra = struct.pack("<IIIIIIII", 100, 8000000, 1, 3, 2, 5, 7, 11)
    adv, heap, running = struct.unpack("<III", extra[:12])
    rx = struct.unpack("<IIIII", extra[12:32])
    assert (adv, heap, running) == (100, 8000000, 1)
    assert rx == (3, 2, 5, 7, 11)



def test_duplicate_sta_connected_suppressed():
    client, backend = make_backend()
    backend.enable_join()
    payload = b"\x02\x00\x00\x00\x00\x01\x01"
    backend._on_sta_connected(payload)
    backend._on_sta_connected(payload)
    installs = [c for c in client.calls if c[0] == "install_pairwise"]
    assert installs == [], installs


def test_event_callback_does_not_block_ack():
    # Regression 2026-12-06 20:27 JST: callbacks ran inline on the
    # RX thread; a callback issuing a blocking command waited for
    # an ACK only the RX thread could read (5 s self-deadlock).
    import queue
    import threading

    from nx2esp.esp32_client import Esp32Client

    client = Esp32Client.__new__(Esp32Client)
    client._callbacks = {}
    client._pending = {}
    client._stop = threading.Event()
    client._rx_thread_id = None
    client._event_queue = queue.Queue()
    client._event_thread = threading.Thread(
        target=client._event_loop, daemon=True
    )
    client._event_thread.start()
    entered = threading.Event()
    release = threading.Event()

    def blocking_cb(payload):
        entered.set()
        release.wait(5)

    client.on(proto.EVT_STA_CONNECTED, blocking_cb)
    client._dispatch(proto.EVT_STA_CONNECTED, 0, b"\x02" + b"\x00" * 6)
    assert entered.wait(2)
    # While the callback is blocked, an ACK must still dispatch.
    ack_event = threading.Event()
    result = []
    client._pending[7] = (ack_event, result)
    ack_payload = bytes([proto.CMD_ETH_TX]) + struct.pack("<i", 0)
    client._dispatch(proto.EVT_ACK, 7, ack_payload)
    assert ack_event.wait(2), "ACK blocked behind event callback"
    release.set()
    client._event_queue.put(None)


if __name__ == "__main__":
    test_gate1_never_installs_pairwise()
    test_gate2_host_never_sends_pairwise_command()
    test_event_callback_does_not_block_ack()
    test_observation_forbidden_messages()
    test_stats_gate2_layout()
    test_duplicate_sta_connected_suppressed()
    print("gate2 ok")
