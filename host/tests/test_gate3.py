import os
import sys
import types

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from nx2esp.cli import parse_args
from nx2esp.ldn_host import (ProgressSocket, load_and_validate_catalog,
                             summarize_catalog)
from nx2esp.virtual_socket import VirtualSocket


def fake_catalog():
    fe = lambda size: types.SimpleNamespace(size=size)
    meta = types.SimpleNamespace(version=0x5C0077F8, title_id=0x0100000000000816)
    return types.SimpleNamespace(
        files_by_id={b"\x01" * 16: fe(1000), b"\x02" * 16: fe(2000)},
        metas_by_key={(1, 2, 3): meta},
        sysupdate_meta=meta,
        has_exfat=True,
    )


def test_summarize_catalog():
    s = summarize_catalog(fake_catalog())
    assert s["file_count"] == 2 and s["total_bytes"] == 3000
    assert s["has_exfat"] is True


def test_validate_rejects_missing_dir(tmp_path=None):
    import tempfile
    from pathlib import Path
    modules = types.SimpleNamespace(pc_server=types.SimpleNamespace(
        load_firmware_catalog=lambda *a, **k: fake_catalog()))
    try:
        load_and_validate_catalog(modules, Path(tempfile.mkdtemp()) / "nope")
    except ValueError:
        pass
    else:
        raise AssertionError("missing dir not rejected")


def test_cli_delivery_requires_fw_dir():
    try:
        parse_args(["--enable-delivery", "--port", "COM10",
                    "--pc-server-dir", "x", "--prod-keys", "k",
                    "--nx1-fw", "f"])
    except SystemExit:
        pass
    else:
        raise AssertionError("delivery without fw dir accepted")
    args = parse_args(["--enable-delivery", "--nx2-fw-dir", "fw",
                       "--port", "COM10", "--pc-server-dir", "x",
                       "--prod-keys", "k", "--nx1-fw", "f"])
    assert args.enable_delivery and args.fw_dir == "fw"
    assert args.manual is True  # operator Enter by default


def test_cli_dry_run_needs_no_port():
    args = parse_args(["--delivery-dry-run", "--nx2-fw-dir", "fw",
                       "--pc-server-dir", "x"])
    assert args.delivery_dry_run


def test_progress_socket_counts():
    sent = []

    class Conn:
        def sendall(self, data):
            sent.append(data)

        def recv(self, n):
            return b""

    ps = ProgressSocket(Conn(), total_bytes=1000)
    ps.sendall(b"x" * 600)
    ps.sendall(b"y" * 400)
    assert ps.sent == 1000 and len(sent) == 2
    assert ps.recv(1) == b""  # __getattr__ delegation


def test_virtual_socket_credit_stall_aborts():
    hub = types.SimpleNamespace(client=types.SimpleNamespace(
        send_noack=lambda *a: None))
    vs = VirtualSocket(hub, conn_id=0)
    try:
        vs._wait_credit(10, stall_timeout=0.2)
    except TimeoutError:
        pass
    else:
        raise AssertionError("credit stall not aborted")


def test_virtual_socket_close_aborts_wait():
    hub = types.SimpleNamespace(client=types.SimpleNamespace(
        send_noack=lambda *a: None))
    vs = VirtualSocket(hub, conn_id=0)
    vs._rx_close()
    try:
        vs._wait_credit(10, stall_timeout=5)
    except ConnectionResetError:
        pass
    else:
        raise AssertionError("closed conn not aborted")


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print(name, "ok")
