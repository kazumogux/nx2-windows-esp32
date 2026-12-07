import hashlib
import hmac
import os
import struct
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from nx2esp import delivery_protocol as dp
from nx2esp.cli import main as cli_main, parse_args
from nx2esp.ldn_host import PcServerModules, load_and_validate_catalog

SYSUPDATE_TITLE = 0x0400000000000816
EXFAT_TITLE = 0x040000000000081B
OTHER_TITLE = 0x0400000000000800
VERSION = 0x000B0000


def write_nca(folder: Path, data: bytes, *, meta: bool = False) -> bytes:
    content_id = hashlib.sha256(data).digest()[:16]
    suffix = ".cnmt.nca" if meta else ".nca"
    (folder / (content_id.hex() + suffix)).write_bytes(data)
    return content_id


def content_record(data: bytes, content_id: bytes, content_type: int = 1):
    record = bytearray(0x38)
    record[0:32] = hashlib.sha256(data).digest()
    record[32:48] = content_id
    record[0x30:0x35] = len(data).to_bytes(5, "little")
    record[0x35] = 0
    record[0x36] = content_type
    record[0x37] = 0
    return bytes(record)


def meta_record(title_id: int, version: int = VERSION, meta_type: int = 5):
    record = bytearray(0x10)
    struct.pack_into("<QI", record, 0, title_id, version)
    record[0x0C] = meta_type
    return bytes(record)


def write_meta(folder: Path, *, title_id: int, meta_type: int,
               contents=(), meta_records=(), attributes: int = 0):
    header = bytearray(0x20)
    struct.pack_into("<QI", header, 0, title_id, VERSION)
    header[0x0C] = meta_type
    header[0x0D] = 1
    struct.pack_into("<H", header, 0x0E, 0)  # extended header size
    struct.pack_into("<H", header, 0x10, len(contents))
    struct.pack_into("<H", header, 0x12, len(meta_records))
    header[0x14] = attributes
    cnmt = bytes(header) + b"".join(contents) + b"".join(meta_records)
    meta_data = b"meta-nca:" + title_id.to_bytes(8, "little") + cnmt
    meta_id = write_nca(folder, meta_data, meta=True)
    (folder / (meta_id.hex() + ".cnmt")).write_bytes(cnmt)
    return meta_id, meta_data


def build_firmware_folder(folder: Path):
    exfat_data = b"E" * 1000
    exfat_content_id = write_nca(folder, exfat_data)
    exfat_meta_id, exfat_meta_data = write_meta(
        folder,
        title_id=EXFAT_TITLE,
        meta_type=6,
        contents=[content_record(exfat_data, exfat_content_id)],
    )

    other_data = b"O" * 500
    other_content_id = write_nca(folder, other_data)
    other_meta_id, _ = write_meta(
        folder,
        title_id=OTHER_TITLE,
        meta_type=4,
        contents=[content_record(other_data, other_content_id)],
    )

    sys_meta_id, sys_meta_data = write_meta(
        folder,
        title_id=SYSUPDATE_TITLE,
        meta_type=5,
        attributes=1,
        meta_records=[
            meta_record(EXFAT_TITLE, meta_type=6),
            meta_record(OTHER_TITLE, meta_type=4),
        ],
    )
    return {
        "sys_meta_id": sys_meta_id,
        "sys_meta_data": sys_meta_data,
        "exfat_meta_id": exfat_meta_id,
        "exfat_meta_data": exfat_meta_data,
        "exfat_content_id": exfat_content_id,
        "exfat_data": exfat_data,
        "other_meta_id": other_meta_id,
        "other_content_id": other_content_id,
    }


def test_catalog_full():
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        ids = build_firmware_folder(folder)

        catalog = dp.load_firmware_catalog(folder, verify_sha256=True)
        assert catalog.sysupdate_meta.title_id == SYSUPDATE_TITLE
        assert catalog.sysupdate_meta.version == VERSION
        assert catalog.has_exfat is True
        assert len(catalog.metas_by_key) == 3
        assert len(catalog.files_by_id) == 5
        entry = catalog.files_by_id[ids["exfat_content_id"]]
        assert entry.size == len(ids["exfat_data"])
        assert entry.sha256 == hashlib.sha256(ids["exfat_data"]).digest()
        assert entry.is_meta is False
        assert catalog.files_by_id[ids["sys_meta_id"]].is_meta is True

        unverified = dp.load_firmware_catalog(
            folder, verify_sha256=False)
        assert len(unverified.metas_by_key) == 3
        assert len(unverified.files_by_id) == 5
        placeholder = unverified.files_by_id[ids["exfat_content_id"]]
        assert placeholder.sha256 == ids["exfat_content_id"] + bytes(16)

        modules = PcServerModules(None, builtin_delivery=True)
        validated, summary = load_and_validate_catalog(
            modules, folder)
        assert validated.has_exfat is True
        assert summary["file_count"] == 5
        assert summary["meta_count"] == 3
        assert summary["sysupdate_version"] == VERSION


def test_catalog_rejects_tamper_and_unsupported_names():
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        ids = build_firmware_folder(folder)
        content_path = folder / (ids["exfat_content_id"].hex() + ".nca")
        content_path.write_bytes(b"X" * len(ids["exfat_data"]))
        try:
            dp.load_firmware_catalog(folder, verify_sha256=True)
        except ValueError as exc:
            assert "SHA-256" in str(exc)
        else:
            raise AssertionError("tampered NCA must be rejected")

    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        build_firmware_folder(folder)
        (folder / "SystemUpdate.cnmt").write_bytes(b"not paired by content id")
        try:
            dp.load_firmware_catalog(folder, verify_sha256=True)
        except ValueError as exc:
            assert "legacy PC_SERVER" in str(exc)
        else:
            raise AssertionError("unsupported .cnmt naming must fail clearly")


def test_delivery_info_layout_and_hmac():
    key = bytes(range(32))
    info = dp.build_delivery_info(
        version=VERSION,
        system_update_id=SYSUPDATE_TITLE,
        has_exfat=True,
        hmac_key=key,
        old_system_update_id=dp.RETAIL_OLD_SYSUP_ID,
        variation_id=12,
        firmware_group_id=8,
        platform=1,
    )
    assert len(info) == 256
    assert struct.unpack_from("<I", info, 0x00)[0] == 1
    assert struct.unpack_from("<I", info, 0x04)[0] == 1
    assert info[0x08] == 1
    assert struct.unpack_from("<I", info, 0x0C)[0] == VERSION
    assert struct.unpack_from("<Q", info, 0x10)[0] == 0x0100000000000816
    assert info[0x18] == 12
    assert info[0x19] == 8
    assert info[0x1A] == 1
    assert info[0x1B] == 1
    assert info[0x1C] == 1
    assert struct.unpack_from("<Q", info, 0x20)[0] == SYSUPDATE_TITLE
    expected = hmac.new(key, info[:0xE0], hashlib.sha256).digest()
    assert info[0xE0:] == expected

    no_exfat = dp.build_delivery_info(
        version=VERSION,
        system_update_id=SYSUPDATE_TITLE,
        has_exfat=False,
        hmac_key=key,
        old_system_update_id=dp.RETAIL_OLD_SYSUP_ID,
        variation_id=12,
        firmware_group_id=8,
        platform=1,
    )
    assert no_exfat[0x08] == 0


class FakeConnection:
    def __init__(self, incoming: bytes):
        self.incoming = bytearray(incoming)
        self.sent = bytearray()

    def recv(self, size: int) -> bytes:
        chunk = bytes(self.incoming[:size])
        del self.incoming[:size]
        return chunk

    def sendall(self, data: bytes) -> None:
        self.sent += data


def nim_request(msg_id: int, payload: bytes = b"") -> bytes:
    return struct.pack("<IBBHq", 0x7152444C, msg_id, 0, 0,
                       len(payload)) + payload


def read_reply(data: bytes, offset: int):
    magic, msg_id, _pad, meta_size, data_size = struct.unpack_from(
        "<IBBHq", data, offset)
    assert magic == 0x7352444C
    assert meta_size == 0
    start = offset + 16
    return msg_id, data[start:start + data_size], start + data_size


def test_nim_handler_flow_and_dry_run():
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        ids = build_firmware_folder(folder)
        catalog = dp.load_firmware_catalog(
            folder, verify_sha256=True)

        meta_key = bytearray(16)
        struct.pack_into("<QI", meta_key, 0, SYSUPDATE_TITLE, VERSION)
        meta_key[0x0C] = 5
        meta_key[0x0D] = 1
        content_request = ids["sys_meta_id"] + bytes(8)
        incoming = (
            nim_request(1, bytes(meta_key))
            + nim_request(2, content_request)
            + nim_request(4, struct.pack("<q", 12345))
            + nim_request(0)
        )
        conn = FakeConnection(incoming)
        dp.handle_nim_client(conn, ("169.254.1.2", 1234), catalog)

        offset = 0
        msg_id, info, offset = read_reply(bytes(conn.sent), offset)
        assert msg_id == 1
        assert len(info) == 0x38
        assert info[0:32] == hashlib.sha256(ids["sys_meta_data"]).digest()
        assert info[32:48] == ids["sys_meta_id"]
        assert int.from_bytes(info[0x30:0x35], "little") == len(
            ids["sys_meta_data"])

        msg_id, body, offset = read_reply(bytes(conn.sent), offset)
        assert msg_id == 2
        assert body == ids["sys_meta_data"]

        msg_id, body, offset = read_reply(bytes(conn.sent), offset)
        assert msg_id == 4
        assert body == b""
        assert offset == len(conn.sent)

        dry_conn = FakeConnection(
            nim_request(2, content_request) + nim_request(0))
        dp.handle_nim_client(
            dry_conn, ("169.254.1.2", 1234), catalog, dry_run=True)
        msg_id, body, offset = read_reply(bytes(dry_conn.sent), 0)
        assert msg_id == 2
        assert body == ids["sys_meta_data"]
        assert offset == len(dry_conn.sent)
        assert dry_conn.incoming  # Exit request intentionally unread.


def test_cli_builtin_flags_and_dry_run_without_pc_server():
    legacy = parse_args(["--pc-server-dir", "x", "--port", "COM10"])
    assert legacy.builtin_ldn is False
    assert legacy.builtin_delivery is False
    assert legacy.builtin_protocol is False

    builtin = parse_args([
        "--pc-server-dir", "x", "--port", "COM10", "--builtin-protocol"])
    assert builtin.builtin_ldn is True
    assert builtin.builtin_delivery is True

    try:
        parse_args(["--port", "COM10"])
    except SystemExit:
        pass
    else:
        raise AssertionError("live mode without PC_SERVER must be rejected")

    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        build_firmware_folder(folder)
        rc = cli_main([
            "--delivery-dry-run",
            "--builtin-delivery",
            "--nx2-fw-dir", str(folder),
        ])
        assert rc == 0


def test_pc_server_modules_selective_loading():
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        (folder / "nx1_keys.py").write_text(
            "def extract_all_nx1_secrets(a, b):\n    return object()\n")
        (folder / "lcs_host.py").write_text("VALUE = 1\n")

        modules = PcServerModules(
            folder, builtin_ldn=True, builtin_delivery=True)
        assert modules.ldn.__name__ == "nx2esp.ldn_protocol"
        assert modules.pc_server.__name__ == "nx2esp.delivery_protocol"
        assert modules.lcs_host.VALUE == 1

        try:
            PcServerModules(folder)
        except ValueError as exc:
            assert "ldn_nl80211.py" in str(exc)
            assert "nx2_pc_server.py" in str(exc)
        else:
            raise AssertionError("legacy mode must require all modules")

    dry_modules = PcServerModules(None, builtin_delivery=True)
    try:
        dry_modules.extract_secrets(Path("k"), Path("fw"))
    except RuntimeError:
        pass
    else:
        raise AssertionError("secret extraction needs nx1_keys")


if __name__ == "__main__":
    test_catalog_full()
    test_catalog_rejects_tamper_and_unsupported_names()
    test_delivery_info_layout_and_hmac()
    test_nim_handler_flow_and_dry_run()
    test_cli_builtin_flags_and_dry_run_without_pc_server()
    test_pc_server_modules_selective_loading()
    print("builtin delivery ok")
