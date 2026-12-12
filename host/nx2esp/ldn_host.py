"""Orchestration: wires ESP32 radio backend + lcs + nim together.

The flow follows the observed local-version-matching sequence, with
the Linux radio replaced by Esp32RadioBackend and TCP sockets
replaced by the virtual socket shim.

Implementation selection (see docs/license-inventory.md): the
legacy user-supplied PC_SERVER modules are the default and are never
bundled.  ``--builtin-ldn`` / ``--builtin-delivery`` /
``--builtin-lcs`` opt in to the self-written ``ldn_protocol`` /
``delivery_protocol`` / ``lcs_protocol`` modules for validation.
Secret extraction (``nx1_keys``) has no built-in replacement (no
public spec covers it), so live operation still needs the user's
PC_SERVER folder; only a built-in delivery dry-run works without it.

Safety: the default mode is advertise-only (gate 1, display check).
Join handling and firmware delivery require explicit opt-in flags
in the CLI layer.
"""

from __future__ import annotations

import hashlib
import importlib
import logging
import random
import struct
import sys
import threading
import time
from pathlib import Path
from types import ModuleType

from . import delivery_protocol, lcs_protocol, ldn_protocol
from .esp32_client import Esp32Client
from .radio_backend import Esp32RadioBackend
from .virtual_socket import SocketShim

LOG = logging.getLogger("ldn_host")

# After nim reports 100% (Exit/disconnect) the console still has
# to finalize the update inside the LDN group: in the confirmed
# success run it then sent LCS 0x1a (transfer done) and rebooted.
# Tearing the group down at nim Exit instead gave 2211-0517
# ("group was deleted") + freeze + rollback in an external run
# whose transfer itself was byte-complete. So keep AP/LCS alive
# after nim completion until LCS 0x1a/leave/disconnect, or this
# generous timeout if the console never signals (e.g. it rebooted
# without the relay noticing). 180 s is far longer than the
# finalize signalling observed, and only delays auto-stop.
FINALIZE_TIMEOUT_S = 180.0


def summarize_catalog(catalog) -> dict:
    """Counts/sizes only; no firmware content is read or logged."""
    files = list(catalog.files_by_id.values())
    meta = catalog.sysupdate_meta
    return {
        "file_count": len(files),
        "total_bytes": sum(f.size for f in files),
        "meta_count": len(catalog.metas_by_key),
        "sysupdate_version": meta.version if meta else None,
        "sysupdate_title_id": meta.title_id if meta else None,
        "has_exfat": bool(catalog.has_exfat),
        "mode": "firmware",
    }


def _firmware_nca_paths(fw_dir: Path) -> dict:
    """cid -> path for hex32 .nca/.cnmt.nca files.

    .cnmt.nca wins over a duplicate .nca for the same content id.
    """
    paths = {}
    for entry in sorted(fw_dir.iterdir()):
        if not entry.is_file() or entry.name.startswith("."):
            continue
        name = entry.name
        if name.endswith(".cnmt.nca"):
            stem = name[:-9]
        elif name.endswith(".nca"):
            stem = name[:-4]
        else:
            continue
        if len(stem) != 32:
            continue
        try:
            cid = bytes.fromhex(stem)
        except ValueError:
            continue
        if cid not in paths or name.endswith(".cnmt.nca"):
            paths[cid] = entry
    return paths


def _hash_firmware_files(fw_dir: Path, progress,
                         only_cids=None) -> dict:
    """SHA-256 NCAs, verifying the content-id prefix.

    The content ID is the first half of the SHA-256 digest.
    progress is
    called as progress(done_bytes, total_bytes, done_files,
    total_files) after each chunk.  Returns cid -> (digest, size).
    only_cids restricts hashing to the catalog subset actually
    served.
    """
    paths = _firmware_nca_paths(fw_dir)
    if only_cids is not None:
        missing = [cid for cid in only_cids if cid not in paths]
        if missing:
            raise ValueError(
                "catalog NCA missing from firmware folder: "
                + ", ".join(cid.hex() for cid in missing))
        paths = {cid: paths[cid] for cid in only_cids}
    sizes = {cid: p.stat().st_size for cid, p in paths.items()}
    total_bytes = sum(sizes.values())
    total_files = len(paths)
    digests = {}
    done_bytes = 0
    progress(0, total_bytes, 0, total_files)
    for done_files, (cid, path) in enumerate(sorted(paths.items()), 1):
        h = hashlib.sha256()
        size = 0
        with open(path, "rb") as f:
            while True:
                chunk = f.read(1024 * 1024)
                if not chunk:
                    break
                h.update(chunk)
                size += len(chunk)
                done_bytes += len(chunk)
                progress(done_bytes, total_bytes,
                         done_files - 1, total_files)
        digest = h.digest()
        if digest[:16] != cid:
            raise ValueError(
                f"SHA-256 prefix mismatch for {path.name}: "
                f"expected {cid.hex()}, got {digest[:16].hex()}")
        digests[cid] = (digest, size)
        progress(done_bytes, total_bytes, done_files, total_files)
    return digests


def _apply_digests(catalog, digests: dict) -> bool:
    """Fill real SHA-256/size into catalog entries hashed above.

    load_firmware_catalog(verify_sha256=False) leaves sha256 as
    cid+zeroes, but MetaEntry serialization needs the real digest.
    Returns False if the catalog shape is unexpected, so the caller
    can fall back to a fully verified reload.
    """
    try:
        for cid, fe in catalog.files_by_id.items():
            digest, size = digests[cid]
            if fe.size != size:
                return False
            try:
                object.__setattr__(fe, "sha256", digest)
            except Exception:
                fe.sha256 = digest
            if fe.sha256 != digest:
                return False
    except Exception:
        return False
    return True


def _has_nca_files(folder: Path) -> bool:
    try:
        return any(p.is_file() and p.name.lower().endswith(".nca")
                   for p in folder.iterdir())
    except OSError:
        return False


def resolve_fw_dir(modules, fw_dir: Path) -> Path:
    """Accept a parent folder wrapping the real firmware folder.

    Users repeatedly selected one level too high (e.g. an extracted
    ``Firmware.23.0.1`` folder whose .nca files sit in a subfolder)
    and hit "no SystemUpdate meta found". If the selected folder
    has no .nca files directly, probe subfolders up to 3 levels
    deep (unverified load, meta check only) and use the first one
    that actually contains a SystemUpdate meta.
    """
    if _has_nca_files(fw_dir):
        return fw_dir
    candidates = []
    frontier = [fw_dir]
    for _depth in range(3):
        nxt = []
        for folder in frontier:
            try:
                subdirs = sorted(p for p in folder.iterdir()
                                 if p.is_dir())
            except OSError:
                continue
            nxt.extend(subdirs)
            candidates.extend(p for p in subdirs
                              if _has_nca_files(p))
        frontier = nxt
        if len(candidates) >= 50:
            break
    for cand in candidates[:50]:
        try:
            probe = modules.pc_server.load_firmware_catalog(
                cand, verify_sha256=False)
        except Exception:
            continue
        if probe.sysupdate_meta is not None and probe.files_by_id:
            LOG.info("firmware folder resolved to subfolder: %s "
                     "(selected: %s)", cand, fw_dir)
            return cand
    return fw_dir


def load_and_validate_catalog(modules, fw_dir: Path, progress=None):
    """Load + SHA-256-verify the user-supplied firmware folder.

    progress=None (CLI default): single verified load.
    With a progress callback, the catalog is first loaded without
    hashing to learn which NCAs are actually served, only those
    are hashed here (with byte/file progress), and the real
    digests are filled in; if that cannot be done safely, fall
    back to the verified load.

    A parent folder wrapping the real firmware folder is resolved
    to the subfolder containing the .nca files (resolve_fw_dir);
    the resolved path is reported as summary["fw_dir"].
    """
    if not fw_dir.is_dir():
        raise ValueError(f"Switch 2 firmware directory not found: {fw_dir}")
    fw_dir = resolve_fw_dir(modules, fw_dir)
    if progress is None:
        catalog = modules.pc_server.load_firmware_catalog(
            fw_dir, verify_sha256=True)
    else:
        catalog = modules.pc_server.load_firmware_catalog(
            fw_dir, verify_sha256=False)
        if catalog.sysupdate_meta is not None and catalog.files_by_id:
            digests = _hash_firmware_files(
                fw_dir, progress,
                only_cids=set(catalog.files_by_id))
            if not _apply_digests(catalog, digests):
                LOG.warning("could not apply pre-hashed digests; "
                            "reloading with SHA-256 verification")
                catalog = modules.pc_server.load_firmware_catalog(
                    fw_dir, verify_sha256=True)
    if catalog.sysupdate_meta is None:
        raise ValueError(
            f"no SystemUpdate meta found in {fw_dir} "
            "(select the folder that directly contains the .nca "
            "files of the complete firmware, about 299 files / "
            "~770 MB for 23.0.1)")
    if not catalog.files_by_id:
        raise ValueError(f"no firmware NCAs found in {fw_dir}")
    summary = summarize_catalog(catalog)
    summary["fw_dir"] = str(fw_dir)
    return catalog, summary


def log_catalog_plan(summary: dict, fw_dir: Path) -> None:
    total = summary["total_bytes"]
    # USB Full Speed bulk estimate from gate-1 feasibility work:
    # ~0.5-0.85 MB/s end to end -> roughly 15-25 min for ~771 MB
    # (observed 2026-12-07: ~0.37 MiB/s, 31.5 min).
    lo = total / (0.85 * 1024 * 1024) / 60
    hi = total / (0.37 * 1024 * 1024) / 60
    LOG.info(
        "firmware folder OK: mode=%s %s files=%d metas=%d "
        "total=%.1f MiB sysupdate_ver=0x%08x has_exfat=%s",
        "firmware",
        fw_dir, summary["file_count"], summary["meta_count"],
        total / (1024 * 1024), summary["sysupdate_version"] or 0,
        summary["has_exfat"],
    )
    if hi < 1:
        LOG.info("estimated transfer time: <1 min "
                 "(nim may request a subset)")
    else:
        LOG.info("estimated transfer time: %.0f-%.0f min "
                 "(USB Full Speed bottleneck; nim may request "
                 "a subset)", lo, hi)


class ProgressSocket:
    """Counting wrapper: logs nim delivery progress %/bytes/ETA.

    The catalog total is only an upper bound: nim requests a subset
    (2026-12-07 success: catalog 808,927,232 B, client
    UpdateProgress total_size 725,916,672 B, so the bar stopped at
    89% while the Switch showed 100%).  Requests are therefore
    parsed on the recv path (16 B LDRq header <IBBHq, then
    meta_size + data_size payload): MSG_UPDATE_PROGRESS (4) carries
    the client total_size as <q and becomes the denominator once
    known; MSG_EXIT (0) at >=99% marks completion.  Parsing is
    best-effort -- any mismatch disables it, never the delivery.
    """

    _HDR = struct.Struct("<IBBHq")
    _MAGIC_REQUEST = 0x7152444C  # "LDRq"
    _MSG_EXIT = 0
    _MSG_UPDATE_PROGRESS = 4

    def __init__(self, conn, total_bytes: int, on_progress=None):
        self._conn = conn
        self._catalog_total = max(total_bytes, 1)
        self._total = self._catalog_total
        self.client_total = None
        self.exit_seen = False
        self.sent = 0
        self._on_progress = on_progress
        self._rx_buf = bytearray()
        self._rx_skip = 0          # payload bytes left to skip
        self._rx_capture = None    # bytearray for UpdateProgress
        self._rx_parse_ok = True
        self._next_pct = 1
        self._t0 = time.monotonic()
        self._last_log = 0.0
        self._stop_log = threading.Event()
        # Background progress: the delivery code may block inside
        # one huge
        # sendall() for minutes, so sendall-side logging alone
        # shows nothing during exactly the stalls we must see.
        # VirtualSocket.tx_bytes advances per USB chunk.
        threading.Thread(target=self._progress_loop,
                         name="nim-progress", daemon=True).start()

    # -- progress math (denominator = client total once known) --
    @property
    def total(self) -> int:
        return self._total

    def pct(self, sent=None) -> int:
        sent = self.sent if sent is None else sent
        return max(0, min(100, sent * 100 // self._total))

    @property
    def is_complete(self) -> bool:
        """Exit (or clean end) after >=99% of the client total."""
        return self.sent * 100 >= 99 * self._total and (
            self.exit_seen or self.client_total is not None)

    def _note_progress(self) -> None:
        if self._on_progress is not None:
            try:
                self._on_progress(self.pct(), self.sent, self._total)
            except Exception:
                pass

    # -- recv-side request parsing --
    def recv(self, n, *args, **kwargs):
        data = self._conn.recv(n, *args, **kwargs)
        if data and self._rx_parse_ok:
            try:
                self._feed_rx(data)
            except Exception:
                self._rx_parse_ok = False
        return data

    def _feed_rx(self, data: bytes) -> None:
        self._rx_buf += data
        while self._rx_buf:
            if self._rx_capture is not None:
                take = min(len(self._rx_buf),
                           8 - len(self._rx_capture))
                self._rx_capture += self._rx_buf[:take]
                del self._rx_buf[:take]
                if len(self._rx_capture) < 8:
                    return
                (total,) = struct.unpack("<q", self._rx_capture)
                self._rx_capture = None
                if total > 0:
                    self.client_total = total
                    self._total = total
                    self._next_pct = self.pct() + 1
                    LOG.info(
                        "nim client total_size=%d bytes "
                        "(catalog total %d); progress denominator "
                        "updated", total, self._catalog_total)
                    self._note_progress()
                continue
            if self._rx_skip:
                take = min(len(self._rx_buf), self._rx_skip)
                del self._rx_buf[:take]
                self._rx_skip -= take
                if self._rx_skip:
                    return
                continue
            if len(self._rx_buf) < self._HDR.size:
                return
            magic, msg_id, _pad, meta_size, data_size = \
                self._HDR.unpack(self._rx_buf[:self._HDR.size])
            if magic != self._MAGIC_REQUEST or data_size < 0 \
                    or meta_size > 0x1000:
                self._rx_parse_ok = False
                self._rx_buf.clear()
                return
            del self._rx_buf[:self._HDR.size]
            if msg_id == self._MSG_EXIT:
                self.exit_seen = True
            self._rx_skip = meta_size + data_size
            if msg_id == self._MSG_UPDATE_PROGRESS \
                    and data_size == 8:
                self._rx_skip = meta_size
                # Capture the 8 B payload after any meta bytes:
                # handled by _rx_skip first via capture marker.
                self._rx_capture = bytearray()
                if meta_size:
                    # Rare/never in practice; keep it simple and
                    # stop parsing rather than misalign.
                    self._rx_parse_ok = False
                    self._rx_buf.clear()
                    return

    def _log_progress(self, sent: int) -> None:
        dt = max(time.monotonic() - self._t0, 1e-6)
        rate = sent / dt
        eta = max(0.0, (self._total - sent) / rate) if rate else 0
        LOG.info("nim delivery progress: %d%% (%d/%d bytes, "
                 "%.2f MiB/s, ETA %.0fs)",
                 self.pct(sent), min(sent, self._total),
                 self._total, rate / (1024 * 1024), eta)
        self._note_progress()

    def _progress_loop(self) -> None:
        last_tx = -1
        stall_since = None
        while not self._stop_log.wait(5.0):
            tx = getattr(self._conn, "tx_bytes", self.sent)
            sent = max(self.sent, min(tx, self._total))
            if tx == last_tx and sent < self._total:
                if stall_since is None:
                    stall_since = time.monotonic()
                LOG.warning(
                    "nim delivery STALL: no tx progress for %.0fs "
                    "(%d/%d bytes, tx_bytes=%d)",
                    time.monotonic() - stall_since,
                    min(sent, self._total), self._total, tx)
            else:
                stall_since = None
                self._log_progress(sent)
            last_tx = tx
            if sent >= self._total:
                return

    def close(self) -> None:
        self._stop_log.set()
        self._conn.close()

    def sendall(self, data: bytes) -> None:
        self._conn.sendall(data)
        self.sent += len(data)
        pct = self.pct()
        now = time.monotonic()
        # Every 1% or 2 s (was 5%: at the observed slow rate the
        # GUI bar never moved). Log line format is parsed by the
        # app (PROGRESS_RE) -- keep the prefix stable.
        if (pct >= self._next_pct or self.sent >= self._total
                or now - self._last_log >= 2.0):
            self._log_progress(self.sent)
            self._next_pct = pct + 1
            self._last_log = now

    def __getattr__(self, name):
        return getattr(self._conn, name)


class PcServerModules:
    """Protocol-module selection: legacy PC_SERVER or built-in.

    Default (both flags False) is exactly the legacy behavior: all
    four modules are imported from the user-supplied PC_SERVER
    folder.  With ``builtin_ldn`` / ``builtin_delivery`` the
    corresponding self-written module is used instead and the
    external file is neither required nor imported.  ``nx1_keys``
    has no built-in replacement yet.

    ``pc_server_dir=None`` is only useful for a built-in delivery
    dry-run (catalog validation); live operation needs the folder
    for secret extraction and the LCS lobby.
    """

    MODULE_NAMES = ("nx1_keys", "ldn_nl80211", "lcs_host",
                    "nx2_pc_server")

    def __init__(self, pc_server_dir: Path | None = None, *,
                 builtin_ldn: bool = False,
                 builtin_delivery: bool = False,
                 builtin_lcs: bool = False) -> None:
        self.builtin_ldn = bool(builtin_ldn)
        self.builtin_delivery = bool(builtin_delivery)
        self.builtin_lcs = bool(builtin_lcs)
        self.nx1_keys: ModuleType | None = None
        self.lcs_host: ModuleType | None = (
            lcs_protocol if self.builtin_lcs else None)
        self.ldn = ldn_protocol if self.builtin_ldn else None
        self.pc_server = (
            delivery_protocol if self.builtin_delivery else None)
        if pc_server_dir is None:
            if not self.builtin_delivery:
                raise ValueError(
                    "PC_SERVERフォルダが必要です"
                    "（内蔵配信のdry-run以外）。")
            return
        required = ["nx1_keys"]
        if not self.builtin_lcs:
            required.append("lcs_host")
        if not self.builtin_ldn:
            required.append("ldn_nl80211")
        if not self.builtin_delivery:
            required.append("nx2_pc_server")
        if not pc_server_dir.is_dir():
            raise ValueError(
                f"PC_SERVERフォルダが見つかりません: {pc_server_dir}\n"
                "AIOパッケージ内の PC_SERVER フォルダを指定してください。")
        missing = [f"{name}.py" for name in required
                   if not (pc_server_dir / f"{name}.py").is_file()]
        if missing:
            nested = pc_server_dir / "PC_SERVER"
            hint = (
                "PC_SERVERフォルダの中身が不足しています。\n"
                f"指定されたフォルダ: {pc_server_dir}\n"
                "見つからないファイル: " + ", ".join(missing) + "\n"
                "AIOフォルダそのものではなく、その中にある"
                " PC_SERVER フォルダ自体を指定してください"
                "（例: ...\\AIO_nx2-local-updater_1.0.1\\PC_SERVER）。")
            if all((nested / f"{name}.py").is_file()
                   for name in required):
                hint += f"\nこのフォルダが正しそうです: {nested}"
            raise ValueError(hint)
        # Selected folder must be on sys.path BEFORE importing any
        # PC_SERVER module, and stale copies imported from a
        # previously selected folder must not shadow it.
        resolved = str(pc_server_dir.resolve())
        if resolved in sys.path:
            sys.path.remove(resolved)
        sys.path.insert(0, resolved)
        for name in self.MODULE_NAMES:
            mod = sys.modules.get(name)
            if mod is None:
                continue
            mod_file = getattr(mod, "__file__", None)
            if (not mod_file
                    or str(Path(mod_file).resolve().parent) != resolved):
                del sys.modules[name]
        importlib.invalidate_caches()
        # ldn_nl80211 imports fcntl (Unix-only) at module level for
        # its TAP code path, which we never call on Windows. Inject a
        # stub so the pure protocol functions can be imported.
        if "fcntl" not in sys.modules:
            try:
                import fcntl  # noqa: F401
            except ImportError:
                import types

                stub = types.ModuleType("fcntl")
                stub.ioctl = lambda *a, **k: (_ for _ in ()).throw(  # type: ignore[attr-defined]
                    OSError("fcntl.ioctl is not available on Windows")
                )
                sys.modules["fcntl"] = stub
        try:
            self.nx1_keys = importlib.import_module("nx1_keys")
            if not self.builtin_lcs:
                self.lcs_host = importlib.import_module("lcs_host")
            if not self.builtin_ldn:
                self.ldn = importlib.import_module("ldn_nl80211")
            if not self.builtin_delivery:
                self.pc_server = importlib.import_module(
                    "nx2_pc_server")
        except ModuleNotFoundError as e:
            if (e.name or "").split(".")[0] == "cryptography":
                raise RuntimeError(
                    "必要なライブラリ cryptography が不足しています。\n"
                    "このPythonにインストールしてください:\n"
                    f'    "{sys.executable}" -m pip install cryptography\n'
                    "exe版の場合は、cryptographyを同梱して再ビルドが"
                    "必要です（app/build_windows.bat）。") from e
            raise

    def extract_secrets(self, prod_keys_path: Path, nx1_fw_path: Path):
        """Extract secrets in RAM from user-supplied files.

        Only paths pass through this layer; key material stays inside
        the returned object in this process and is never logged.
        """
        if self.nx1_keys is None:
            raise RuntimeError(
                "秘密情報の抽出にはPC_SERVERフォルダ"
                "（nx1_keys.py）が必要です。")
        return self.nx1_keys.extract_all_nx1_secrets(
            prod_keys_path, nx1_fw_path
        )


class LdnHost:
    def __init__(
        self,
        modules: PcServerModules,
        client: Esp32Client,
        *,
        channel: int = 1,
        nickname: str = "PCUpdater",
        carrier_tid: int = 0x0100152000022000,  # Mario Kart 8 Deluxe
        carrier_ver: str = "3.0.4",
        carrier_app_version: int = 0,
        carrier_size: int = 0,
        finalize_timeout_s: float = FINALIZE_TIMEOUT_S,
    ) -> None:
        self.modules = modules
        self.client = client
        self.channel = channel
        self.nickname = nickname
        self.carrier_tid = carrier_tid
        self.carrier_ver = carrier_ver
        self.carrier_app_version = carrier_app_version
        self.carrier_size = carrier_size
        self.backend: Esp32RadioBackend | None = None
        self.session_token = random.randint(1, 0xFFFFFFFF)
        self._stop = threading.Event()
        # transfer_complete: nim reached >=99-100% and exited;
        # the group must stay alive while the console finalizes.
        # delivery_complete: final completion (LCS 0x1a/leave/
        # disconnect after transfer, or finalize timeout); the
        # app/CLI watch this to auto-stop cleanly instead of
        # idling until the operator presses stop.
        self.transfer_complete = threading.Event()
        self.delivery_complete = threading.Event()
        self.finalize_timeout_s = finalize_timeout_s
        self._finalize_timer: threading.Timer | None = None
        self._delivery_pct = 0

    def _advertise_data(self, accept_join: bool, members: int, state: int):
        return self.modules.lcs_host.build_lcs_advertise_data(
            nickname=self.nickname,
            session_token=self.session_token,
            accept_join=accept_join,
            current_members=members,
            max_members=8,
            lobby_state=state,
            carrier_title_id=self.carrier_tid,
            carrier_app_version=self.carrier_app_version,
            carrier_size=self.carrier_size,
            carrier_display_version=self.carrier_ver,
        )

    def start_advertising(self, secrets_obj) -> Esp32RadioBackend:
        """Gate 1: AP + advertisement only. No join, no delivery."""
        self.backend = Esp32RadioBackend(
            client=self.client,
            ldn=self.modules.ldn,
            channel=self.channel,
            secrets_obj=secrets_obj,
            application_data=self._advertise_data(True, 1, 0),
        )
        self.backend.start()
        LOG.info(
            "advertising '%s' on ch%d (display check only; do not join)",
            self.nickname,
            self.channel,
        )
        return self.backend

    def enable_join(self) -> None:
        """Gate 2: install session key, accept LDN authentication."""
        assert self.backend is not None
        self.backend.enable_join()
        LOG.info("join handling enabled (authentication + IP only)")

    # LCS message IDs that must never be sent in gate-2 observation
    # mode: start communication, phase notify, assign sender,
    # assign SystemUpdate receiver (the update trigger).
    _OBS_FORBIDDEN_MSG_IDS = frozenset({0x0A, 0x0C, 0x0E, 0x10})

    def start_join_observation(self) -> None:
        """Gate 2: observation-only LCS lobby on TCP 55555.

        Accepts the peer's JOIN (0x05/0x18), replies JOIN ACK
        (0x07) + lobby state (0x09), then only reads and logs.
        It never sends start/phase/assign messages, so no update
        can be triggered from this mode. Delivery (--enable-delivery)
        is a separate, later gate.
        """
        assert self.backend is not None
        shim = SocketShim(self.client)
        # lcs_host helpers take a socket-like object; recv_exact
        # only uses .recv(), which VirtualSocket provides.
        threading.Thread(
            target=self._join_observation_loop,
            args=(shim,),
            name="lcs-observe",
            daemon=True,
        ).start()
        LOG.info("LCS observation listener starting on TCP 55555 "
                 "(JOIN only; no start/delivery messages)")

    def _obs_send(self, conn, data: bytes) -> None:
        """Send one framed LCS message, enforcing the forbidden set."""
        if len(data) >= 2 and data[1] in self._OBS_FORBIDDEN_MSG_IDS:
            raise RuntimeError(
                f"refusing to send LCS msg 0x{data[1]:02x} in "
                "observation mode"
            )
        conn.sendall(data)

    def _join_observation_loop(self, shim: SocketShim) -> None:
        lcs = self.modules.lcs_host
        assert self.backend is not None
        listener = shim.socket(shim.AF_INET, shim.SOCK_STREAM)
        listener.setsockopt(shim.SOL_SOCKET, shim.SO_REUSEADDR, 1)
        listener.bind((self.backend.host_ip, lcs.LCS_CTRL_PORT))
        listener.listen(2)
        listener.settimeout(0.5)
        LOG.info("LCS observation listening on %s:%d",
                 self.backend.host_ip, lcs.LCS_CTRL_PORT)
        while not self._stop.is_set():
            try:
                conn, addr = listener.accept()
            except TimeoutError:
                continue
            LOG.info("LCS TCP connection from %s (observation)", addr)
            try:
                self._observe_one_client(conn)
            except Exception:
                LOG.exception("LCS observation client error")
            finally:
                try:
                    conn.close()
                except Exception:
                    pass
            LOG.info("LCS observation connection closed")

    def _observe_one_client(self, conn) -> None:
        lcs = self.modules.lcs_host
        conn.settimeout(1.0)
        joined = False
        while not self._stop.is_set():
            try:
                msg = lcs.recv_lcs_message(conn)
            except TimeoutError:
                continue
            if msg is None:
                LOG.info("LCS peer closed connection")
                return
            msg_id, payload = msg
            LOG.info("LCS rx msg=0x%02x len=%d", msg_id, len(payload))
            if msg_id in (lcs.MSG_CLIENT_JOIN, lcs.MSG_CLIENT_RESYNC_JOIN):
                try:
                    client = lcs.parse_join_payload(payload)
                    LOG.info(
                        "LCS JOIN nick=%r apps=%d (observation; "
                        "replying ACK + lobby state only)",
                        client.nickname, client.app_count,
                    )
                    app_block = client.app_block
                except Exception as exc:
                    LOG.warning("LCS JOIN parse failed: %s", exc)
                    app_block = b""
                self._obs_send(conn, lcs.build_join_ack(2))
                members = [(1, self.nickname), (2, "Switch2")]
                self._obs_send(
                    conn,
                    lcs.build_lobby_state_broadcast(
                        members, app_block=app_block or None
                    ),
                )
                if not joined:
                    joined = True
                    LOG.info("GATE2 LCS JOIN OBSERVED: ACK + lobby "
                             "state sent; not sending start/delivery")
                    # Reflect 2 members in the advertisement.
                    assert self.backend is not None
                    self.backend.set_application_data(
                        self._advertise_data(True, 2, 0)
                    )
            elif msg_id == lcs.MSG_CLIENT_LEAVE:
                LOG.info("LCS peer left lobby")
                return
            else:
                # Read-only: log and never reply with phase/assign.
                LOG.info("LCS msg 0x%02x observed only (no reply)",
                         msg_id)

    def _on_lcs_client_left(self) -> None:
        # LCS leave / transfer-done (0x1a) / LCS disconnect after
        # >=99% means the console finished finalizing (it then
        # reboots into the new firmware). This is the normal final
        # completion, whether it arrives after nim Exit or first.
        # Ignore the callback fired by our own stop() teardown.
        if self._delivery_pct >= 99 and not self._stop.is_set():
            self._mark_delivery_complete("LCS leave/transfer-done")
        if self.backend is not None:
            try:
                self.backend.set_application_data(
                    self._advertise_data(True, 1, 0))
            except Exception:
                pass  # stopping anyway after completion

    def _mark_transfer_complete(self, why: str) -> None:
        """nim is done; wait for the console to finalize.

        Do NOT set delivery_complete here: the app/CLI auto-stop
        on it, and stopping kills the LDN group the console is
        still using to finalize (2211-0517 in the external run).
        """
        if (self.transfer_complete.is_set()
                or self.delivery_complete.is_set()):
            return
        self._delivery_pct = 100
        self.transfer_complete.set()
        LOG.info("nim transfer complete: 100%% (%s) -- waiting "
                 "for the console to finalize; keeping the group "
                 "alive, do not stop yet (timeout %.0fs)",
                 why, self.finalize_timeout_s)
        timer = threading.Timer(self.finalize_timeout_s,
                                self._finalize_timed_out)
        timer.daemon = True
        self._finalize_timer = timer
        timer.start()

    def _finalize_timed_out(self) -> None:
        if self._stop.is_set():
            return  # operator stopped; not a completion
        self._mark_delivery_complete(
            "finalize wait timeout %.0fs (no LCS "
            "transfer-done/leave received)"
            % self.finalize_timeout_s)

    def _mark_delivery_complete(self, why: str) -> None:
        if self.delivery_complete.is_set():
            return
        if self._finalize_timer is not None:
            self._finalize_timer.cancel()
            self._finalize_timer = None
        self._delivery_pct = 100
        LOG.info("nim delivery complete: 100%% (%s) -- "
                 "配信完了、自動停止します", why)
        self.delivery_complete.set()

    def start_delivery(
        self,
        secrets_obj,
        fw_dir: Path,
        *,
        variation_id: int = 12,
        group_id: int = 8,
        manual: bool = True,
        dry_run: bool = True,
        catalog=None,
    ) -> None:
        """Gate 3+: lcs lobby + nim delivery over the virtual sockets.

        Defaults are conservative (manual trigger, dry-run). Actual
        update execution is out of scope for the experiment phase and
        must be enabled deliberately by the operator.

        """
        assert self.backend is not None
        pc = self.modules.pc_server
        if catalog is None:
            catalog, summary = load_and_validate_catalog(
                self.modules, fw_dir)
            log_catalog_plan(summary, fw_dir)
        LOG.info("delivery mode=firmware has_exfat=%s total=%d bytes",
                 catalog.has_exfat,
                 summarize_catalog(catalog)["total_bytes"])
        delivery_ver = catalog.sysupdate_meta.version
        delivery_info = pc.build_delivery_info(
            version=delivery_ver,
            system_update_id=catalog.sysupdate_meta.title_id,
            has_exfat=catalog.has_exfat,
            hmac_key=secrets_obj.ns_hmac_key,
            old_system_update_id=pc.RETAIL_OLD_SYSUP_ID,
            variation_id=variation_id,
            firmware_group_id=group_id,
            platform=1,
        )

        # Route lcs_host's socket usage through the ESP32 relay.
        shim = SocketShim(self.client)
        self.modules.lcs_host.socket = shim  # type: ignore[attr-defined]

        backend = self.backend

        def update_adv(accept_join: bool, members: int, state: int) -> None:
            backend.set_application_data(
                self._advertise_data(accept_join, members, state)
            )

        lcs_srv = self.modules.lcs_host.LcsHostServer(
            bind_ip=backend.host_ip,
            sender_ip=backend.host_ip,
            delivery_info=delivery_info,
            host_nickname=self.nickname,
            port=self.modules.lcs_host.LCS_CTRL_PORT,
            auto_start=not manual,
            on_client_joined=lambda _c: update_adv(True, 2, 0),
            on_transfer_started=lambda: update_adv(False, 2, 2),
            on_client_left=self._on_lcs_client_left,
        )
        def _lcs_serve() -> None:
            LOG.info("delivery phase: LCS lobby thread started")
            try:
                lcs_srv.serve(once=False, stop_event=self._stop)
            except Exception:
                LOG.exception("delivery phase: LCS lobby thread error")
            LOG.info("delivery phase: LCS lobby thread exited "
                     "(stop=%s)", self._stop.is_set())

        threading.Thread(
            target=_lcs_serve, name="lcs-host", daemon=True,
        ).start()
        threading.Thread(
            target=self._nim_loop,
            args=(shim, backend.host_ip, catalog, dry_run),
            name="nim-dlv",
            daemon=True,
        ).start()
        LOG.info("lcs + nim delivery threads started (dry_run=%s)", dry_run)

    def _nim_loop(self, shim: SocketShim, host_ip: str, catalog, dry_run: bool):
        pc = self.modules.pc_server
        listener = shim.socket(shim.AF_INET, shim.SOCK_STREAM)
        listener.setsockopt(shim.SOL_SOCKET, shim.SO_REUSEADDR, 1)
        listener.bind((host_ip, pc.DELIVERY_PORT_DEFAULT))
        listener.listen(2)
        listener.settimeout(0.5)
        while not self._stop.is_set():
            try:
                conn, addr = listener.accept()
            except TimeoutError:
                continue
            total = summarize_catalog(catalog)["total_bytes"]
            LOG.info("nim client %s connected; serving up to %d bytes "
                     "(dry_run=%s)", addr, total, dry_run)
            t0 = time.monotonic()
            self.backend.set_delivery_mode(True)
            ps = ProgressSocket(
                conn, total,
                on_progress=lambda pct, _s, _t:
                    setattr(self, "_delivery_pct", pct))
            try:
                pc.handle_nim_client(ps, addr, catalog,
                                     dry_run=dry_run)
                LOG.info("delivery phase: nim session ended cleanly "
                         "after %.1fs (peer Exit or disconnect)",
                         time.monotonic() - t0)
                if not dry_run and ps.is_complete:
                    # Final 100% line so GUI/log land on 100 even
                    # if the last progress tick was 99%.
                    ps._log_progress(ps.total)
                    self._mark_transfer_complete(
                        "nim Exit at %d%% of client total %d"
                        % (ps.pct(), ps.total))
                    return
            except Exception:
                LOG.exception(
                    "delivery phase: nim session aborted after %.1fs "
                    "(disconnect?)", time.monotonic() - t0)
                if not dry_run and ps.is_complete:
                    self._mark_transfer_complete(
                        "nim disconnect at %d%% of client total %d"
                        % (ps.pct(), ps.total))
                    return

    def stop(self) -> None:
        # Manual stop works immediately, including during the
        # finalize wait; it is not a delivery completion.
        if self._finalize_timer is not None:
            self._finalize_timer.cancel()
            self._finalize_timer = None
        self._stop.set()
        if self.backend is not None:
            self.backend.stop()
