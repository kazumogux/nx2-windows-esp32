"""Delivery completion: client total_size denominator + Exit.

Regression for 2026-12-07 success: catalog 808,927,232 B vs
client UpdateProgress total_size 725,916,672 B -> bar stopped at
89% while the Switch showed 100% and rebooted to 23.0.1.
Run: python host/tests/test_completion.py
"""
import os
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from nx2esp.ldn_host import ProgressSocket  # noqa: E402

HDR = struct.Struct("<IBBHq")
MAGIC = 0x7152444C


def req(msg_id, payload=b"", meta=b""):
    return HDR.pack(MAGIC, msg_id, 0, len(meta),
                    len(payload)) + meta + payload


class Conn:
    def __init__(self, chunks):
        self.chunks = list(chunks)
        self.sent = []

    def sendall(self, data):
        self.sent.append(data)

    def recv(self, n):
        return self.chunks.pop(0) if self.chunks else b""

    def close(self):
        pass


def test_client_total_replaces_catalog_denominator():
    # UpdateProgress split across recv calls, after a meta req.
    stream = (req(1, b"k" * 16)
              + req(4, struct.pack("<q", 725_916_672))
              + req(2, b"c" * 24))
    conn = Conn([stream[:20], stream[20:45], stream[45:]])
    ps = ProgressSocket(conn, total_bytes=808_927_232)
    while conn.chunks:
        ps.recv(4096)
    assert ps.client_total == 725_916_672
    assert ps.total == 725_916_672
    ps.sent = 725_916_672
    assert ps.pct() == 100
    ps.sent = 800_000_000  # overhead: capped, never >100
    assert ps.pct() == 100
    ps.close()


def test_exit_at_99pct_is_complete_early_exit_is_not():
    conn = Conn([req(4, struct.pack("<q", 1000)), req(0)])
    ps = ProgressSocket(conn, total_bytes=2000)
    ps.recv(4096)
    ps.sent = 995
    # >=99% of known client total: complete once the session
    # ends (Exit/disconnect/LCS leave), checked by _nim_loop.
    assert ps.is_complete
    ps.recv(4096)
    assert ps.exit_seen and ps.is_complete
    ps.close()

    conn = Conn([req(0)])
    ps = ProgressSocket(conn, total_bytes=2000)
    ps.recv(4096)
    ps.sent = 500  # cancelled early: not complete
    assert ps.exit_seen and not ps.is_complete
    ps.close()


def test_bad_magic_disables_parsing_not_delivery():
    conn = Conn([b"XXXX" + b"\x00" * 40])
    ps = ProgressSocket(conn, total_bytes=1000)
    assert ps.recv(4096)  # data still returned untouched
    assert ps.client_total is None and ps.total == 1000
    ps.sendall(b"x" * 10)
    assert ps.sent == 10
    ps.close()


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print(name, "ok")
    print("all completion tests passed")
