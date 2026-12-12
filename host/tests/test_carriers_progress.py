"""Carrier presets/CLI + catalog verify-progress callback tests.

Run: python host/tests/test_carriers_progress.py
"""

import hashlib
import os
import sys
import tempfile
import types
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from nx2esp.carriers import CARRIERS  # noqa: E402
from nx2esp.cli import parse_args  # noqa: E402
from nx2esp.ldn_host import load_and_validate_catalog  # noqa: E402

BASE = ["--pc-server-dir", "x", "--port", "COM10"]


def test_cli_carrier_default_is_mk8d_proven():
    args = parse_args(BASE)
    assert args.carrier == "mk8d"
    assert args.carrier_tid == 0x0100152000022000
    assert args.carrier_app_version == 0
    assert args.carrier_ver == "3.0.4"


def test_cli_carrier_preset_and_override():
    args = parse_args(BASE + ["--carrier", "minecraft"])
    assert args.carrier_tid == 0x0100D71004694000
    assert args.carrier_ver == "1.2.12.0"
    args = parse_args(BASE + ["--carrier", "odyssey",
                              "--carrier-ver", "9.9.9"])
    assert args.carrier_tid == CARRIERS["odyssey"]["title_id"]
    assert args.carrier_app_version == 0x40000
    assert args.carrier_ver == "9.9.9"  # explicit override wins


def _fake_modules(calls):
    def load(fw_dir, verify_sha256=True):
        calls.append(verify_sha256)
        files = {}
        for entry in sorted(Path(fw_dir).iterdir()):
            if entry.name.endswith((".nca", ".cnmt.nca")):
                stem = entry.name.split(".")[0]
                cid = bytes.fromhex(stem)
                files[cid] = types.SimpleNamespace(
                    size=entry.stat().st_size,
                    sha256=cid + bytes(16))
        meta = types.SimpleNamespace(
            version=0x5C01753C, title_id=0x0100000000000816) \
            if files else None
        return types.SimpleNamespace(
            files_by_id=files, metas_by_key={(1, 2, 3): meta},
            sysupdate_meta=meta, has_exfat=True)
    return types.SimpleNamespace(
        pc_server=types.SimpleNamespace(load_firmware_catalog=load))


def _write_nca(folder, data):
    cid = hashlib.sha256(data).digest()[:16]
    path = Path(folder) / (cid.hex() + ".nca")
    path.write_bytes(data)
    return cid, path


def test_verify_progress_callback():
    with tempfile.TemporaryDirectory() as td:
        cid1, _ = _write_nca(td, b"A" * 3000)
        cid2, _ = _write_nca(td, b"B" * 1000)
        calls, seen = [], []
        catalog, summary = load_and_validate_catalog(
            _fake_modules(calls), Path(td),
            progress=lambda *a: seen.append(a))
        assert calls == [False]  # hashed here, no double hash
        assert seen[0] == (0, 4000, 0, 2)
        assert seen[-1] == (4000, 4000, 2, 2)
        pcts = [round(d * 100 / t) for d, t, _f, _tf in seen]
        assert pcts == sorted(pcts) and pcts[-1] == 100
        # Real digests filled in (meta serialization needs them).
        assert catalog.files_by_id[cid1].sha256 == \
            hashlib.sha256(b"A" * 3000).digest()
        assert summary["file_count"] == 2


def test_verify_progress_rejects_bad_hash():
    with tempfile.TemporaryDirectory() as td:
        Path(td, "00" * 16 + ".nca").write_bytes(b"nope")
        try:
            load_and_validate_catalog(
                _fake_modules([]), Path(td),
                progress=lambda *a: None)
        except ValueError as e:
            assert "SHA-256 prefix mismatch" in str(e)
        else:
            raise AssertionError("bad hash accepted")


def test_no_progress_keeps_verified_load():
    with tempfile.TemporaryDirectory() as td:
        _write_nca(td, b"C" * 10)
        calls = []
        load_and_validate_catalog(_fake_modules(calls), Path(td))
        assert calls == [True]  # CLI default unchanged


def test_parent_folder_resolves_to_subfolder():
    # Vegeto/Narciso pattern: selected folder wraps the real one.
    with tempfile.TemporaryDirectory() as td:
        inner = Path(td) / "Firmware.23.0.1" / "23.0.1"
        inner.mkdir(parents=True)
        _write_nca(inner, b"D" * 2000)
        for progress in (None, lambda *a: None):
            catalog, summary = load_and_validate_catalog(
                _fake_modules([]), Path(td) / "Firmware.23.0.1",
                progress=progress)
            assert summary["fw_dir"] == str(inner)
            assert summary["file_count"] == 1


def test_empty_folder_still_rejected_with_hint():
    with tempfile.TemporaryDirectory() as td:
        try:
            load_and_validate_catalog(_fake_modules([]), Path(td))
        except ValueError as e:
            assert "no SystemUpdate meta" in str(e)
            assert ".nca" in str(e)
        else:
            raise AssertionError("empty folder accepted")


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print(name, "ok")
    print("all carrier/progress tests passed")
