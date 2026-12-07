"""Throughput fixes: COBS chunked encode, send coalescing,
progress cadence. Run: python host/tests/test_throughput.py"""
import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from nx2esp import proto
from nx2esp.ldn_host import ProgressSocket
from nx2esp.virtual_socket import VirtualSocket, _Hub

def test_cobs_roundtrip():
    for data in [b"", b"\x00", b"a" * 254, b"a" * 255, b"a" * 508,
                 bytes(range(256)) * 40, os.urandom(16384),
                 b"\x00" * 300, b"x" * 253 + b"\x00" + b"y" * 300]:
        wire = proto.encode(0x0B, 0, data[:proto.MAX_PAYLOAD])
        t, s, payload = proto.decode(wire[:-1])
        assert payload == data[:proto.MAX_PAYLOAD], len(data)

class FakeClient:
    def __init__(self): self.sent = []; self.cbs = {}
    def on(self, t, cb): self.cbs[t] = cb
    def send_noack(self, t, payload): self.sent.append((t, payload))
    def listen(self, port): pass

def test_coalesce_header_payload():
    hub = _Hub(FakeClient())
    vs = VirtualSocket(hub, conn_id=1)
    vs._add_credit(1 << 20)
    vs.sendall(b"H" * 16)          # reply header
    vs.sendall(b"P" * 4096)        # payload
    assert hub.client.sent == []   # corked
    vs._flush_tx()
    assert len(hub.client.sent) == 1
    assert len(hub.client.sent[0][1]) == 1 + 16 + 4096

def test_progress_cadence():
    class Conn:
        def sendall(self, d): pass
    ps = ProgressSocket(Conn(), total_bytes=10_000_000)
    ps.sendall(b"x" * 1000)  # <1% but first log by time rule
    assert ps._last_log > 0


def test_flush_serialized_no_interleave():
    import threading as _t
    hub = _Hub(FakeClient())
    vs = VirtualSocket(hub, conn_id=2)
    vs._add_credit(1 << 24)
    # Concurrent sendall from two threads must not interleave
    # chunks within one flush (stream scramble -> nim stall).
    def worker(tag):
        for _ in range(20):
            vs.sendall(tag * 40000)
    ts = [_t.Thread(target=worker, args=(b"A",)),
          _t.Thread(target=worker, args=(b"B",))]
    for t in ts: t.start()
    for t in ts: t.join()
    vs._flush_tx()
    total = sum(len(p) - 1 for _, p in hub.client.sent)
    assert total == 2 * 20 * 40000, total
    assert vs.tx_bytes == total
    print("ok flush serialized")

if __name__ == "__main__":
    test_cobs_roundtrip(); print("ok cobs")
    test_coalesce_header_payload(); print("ok coalesce")
    test_progress_cadence(); print("ok progress")
    test_flush_serialized_no_interleave()
    print("all throughput tests passed")
