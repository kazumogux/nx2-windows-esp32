"""Self-written firmware catalog, delivery_info, and nim delivery.

This module is an opt-in replacement for the corresponding parts of
the user-supplied PC_SERVER ``nx2_pc_server.py``.  It was written
from public format descriptions (Switchbrew CNMT, NIM services
"Contents Delivery", and NS services ``SystemDeliveryInfo`` /
libnx ``NsSystemDeliveryInfo``), the project docs, and the interface
already used by ``ldn_host.py``.  It does not contain PC_SERVER code.

The legacy PC_SERVER path remains the default.  Select this module
with ``--builtin-delivery`` (or ``--builtin-protocol``) for
validation.  In particular, ``--delivery-dry-run --builtin-delivery``
validates a firmware folder without needing a PC_SERVER folder.

Catalog assumption: each plaintext ``.cnmt`` file is named
``<meta-content-id>.cnmt`` so it can be paired with the matching
``<meta-content-id>.cnmt.nca``.  If a folder uses a different naming
scheme, loading fails with a clear error and the legacy path should
be used until the naming is understood.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import struct
import time
from dataclasses import dataclass, field
from pathlib import Path

LOG = logging.getLogger("delivery_protocol")

DELIVERY_PORT_DEFAULT = 55556
RETAIL_OLD_SYSUP_ID = 0x0100000000000816

_SYSTEM_UPDATE_SUFFIX = 0x816
_BOOT_IMAGE_PACKAGE_EXFAT_SUFFIX = 0x81B

_REQUEST_MAGIC = 0x7152444C  # "LDRq"
_REPLY_MAGIC = 0x7352444C    # "LDRs"
_HEADER = struct.Struct("<IBBHq")
_CHUNK_SIZE = 128 * 1024


@dataclass
class ContentRecord:
    hash: bytes
    content_id: bytes
    size: int
    attributes: int
    content_type: int
    id_offset: int


@dataclass
class MetaRecord:
    title_id: int
    version: int
    meta_type: int
    attributes: int


@dataclass
class FileEntry:
    path: Path
    size: int
    sha256: bytes
    content_id: bytes
    content_type: int = 0
    id_offset: int = 0
    attributes: int = 0
    is_meta: bool = False
    title_id: int | None = None


@dataclass
class MetaEntry:
    title_id: int
    version: int
    meta_type: int
    platform: int
    attributes: int
    meta_content_id: bytes
    content_records: list[ContentRecord] = field(default_factory=list)
    meta_records: list[MetaRecord] = field(default_factory=list)

    @property
    def key(self) -> tuple[int, int, int, int]:
        return (self.title_id, self.version, self.meta_type,
                self.attributes)


@dataclass
class FirmwareCatalog:
    files_by_id: dict[bytes, FileEntry]
    metas_by_key: dict[tuple[int, int, int, int], MetaEntry]
    sysupdate_meta: MetaEntry | None
    has_exfat: bool

    def lookup_meta(self, title_id: int, version: int,
                    meta_type: int, attributes: int) -> MetaEntry | None:
        exact = self.metas_by_key.get(
            (title_id, version, meta_type, attributes))
        if exact is not None:
            return exact
        candidates = [
            meta for meta in self.metas_by_key.values()
            if meta.title_id == title_id and meta.version == version
            and meta.meta_type == meta_type
        ]
        if len(candidates) == 1:
            return candidates[0]
        candidates = [
            meta for meta in self.metas_by_key.values()
            if meta.title_id == title_id and meta.version == version
        ]
        return candidates[0] if len(candidates) == 1 else None


def _nca_paths(fw_dir: Path) -> dict[bytes, Path]:
    """Map content ID -> path for hex-named .nca/.cnmt.nca files."""
    paths: dict[bytes, Path] = {}
    for entry in sorted(fw_dir.iterdir()):
        if not entry.is_file() or entry.name.startswith("."):
            continue
        name = entry.name
        if name.endswith(".cnmt.nca"):
            stem = name[:-9]
            is_meta_name = True
        elif name.endswith(".nca"):
            stem = name[:-4]
            is_meta_name = False
        else:
            continue
        if len(stem) != 32:
            continue
        try:
            content_id = bytes.fromhex(stem)
        except ValueError:
            continue
        if content_id not in paths or is_meta_name:
            paths[content_id] = entry
    return paths


def _parse_cnmt(path: Path, meta_content_id: bytes) -> MetaEntry:
    data = path.read_bytes()
    if len(data) < 0x20:
        raise ValueError(f"CNMT file is truncated: {path.name}")
    title_id, version = struct.unpack_from("<QI", data, 0)
    meta_type = data[0x0C]
    platform = data[0x0D]
    extended_header_size = struct.unpack_from("<H", data, 0x0E)[0]
    content_count = struct.unpack_from("<H", data, 0x10)[0]
    meta_count = struct.unpack_from("<H", data, 0x12)[0]
    attributes = data[0x14]

    offset = 0x20 + extended_header_size
    records_end = offset + content_count * 0x38 + meta_count * 0x10
    if records_end > len(data):
        raise ValueError(f"CNMT records exceed file size: {path.name}")

    content_records = []
    for _ in range(content_count):
        record = data[offset:offset + 0x38]
        content_records.append(ContentRecord(
            hash=record[0:32],
            content_id=record[32:48],
            # 40-bit size; the following byte is content attributes
            # on current formats (and the zero high size byte on
            # older ones).
            size=int.from_bytes(record[0x30:0x35], "little"),
            attributes=record[0x35],
            content_type=record[0x36],
            id_offset=record[0x37],
        ))
        offset += 0x38

    meta_records = []
    for _ in range(meta_count):
        record = data[offset:offset + 0x10]
        record_title, record_version = struct.unpack_from(
            "<QI", record, 0)
        meta_records.append(MetaRecord(
            title_id=record_title,
            version=record_version,
            meta_type=record[0x0C],
            attributes=record[0x0D],
        ))
        offset += 0x10

    return MetaEntry(
        title_id=title_id,
        version=version,
        meta_type=meta_type,
        platform=platform,
        attributes=attributes,
        meta_content_id=meta_content_id,
        content_records=content_records,
        meta_records=meta_records,
    )


def _sha256_file(path: Path) -> tuple[bytes, int]:
    digest = hashlib.sha256()
    size = 0
    with open(path, "rb") as handle:
        while True:
            chunk = handle.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
            size += len(chunk)
    return digest.digest(), size


def _find_meta(metas: list[MetaEntry], suffix: int) -> MetaEntry | None:
    candidates = [
        meta for meta in metas
        if (meta.title_id & 0xFFFFFFFF) == suffix
    ]
    if not candidates:
        return None
    # Prefer the highest version if a folder somehow contains more
    # than one generation of the same system title.
    return max(candidates, key=lambda meta: meta.version)


def load_firmware_catalog(fw_dir, verify_sha256: bool = True) -> FirmwareCatalog:
    """Build a catalog from a flat user-supplied firmware folder."""
    fw_dir = Path(fw_dir)
    if not fw_dir.is_dir():
        raise ValueError(f"firmware directory not found: {fw_dir}")

    nca_paths = _nca_paths(fw_dir)
    metas: list[MetaEntry] = []
    unsupported_names = []
    for entry in sorted(fw_dir.iterdir()):
        if not entry.is_file() or not entry.name.endswith(".cnmt"):
            continue
        stem = entry.name[:-5]
        try:
            meta_content_id = bytes.fromhex(stem)
            if len(meta_content_id) != 16:
                raise ValueError
        except ValueError:
            unsupported_names.append(entry.name)
            continue
        metas.append(_parse_cnmt(entry, meta_content_id))

    if unsupported_names:
        raise ValueError(
            "built-in catalog cannot pair these .cnmt files with "
            "their .cnmt.nca (expected <content-id>.cnmt names): "
            + ", ".join(unsupported_names[:5])
            + (" ..." if len(unsupported_names) > 5 else "")
            + "; use the legacy PC_SERVER path for this folder")
    if not metas:
        raise ValueError(f"no .cnmt files found in {fw_dir}")

    sysupdate_meta = _find_meta(metas, _SYSTEM_UPDATE_SUFFIX)
    exfat_meta = _find_meta(metas, _BOOT_IMAGE_PACKAGE_EXFAT_SUFFIX)
    has_exfat = exfat_meta is not None

    selected_metas = metas
    content_metas = metas

    files_by_id: dict[bytes, FileEntry] = {}

    def add_file(content_id: bytes, *, content_type: int = 0,
                 id_offset: int = 0, attributes: int = 0,
                 is_meta: bool = False,
                 title_id: int | None = None,
                 expected_size: int | None = None) -> None:
        path = nca_paths.get(content_id)
        if path is None:
            raise ValueError(
                "catalog NCA missing from firmware folder: "
                + content_id.hex())
        size = path.stat().st_size
        if expected_size is not None and size != expected_size:
            raise ValueError(
                f"NCA size mismatch for {path.name}: "
                f"record says {expected_size}, file is {size}")
        existing = files_by_id.get(content_id)
        if existing is not None:
            if is_meta:
                existing.is_meta = True
                existing.title_id = title_id
            return
        files_by_id[content_id] = FileEntry(
            path=path,
            size=size,
            # With verify_sha256=False the host layer hashes the
            # served subset itself (with progress) and fills the
            # real digest in; keep the same placeholder convention.
            sha256=content_id + bytes(16),
            content_id=content_id,
            content_type=content_type,
            id_offset=id_offset,
            attributes=attributes,
            is_meta=is_meta,
            title_id=title_id,
        )

    for meta in selected_metas:
        add_file(meta.meta_content_id, content_type=0, is_meta=True,
                 title_id=meta.title_id)
    for meta in content_metas:
        for record in meta.content_records:
            add_file(
                record.content_id,
                content_type=record.content_type,
                id_offset=record.id_offset,
                attributes=record.attributes,
                title_id=meta.title_id,
                expected_size=record.size,
            )

    if verify_sha256:
        for content_id, entry in files_by_id.items():
            digest, size = _sha256_file(entry.path)
            if digest[:16] != content_id:
                raise ValueError(
                    f"SHA-256 prefix mismatch for {entry.path.name}: "
                    f"expected {content_id.hex()}, "
                    f"got {digest[:16].hex()}")
            entry.sha256 = digest
            entry.size = size

    metas_by_key = {meta.key: meta for meta in selected_metas}
    catalog = FirmwareCatalog(
        files_by_id=files_by_id,
        metas_by_key=metas_by_key,
        sysupdate_meta=sysupdate_meta,
        has_exfat=has_exfat,
    )
    LOG.info(
        "builtin catalog indexed: files=%d metas=%d "
        "sysupdate_ver=%s has_exfat=%s",
        len(files_by_id), len(metas_by_key),
        ("0x%08x" % sysupdate_meta.version)
        if sysupdate_meta is not None else None,
        has_exfat)
    return catalog


def build_delivery_info(*, version: int, system_update_id: int,
                        has_exfat: bool, hmac_key: bytes,
                        old_system_update_id: int,
                        variation_id: int, firmware_group_id: int,
                        platform: int = 1) -> bytes:
    """Build the 256-byte SystemDeliveryInfo exchanged via LCS."""
    if len(hmac_key) != 32:
        raise ValueError("delivery_info HMAC key must be 32 bytes")
    data = bytearray(0xE0)
    struct.pack_into("<I", data, 0x00, 1)  # system delivery protocol
    struct.pack_into("<I", data, 0x04, 1)  # application delivery protocol
    data[0x08] = 1 if has_exfat else 0
    struct.pack_into("<I", data, 0x0C, version & 0xFFFFFFFF)
    struct.pack_into("<Q", data, 0x10, old_system_update_id)
    data[0x18] = variation_id & 0xFF
    data[0x19] = firmware_group_id & 0xFF
    data[0x1A] = 1  # platform region: global
    data[0x1B] = platform & 0xFF
    data[0x1C] = 1  # system_update_id is valid (20.0.0+ field)
    struct.pack_into("<Q", data, 0x20, system_update_id)
    digest = hmac.new(hmac_key, bytes(data), hashlib.sha256).digest()
    return bytes(data) + digest


def _packaged_content_info(entry: FileEntry) -> bytes:
    if len(entry.sha256) != 32:
        raise ValueError("file entry has no SHA-256 digest")
    return (
        entry.sha256
        + entry.content_id
        + entry.size.to_bytes(5, "little")
        + bytes((entry.attributes & 0xFF,
                 entry.content_type & 0xFF,
                 entry.id_offset & 0xFF))
    )


def _recv_exact(conn, size: int) -> bytes:
    chunks = []
    remaining = size
    while remaining:
        chunk = conn.recv(remaining)
        if not chunk:
            raise ConnectionError("nim client closed the connection")
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def _send_reply(conn, msg_id: int, data: bytes) -> None:
    conn.sendall(_HEADER.pack(_REPLY_MAGIC, msg_id, 0, 0, len(data)))
    if data:
        conn.sendall(data)


def handle_nim_client(conn, addr, catalog: FirmwareCatalog,
                      dry_run: bool = False) -> None:
    """Serve one nim Contents Delivery session.

    Message IDs (public NIM specification): 0=Exit,
    1=GetMetaPackagedContentInfo, 2=GetContent,
    3=GetCommonTicketAndCertificate, 4=UpdateProgress.
    """
    meta_requests = 0
    content_requests = 0
    bytes_sent = 0
    started = time.monotonic()

    while True:
        header = _recv_exact(conn, _HEADER.size)
        magic, msg_id, _pad, meta_size, data_size = _HEADER.unpack(header)
        if magic != _REQUEST_MAGIC:
            raise ValueError(f"bad nim request magic 0x{magic:08x}")
        if meta_size > 0x1000 or data_size < 0 or data_size > 0x100000:
            raise ValueError(
                f"bad nim request sizes meta={meta_size} data={data_size}")
        if meta_size:
            _recv_exact(conn, meta_size)  # received meta is unused
        request = _recv_exact(conn, data_size) if data_size else b""

        if msg_id == 0:  # Exit: no reply.
            LOG.info(
                "Client requested Exit (meta=%d, content=%d, "
                "bytes=%d)", meta_requests, content_requests, bytes_sent)
            return

        if msg_id == 1:  # GetMetaPackagedContentInfo
            if len(request) != 16:
                raise ValueError(
                    f"ContentMetaKey must be 16 bytes, got {len(request)}")
            title_id, version = struct.unpack_from("<QI", request, 0)
            meta_type, attributes = request[0x0C], request[0x0D]
            meta = catalog.lookup_meta(
                title_id, version, meta_type, attributes)
            if meta is None:
                raise ValueError(
                    "nim meta missing: title=0x%016x version=0x%08x "
                    "type=%d attributes=%d"
                    % (title_id, version, meta_type, attributes))
            entry = catalog.files_by_id.get(meta.meta_content_id)
            if entry is None:
                raise ValueError(
                    "nim meta missing: meta NCA not in catalog for "
                    "title=0x%016x" % title_id)
            _send_reply(conn, msg_id, _packaged_content_info(entry))
            meta_requests += 1
            continue

        if msg_id == 2:  # GetContent
            if len(request) != 0x18:
                raise ValueError(
                    f"GetContent request must be 24 bytes, "
                    f"got {len(request)}")
            content_id = request[:16]
            entry = catalog.files_by_id.get(content_id)
            if entry is None:
                raise ValueError(
                    "nim content missing: " + content_id.hex())
            conn.sendall(_HEADER.pack(
                _REPLY_MAGIC, msg_id, 0, 0, entry.size))
            sent_for_file = 0
            with open(entry.path, "rb") as handle:
                while True:
                    chunk = handle.read(_CHUNK_SIZE)
                    if not chunk:
                        break
                    conn.sendall(chunk)
                    sent_for_file += len(chunk)
            if sent_for_file != entry.size:
                raise ValueError(
                    f"short read serving {entry.path.name}: "
                    f"{sent_for_file}/{entry.size}")
            content_requests += 1
            bytes_sent += sent_for_file
            elapsed = max(time.monotonic() - started, 1e-6)
            LOG.info(
                "Sent[%d] %s (%d bytes, %.2f MB/s)",
                content_requests, entry.path.name, sent_for_file,
                bytes_sent / elapsed / (1024 * 1024))
            if dry_run and entry.is_meta:
                LOG.info(
                    "nim dry-run: stopping after first meta NCA "
                    "(nothing is installed)")
                return
            continue

        if msg_id == 3:  # Common ticket/certificate (application only)
            raise ValueError(
                "nim ticket request is not supported for "
                "SystemUpdate delivery")

        if msg_id == 4:  # UpdateProgress
            if len(request) != 8:
                raise ValueError(
                    f"UpdateProgress must be 8 bytes, got {len(request)}")
            (total_size,) = struct.unpack("<q", request)
            LOG.info("Client UpdateProgress total_size = %d", total_size)
            _send_reply(conn, msg_id, b"")
            continue

        raise ValueError(f"unknown nim message id {msg_id}")
