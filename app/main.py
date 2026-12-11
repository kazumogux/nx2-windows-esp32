"""NX2 Windows + ESP32-S3 distributable app prototype (tkinter GUI).

Run in dev (from the project root, in the IDF venv or any Python
with pyserial + cryptography):

    python app/main.py

Safety rules carried over from the CLI:
- prod.keys and Switch firmware are user-supplied local files only;
  they are never bundled, downloaded, or uploaded by this app.
- Delivery starts only after an explicit confirmation dialog, and
  the update itself is approved by the user on the Switch 2.
- Settings JSON stores paths/nickname/channel only (no key data).
"""

from __future__ import annotations

import ctypes
import datetime
import importlib
import json
import logging
import os
import queue
import re
import subprocess
import sys
import threading
import time
import webbrowser
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, font as tkfont, messagebox, ttk

APP_DIR = Path(__file__).resolve().parent
PROJECT_DIR = APP_DIR.parent
# Dev: reuse ../host package. Frozen (PyInstaller): nx2esp is bundled
# via the spec's pathex, so the import below just works.
sys.path.insert(0, str(PROJECT_DIR / "host"))
sys.path.insert(0, str(APP_DIR))

from i18n import (LANGUAGES, detect_language,  # noqa: E402
                  system_language_info, tr)
from nx2esp.carriers import (  # noqa: E402
    CARRIERS, DEFAULT_CARRIER, parse_carrier_values)
from port_scan import scan_ports  # noqa: E402

CARRIER_KEYS = ["mk8d", "odyssey", "botw", "minecraft", "civ7",
                "custom"]
# Firmware update only (exFAT-only mode removed 2026-12-07,
# reverting to the proven FW delivery).  Persisted settings
# "mode" from older builds falls back to firmware safely.
MODE_FIRMWARE = "firmware"
MODE_KEYS = [MODE_FIRMWARE]


def normalize_mode(value) -> str:
    return MODE_FIRMWARE
# Sources for title IDs whose carrier version is unconfirmed.
CARRIER_SOURCES = {
    "botw": "switchbrew.org Title list/Games",
    "civ7": "github.com/seedds/nxnative dm/games/README.md",
}


def carrier_field_texts(key):
    preset = CARRIERS[key]
    return (f"0x{preset['title_id']:016x}",
            f"0x{preset['app_version']:x}",
            preset["display_version"])

SETTINGS_APP_NAME = "nx2-esp32-updater"
# GBAtemp thread first post holds the AIO attachment.
AIO_DOWNLOAD_URL = (
    "https://gbatemp.net/threads/"
    "updating-a-switch-2-to-23-0-1-from-a-modded-switch-1.686892/")
AIO_LINK_TEXT = "AIO NX2 Local Updater v1.0.1"


def primary_settings_path(env=None, platform=None, home=None) -> Path:
    """Preferred settings.json: per-user AppData (Windows).

    NOT next to the exe: the exe lives in app/dist, which the
    build script cleans on every rebuild (it preserves/restores
    a legacy settings.json there, but dist is still no home for
    settings), and Program Files installs are not writable --
    both made settings "disappear" on reopen.  %APPDATA%
    survives rebuilds and exe moves, and the build script never
    touches it.
    """
    env = os.environ if env is None else env
    platform = sys.platform if platform is None else platform
    home = Path.home() if home is None else Path(home)
    if platform == "win32":
        appdata = env.get("APPDATA")
        base = Path(appdata) if appdata else \
            home / "AppData" / "Roaming"
    else:
        xdg = env.get("XDG_CONFIG_HOME")
        base = Path(xdg) if xdg else home / ".config"
    return base / SETTINGS_APP_NAME / "settings.json"


def legacy_settings_paths():
    """Old locations, read once and migrated to AppData."""
    paths = []
    if getattr(sys, "frozen", False):
        paths.append(Path(sys.executable).resolve().parent
                     / "settings.json")
    paths.append(APP_DIR / "settings.json")
    return paths


def settings_candidates():
    seen, out = set(), []
    for path in [primary_settings_path()] + legacy_settings_paths():
        if str(path) not in seen:
            seen.add(str(path))
            out.append(path)
    return out


def settings_path() -> Path:
    """Primary settings.json path (AppData; see above)."""
    return primary_settings_path()


def load_settings_data(candidates=None):
    """(data, source_path) from the first readable candidate."""
    for path in (settings_candidates() if candidates is None
                 else candidates):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if isinstance(data, dict):
            return data, path
    return {}, None


def save_settings_data(data, candidates=None):
    """Atomically save to the first writable candidate.

    Returns the path written, or None.  Write-then-replace so a
    kill mid-save cannot corrupt the previous settings.
    """
    for path in (settings_candidates() if candidates is None
                 else candidates):
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".json.tmp")
            tmp.write_text(
                json.dumps(data, ensure_ascii=False, indent=2),
                encoding="utf-8")
            os.replace(tmp, path)
            return path
        except Exception:
            continue
    return None


SETTINGS_PATH = settings_path()


def debug_log_path() -> Path:
    """app_debug.log location: next to the exe (frozen) or app dir."""
    return SETTINGS_PATH.parent / "app_debug.log"


def write_debug_log(msg: str, enabled: bool = False) -> None:
    """Startup diagnostics sink -- debug file only, never the GUI.

    The GUI log pane is for user-relevant events (verification,
    flashing, delivery, errors).  Language/icon/port diagnostics
    go here, and only when --debug was passed, so a normal run
    leaves no file behind either.
    """
    if not enabled:
        return
    try:
        with debug_log_path().open("a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")
    except Exception:
        pass


def delivery_log_filename(now=None) -> str:
    """Per-delivery log name, stamped with the start datetime."""
    now = datetime.datetime.now() if now is None else now
    return now.strftime("delivery-%Y%m%d-%H%M%S.log")


class DeliveryLogFile:
    """Thread-safe append/flush sink for one delivery session.

    Created when the user confirms delivery start, in the same
    folder as settings.json (%APPDATA%\\nx2-esp32-updater\\ on
    Windows), named by start datetime so each run keeps its own
    file for troubleshooting (e.g. sending the log to ask about
    a 2211-0516 meta-missing error).  It only ever receives the
    same lines the GUI log pane shows -- prod.keys contents are
    never logged anywhere, so no key material can land here.
    Every write flushes, so the file is usable even if the app
    is killed mid-transfer.  Write failures are swallowed: a
    log problem must never break a delivery.
    """

    def __init__(self, path: Path):
        self.path = Path(path)
        self._lock = threading.Lock()
        self._fh = self.path.open("a", encoding="utf-8")

    def write(self, line: str) -> None:
        with self._lock:
            if self._fh is None:
                return
            try:
                self._fh.write(line.rstrip("\n") + "\n")
                self._fh.flush()
            except Exception:
                pass

    def close(self) -> None:
        with self._lock:
            if self._fh is not None:
                try:
                    self._fh.close()
                except Exception:
                    pass
                self._fh = None


def create_delivery_log(base_dir=None, now=None) -> DeliveryLogFile:
    """Create a fresh delivery-YYYYMMDD-HHMMSS.log in base_dir.

    base_dir defaults to the settings.json folder.  Uses O_EXCL
    so a same-second second run gets a -2/-3 suffix instead of
    appending to (or clobbering) the previous run's log.
    """
    base = SETTINGS_PATH.parent if base_dir is None \
        else Path(base_dir)
    base.mkdir(parents=True, exist_ok=True)
    name = delivery_log_filename(now)
    stem, suffix = name[:-4], name[-4:]
    for i in range(1, 100):
        candidate = base / (name if i == 1
                            else f"{stem}-{i}{suffix}")
        try:
            fd = os.open(candidate,
                         os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            continue
        os.close(fd)
        return DeliveryLogFile(candidate)
    raise OSError(f"cannot create delivery log in {base}")


PROGRESS_RE = re.compile(
    r"nim delivery progress: (\d+)% \((\d+)/(\d+) bytes, "
    r"([\d.]+) MiB/s, ETA (\d+)s\)")
# esptool: "Writing at 0x00010000... (42 %)" per file (resets each
# file), then "Wrote 12345 bytes (...) at 0x00010000 in ...".
ESPTOOL_WRITING_RE = re.compile(
    r"Writing at 0x([0-9a-fA-F]+)\.\.\.\s*\((\d+)\s*%\)")
ESPTOOL_WROTE_RE = re.compile(
    r"Wrote \d+ bytes .* at 0x([0-9a-fA-F]+)")


def parse_esptool_progress(line: str, segments):
    """Overall flash % from one esptool output line, or None.

    segments: [(flash_offset, size), ...] in write order.  esptool's
    % is per file, so weight it by file size for a single bar that
    only moves forward across bootloader/partition/app.
    """
    if not segments:
        return None
    total = sum(size for _off, size in segments)
    if total <= 0:
        return None
    m = ESPTOOL_WRITING_RE.search(line)
    if m:
        addr, pct = int(m.group(1), 16), int(m.group(2))
        done = 0
        for off, size in segments:
            if off <= addr < off + size or (addr >= off and
                                           off == segments[-1][0]):
                done += size * min(pct, 100) / 100
                break
            if addr >= off + size:
                done += size
        return max(0, min(100, round(done * 100 / total)))
    m = ESPTOOL_WROTE_RE.search(line)
    if m:
        addr = int(m.group(1), 16)
        done = sum(size for off, size in segments if off <= addr)
        return max(0, min(100, round(done * 100 / total)))
    return None


class _ProgressLineWriter:
    """File-like sink splitting esptool output on \\r and \\n.

    esptool updates its % with carriage returns, so line iteration
    would only deliver progress at the end.  Each complete segment
    goes to on_line immediately.
    """

    def __init__(self, on_line):
        self._on_line = on_line
        self._buf = ""

    def write(self, text):
        self._buf += text
        while True:
            idx = [i for i in (self._buf.find("\r"),
                               self._buf.find("\n")) if i >= 0]
            if not idx:
                break
            i = min(idx)
            line, self._buf = self._buf[:i], self._buf[i + 1:]
            if line.strip():
                self._on_line(line.rstrip())
        return len(text)

    def flush(self):
        if self._buf.strip():
            self._on_line(self._buf.rstrip())
        self._buf = ""

# Firmware binaries expected in app/firmware_bins/ (see its README).
FLASH_FILES = [
    ("0x0", "bootloader.bin"),
    ("0x8000", "partition-table.bin"),
    ("0x10000", "nx2_esp32_radio.bin"),
]

# Modules that must exist directly inside the user-selected
# PC_SERVER folder (they are imported from there at runtime).
PC_SERVER_MODULES = ("nx1_keys", "ldn_nl80211", "lcs_host",
                     "nx2_pc_server")
REQUIRED_PC_SERVER_FILES = tuple(
    f"{name}.py" for name in PC_SERVER_MODULES)

# (import name, pip package name) needed by validation/delivery.
REQUIRED_PACKAGES = (("serial", "pyserial"),
                     ("cryptography", "cryptography"))


def missing_dependencies(importer=importlib.import_module) -> list:
    """Pip package names whose import fails in this Python."""
    missing = []
    for import_name, pip_name in REQUIRED_PACKAGES:
        try:
            importer(import_name)
        except Exception:
            missing.append(pip_name)
    return missing


def dependency_error_message(missing: list, lang: str = "ja") -> str:
    key = ("deps_missing_frozen" if getattr(sys, "frozen", False)
           else "deps_missing_dev")
    return tr(lang, key, pkgs=", ".join(missing),
              pkgs_space=" ".join(missing), exe=sys.executable)

def ensure_dependencies(lang: str = "ja") -> None:
    """Raise RuntimeError with install instructions if deps missing."""
    missing = missing_dependencies()
    if missing:
        raise RuntimeError(dependency_error_message(missing, lang))


def check_pc_server_dir(pc_dir_str: str, lang: str = "ja") -> Path:
    """Validate the selected PC_SERVER folder before any import.

    Raises ValueError with a localized explanation (including the
    likely correct subfolder) when the wrong folder was selected,
    instead of a bare "No module named 'nx1_keys'".
    """
    pc_dir = Path(pc_dir_str).expanduser()
    if not pc_dir.is_dir():
        raise ValueError(tr(lang, "pc_server_not_found", path=pc_dir))
    missing = [name for name in REQUIRED_PC_SERVER_FILES
               if not (pc_dir / name).is_file()]
    if missing:
        hint = tr(lang, "pc_server_incomplete", path=pc_dir,
                  missing=", ".join(missing))
        nested = pc_dir / "PC_SERVER"
        if all((nested / name).is_file()
               for name in REQUIRED_PC_SERVER_FILES):
            hint += tr(lang, "pc_server_nested_hint", path=nested)
        raise ValueError(hint)
    return pc_dir

def prepare_pc_server_path(pc_dir: Path) -> None:
    """Put pc_dir first on sys.path and evict stale cached modules.

    If a previous attempt imported nx1_keys etc. from a different
    folder, Python would keep using those; drop them so the newly
    selected folder is the one that gets imported.
    """
    resolved = str(pc_dir.resolve())
    if resolved in sys.path:
        sys.path.remove(resolved)
    sys.path.insert(0, resolved)
    for name in PC_SERVER_MODULES:
        mod = sys.modules.get(name)
        if mod is None:
            continue
        mod_file = getattr(mod, "__file__", None)
        if not mod_file or str(Path(mod_file).resolve().parent) != resolved:
            del sys.modules[name]
    importlib.invalidate_caches()


def load_pc_server_modules(pc_dir_str: str, lang: str = "ja"):
    """Dependency + folder checks, sys.path setup, then import.

    Used by both validation and delivery so neither path can hit a
    bare ModuleNotFoundError for nx1_keys / cryptography.
    """
    ensure_dependencies(lang)
    pc_dir = check_pc_server_dir(pc_dir_str, lang)
    prepare_pc_server_path(pc_dir)
    from nx2esp.ldn_host import PcServerModules
    try:
        return PcServerModules(pc_dir)
    except ModuleNotFoundError as e:
        raise RuntimeError(format_error_hint(e, lang)) from e


def format_error_hint(e: BaseException, lang: str = "ja") -> str:
    """Reason + actionable hint for common failures."""
    if isinstance(e, ModuleNotFoundError):
        name = (e.name or "").split(".")[0]
        pip_name = dict(REQUIRED_PACKAGES).get(name)
        if pip_name:
            return dependency_error_message([pip_name], lang)
        if name in PC_SERVER_MODULES:
            return tr(lang, "pc_module_failed", name=name, e=e)
        return tr(lang, "module_not_found", e=e, exe=sys.executable)
    if isinstance(e, FileNotFoundError):
        return tr(lang, "file_not_found", path=e.filename or e)
    if isinstance(e, PermissionError):
        return tr(lang, "access_denied", path=e.filename or e)
    return str(e)

def format_start_confirm(values: dict, summary: dict,
                         lang: str = "ja") -> str:
    """Confirmation dialog body: pre-check results + settings."""
    total = summary["total_bytes"]
    eta = tr(lang, "eta_range",
             lo=total / (0.85 * 1024 * 1024) / 60,
             hi=total / (0.37 * 1024 * 1024) / 60)
    return tr(
        lang, "confirm_body",
        fw_dir=values["nx2_fw_dir"],
        file_count=summary["file_count"],
        meta_count=summary["meta_count"],
        total_mib=total / (1024 * 1024),
        ver=summary["sysupdate_version"] or 0,
        mode_line=tr(lang, "confirm_mode_firmware"),
        mode_warning="",
        exfat=tr(lang, "exfat_yes" if summary["has_exfat"]
                 else "exfat_no"),
        eta=eta,
        port=values["port"],
        nickname=values["nickname"] or "PCUpdater",
        channel=values["channel"],
        carrier=tr(lang, "carrier_" + values.get(
            "carrier", DEFAULT_CARRIER)),
        carrier_tid=values.get("carrier_tid", "-"),
        carrier_app_version=values.get("carrier_app_version", "-"),
        carrier_display_version=values.get(
            "carrier_display_version", "-"))


JOIN_LOG_MARKERS = ("Client JOIN", "LCS JOIN", "nim client",
                    "LDN station authorized")


def format_guide_steps(carrier: str, nickname: str,
                       lang: str = "ja",
                       mode: str = MODE_FIRMWARE) -> str:
    """Switch 2-side steps with the selected carrier/nickname."""
    return tr(lang, "guide_steps", carrier=carrier,
              nickname=nickname or "PCUpdater")


def format_mib(sent_bytes: int) -> str:
    """MiB for the progress label; keep a decimal under 10 MiB."""
    mib = sent_bytes / (1024 * 1024)
    return f"{mib:.1f}" if mib < 10 else f"{mib:.0f}"


def detect_delivery_phase(line: str, current: str) -> str:
    """Advance waiting -> joined -> transferring -> finalizing
    -> done. Transfer complete is not done: the console still
    has to finalize inside the group."""
    if "nim delivery complete" in line:
        return "done"
    if "nim transfer complete" in line:
        return "finalizing"
    if "nim delivery progress:" in line:
        return "transferring"
    if current == "waiting" and any(m in line
                                     for m in JOIN_LOG_MARKERS):
        return "joined"
    return current


def relabel_cascade_at(menu, cascade_index, label) -> bool:
    """Relabel the cascade_index-th cascade entry; return success.

    A menubar created with the default tearoff=1 has a tearoff entry
    at index 0, which does not accept -label (TclError: unknown
    option "-label").  Find cascades by entry type instead of
    assuming fixed indices, and never raise.
    """
    try:
        end = menu.index("end")
    except Exception:
        return False
    if end is None:
        return False
    seen = 0
    for i in range(end + 1):
        try:
            if menu.type(i) != "cascade":
                continue
            if seen == cascade_index:
                menu.entryconfig(i, label=label)
                return True
            seen += 1
        except Exception:
            continue
    return False


def relabel_first_cascade(menu, label) -> bool:
    return relabel_cascade_at(menu, 0, label)


# Display zoom (View menu / Ctrl+plus / Ctrl+minus / Ctrl+0).
# Independent of the DPI "tk scaling" factor: that one matches the
# display DPI once at startup, this one scales font/padding sizes
# on top of it at the user's request.
UI_SCALES = (1.0, 1.25, 1.5, 2.0)


def normalize_ui_scale(value) -> float:
    """Nearest supported zoom factor; 1.0 for junk/missing."""
    try:
        value = float(value)
    except (TypeError, ValueError):
        return 1.0
    nearest = min(UI_SCALES, key=lambda s: abs(s - value))
    return nearest if abs(nearest - value) < 0.01 else 1.0


def scaled_font_size(base, scale) -> int:
    return max(1, round(base * normalize_ui_scale(scale)))


def next_ui_scale(current, step) -> float:
    """Zoom one step up (+1) / down (-1), clamped to UI_SCALES."""
    idx = UI_SCALES.index(normalize_ui_scale(current))
    idx = min(len(UI_SCALES) - 1, max(0, idx + (1 if step > 0
                                                else -1)))
    return UI_SCALES[idx]


def firmware_bins_dir() -> Path:
    # PyInstaller onefile unpacks datas under sys._MEIPASS.
    base = Path(getattr(sys, "_MEIPASS", APP_DIR))
    return base / "firmware_bins"


def resource_path(name: str) -> Path:
    """Bundled resource (icon etc.): _MEIPASS when frozen, else app/."""
    base = Path(getattr(sys, "_MEIPASS", APP_DIR))
    return base / name


def enable_dpi_awareness() -> None:
    """Opt into per-monitor DPI awareness (Windows) before Tk starts.

    Without this, Windows bitmap-scales the window on high-DPI
    displays and all text looks blurry.  Must run before the Tk
    root window is created; no-op off Windows / on failure.
    """
    if sys.platform != "win32":
        return
    try:
        # PROCESS_SYSTEM_DPI_AWARE = 1 (shcore, Win8.1+)
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
        return
    except Exception:
        pass
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


# Readable UI fonts per language, best first.  Yu Gothic UI is the
# Windows 10/11 Japanese UI font; Meiryo UI / Meiryo are fallbacks
# on older installs.  English uses Segoe UI.
_FONT_CANDIDATES = {
    "ja": ("Yu Gothic UI", "Meiryo UI", "Meiryo", "Segoe UI"),
    "en": ("Segoe UI", "Yu Gothic UI", "Meiryo UI"),
    "es": ("Segoe UI", "Yu Gothic UI", "Meiryo UI"),
    "pt": ("Segoe UI", "Yu Gothic UI", "Meiryo UI"),
    # Malgun Gothic is the Windows Korean UI font.
    "ko": ("Malgun Gothic", "Segoe UI", "Yu Gothic UI"),
    # Microsoft YaHei UI is the Windows Simplified Chinese UI font.
    "zh": ("Microsoft YaHei UI", "Microsoft YaHei", "SimSun",
           "Segoe UI"),
}
_LOG_FONT_CANDIDATES = {
    # Japanese log lines need a Japanese-capable face (Consolas has
    # no kana/kanji and falls back poorly); Yu Gothic UI stays
    # readable at small sizes.  English logs use Consolas.
    "ja": ("Yu Gothic UI", "Meiryo UI", "Meiryo", "Consolas"),
    "en": ("Consolas", "Segoe UI"),
    "es": ("Consolas", "Segoe UI"),
    "pt": ("Consolas", "Segoe UI"),
    # Consolas has no Hangul; Malgun Gothic for Korean logs.
    "ko": ("Malgun Gothic", "Consolas", "Segoe UI"),
    "zh": ("Microsoft YaHei UI", "Microsoft YaHei", "SimSun",
           "Consolas"),
}


def _pick_family(candidates, families) -> str:
    if families:
        available = {f.lower(): f for f in families}
        for cand in candidates:
            if cand.lower() in available:
                return available[cand.lower()]
    return candidates[0]


def font_family_for(lang: str, families=None) -> str:
    return _pick_family(_FONT_CANDIDATES.get(lang, _FONT_CANDIDATES["en"]),
                        families)


def log_font_for(lang: str, families=None, scale=1.0):
    family = _pick_family(
        _LOG_FONT_CANDIDATES.get(lang, _LOG_FONT_CANDIDATES["en"]),
        families)
    return (family, scaled_font_size(10, scale))


class WorkflowState:
    """Step gating: verify -> flash -> delivery (per session).

    Flash is enabled only after the Switch 2 firmware folder check
    passes for the currently selected folder AND delivery mode
    (folder change re-locks until re-verified). Delivery is enabled only
    after a successful flash to the currently selected COM port
    in this session; changing the port invalidates it (even an
    already-flashed board must be flashed once per session, per
    spec).
    """

    def __init__(self):
        self.validated_fw_dir = None
        self.validated_mode = None
        self.flashed_port = None

    def mark_validated(self, fw_dir, mode=MODE_FIRMWARE):
        self.validated_fw_dir = fw_dir or None
        self.validated_mode = normalize_mode(mode) \
            if fw_dir else None

    def invalidate_validation(self):
        self.validated_fw_dir = None
        self.validated_mode = None

    def mark_flashed(self, port):
        self.flashed_port = port or None

    def invalidate_flash(self):
        self.flashed_port = None

    def can_flash(self, fw_dir, mode=MODE_FIRMWARE):
        return (bool(fw_dir) and self.validated_fw_dir == fw_dir
                and self.validated_mode == normalize_mode(mode))

    def can_start(self, fw_dir, port, mode=MODE_FIRMWARE):
        return (self.can_flash(fw_dir, mode) and bool(port)
                and self.flashed_port == port)


class QueueLogHandler(logging.Handler):
    def __init__(self, q: queue.Queue, on_line=None):
        super().__init__()
        self.q = q
        self.on_line = on_line

    def emit(self, record):
        try:
            line = self.format(record)
            if self.on_line is not None:
                self.on_line(line)
            self.q.put(line)
        except Exception:
            pass


class App(tk.Tk):
    def __init__(self, debug=False):
        self.debug = debug
        super().__init__()
        self._set_window_icon()
        # Fit within the screen (<=900px tall) so the bottom is
        # never cut off on 1080p / scaled displays; the content
        # area also scrolls as a fallback (see _build_ui).
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        self.geometry(f"{min(940, max(760, sw - 40))}x"
                      f"{min(880, max(560, sh - 90))}")
        self.minsize(760, 540)
        self.workflow = WorkflowState()
        self._i18n_widgets = []  # (widget, string key)
        self._wrap_labels = []  # (label, horizontal reserve px)
        self._busy = False
        self._ui_scale = 1.0  # replaced after settings load
        self._max_menu_label = None
        self._pre_max_geometry = None
        self.lang = "en"  # replaced after settings load
        self.log_queue: queue.Queue = queue.Queue()
        self.worker: threading.Thread | None = None
        self.stop_event = threading.Event()
        self._host = None
        self._client = None
        self._delivery_phase = "idle"
        self._delivery_completed = False
        self._delivery_carrier = None
        self._delivery_nickname = None
        self._delivery_mode = None
        self._save_after_id = None
        self._suppress_autosave = 0
        self._delivery_log = None
        self._delivery_log_lock = threading.Lock()

        handler = QueueLogHandler(
            self.log_queue, on_line=self._write_delivery_log)
        handler.setFormatter(logging.Formatter(
            "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
            datefmt="%H:%M:%S"))
        logging.getLogger().addHandler(handler)
        logging.getLogger().setLevel(logging.INFO)

        self.vars = {
            "port": tk.StringVar(),
            "prod_keys": tk.StringVar(),
            "nx1_fw": tk.StringVar(),
            "nx2_fw_dir": tk.StringVar(),
            "pc_server_dir": tk.StringVar(),
            "nickname": tk.StringVar(value="PCUpdater"),
            "channel": tk.StringVar(value="1"),
            "carrier": tk.StringVar(value=DEFAULT_CARRIER),
            "carrier_tid": tk.StringVar(
                value=carrier_field_texts(DEFAULT_CARRIER)[0]),
            "carrier_app_version": tk.StringVar(
                value=carrier_field_texts(DEFAULT_CARRIER)[1]),
            "carrier_display_version": tk.StringVar(
                value=carrier_field_texts(DEFAULT_CARRIER)[2]),
            "mode": tk.StringVar(value=MODE_FIRMWARE),
        }
        self._carrier_label = tk.StringVar()
        saved_lang = self._load_settings()
        self.vars["mode"].set(
            normalize_mode(self.vars["mode"].get()))
        self.lang = detect_language(saved=saved_lang)
        self._saved_lang = saved_lang
        self._fit_window_to_scale()
        self._system_lang_desc = system_language_info()[0]
        self._setup_style()
        self._build_ui()
        self._apply_language(self.lang, save=False)
        self.vars["nx2_fw_dir"].trace_add(
            "write", lambda *_: self._on_fw_dir_changed())
        self.vars["port"].trace_add(
            "write", lambda *_: self._on_port_changed())
        self.vars["nickname"].trace_add(
            "write", lambda *_: self._render_guide())
        self.vars["carrier"].trace_add(
            "write", lambda *_: self._render_guide())
        self.vars["mode"].trace_add(
            "write", lambda *_: self._on_mode_changed())
        # Persist EVERY field change (debounced), not only on
        # verify/flash/delivery: picking paths then closing the
        # app used to lose them.
        for var in self.vars.values():
            var.trace_add(
                "write", lambda *_: self._schedule_save_settings())
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self._refresh_gating()
        write_debug_log(
            f"language: system={self._system_lang_desc} "
            f"saved={self._saved_lang or '-'} chosen={self.lang}",
            self.debug)
        write_debug_log(
            f"icon: {getattr(self, '_icon_status', '?')}",
            self.debug)
        self.rescan_ports()
        self.after(100, self._drain_log)
        self.after(200, self._check_dependencies_at_startup)

    def _set_window_icon(self):
        """Window/taskbar icon, frozen-aware via resource_path.

        Order matters on Windows Tk: iconphoto() AFTER
        iconbitmap() overrides the .ico icon (and a raw 512px
        PNG can render as a blank/default mark), which made
        the window icon "disappear".  So: iconphoto first with
        a 64px subsample, then iconbitmap(.ico) last so the
        multi-size ICO wins on Windows.  Every step's result
        is kept in self._icon_status and written to the debug log
        (--debug only) -- never shown in the GUI log pane.
        """
        self._icon_image = None
        status = []
        png = resource_path("icon.png")
        if png.is_file():
            try:
                img = tk.PhotoImage(file=str(png))
                # 512px -> 64px; keep a reference or Tk drops it.
                self._icon_image = img.subsample(8, 8) \
                    if img.width() >= 256 else img
                self.iconphoto(True, self._icon_image)
                status.append(f"iconphoto OK ({png})")
            except Exception as e:
                self._icon_image = None
                status.append(f"iconphoto NG ({png}): {e}")
        else:
            status.append(f"iconphoto NG: {png} not found")
        ico = resource_path("icon.ico")
        if sys.platform == "win32":
            if ico.is_file():
                try:
                    self.iconbitmap(default=str(ico))
                    status.append(f"iconbitmap OK ({ico})")
                except Exception as e:
                    try:
                        self.iconbitmap(str(ico))
                        status.append(
                            f"iconbitmap OK no-default ({ico})")
                    except Exception as e2:
                        status.append(
                            f"iconbitmap NG ({ico}): {e} / {e2}")
            else:
                status.append(f"iconbitmap NG: {ico} not found")
        self._icon_status = "; ".join(status)
        # Match Tk scaling to the display DPI (paired with
        # enable_dpi_awareness) so point sizes render crisply.
        try:
            dpi = self.winfo_fpixels("1i")
            if dpi > 0:
                self.tk.call("tk", "scaling", dpi / 72.0)
        except Exception:
            pass

    def _check_dependencies_at_startup(self):
        missing = missing_dependencies()
        if not missing:
            return
        msg = dependency_error_message(missing, self.lang)
        self.log(self.t("deps_missing_log", pkgs=", ".join(missing)))
        self.log(msg)
        self._dialog("showerror", self.t("deps_missing_title"), msg)

    # ---------- settings (paths only, no secrets) ----------
    def _load_settings(self):
        data, source = load_settings_data()
        if not data:
            return None
        for key, var in self.vars.items():
            if key in data and isinstance(data[key], str):
                var.set(data[key])
        # Migrate a legacy (next-to-exe / app dir) file into
        # AppData so rebuilds no longer wipe it.
        if source is not None and source != SETTINGS_PATH:
            save_settings_data(data, candidates=[SETTINGS_PATH])
            write_debug_log(
                f"settings migrated {source} -> {SETTINGS_PATH}",
                getattr(self, "debug", False))
        self._ui_scale = normalize_ui_scale(data.get("ui_scale"))
        lang = data.get("language")
        return lang if lang in LANGUAGES else None

    def _save_settings(self):
        if self._save_after_id is not None:
            try:
                self.after_cancel(self._save_after_id)
            except Exception:
                pass
            self._save_after_id = None
        data = {k: v.get() for k, v in self.vars.items()}
        data["language"] = self.lang
        data["ui_scale"] = self._ui_scale
        saved = save_settings_data(data)
        if saved is None:
            write_debug_log("settings save FAILED (all candidates)",
                            getattr(self, "debug", False))
        return saved

    def _schedule_save_settings(self):
        """Debounced autosave on any field change."""
        if getattr(self, "_suppress_autosave", 0):
            return
        if self._save_after_id is not None:
            try:
                self.after_cancel(self._save_after_id)
            except Exception:
                pass
        self._save_after_id = self.after(
            400, self._save_settings)

    def _on_close(self):
        self._save_settings()
        self._close_delivery_log()
        self.destroy()

    # ---------- display zoom / maximize ----------
    def _fs(self, base) -> int:
        """Font size at the current display zoom."""
        return scaled_font_size(base, self._ui_scale)

    def _sp(self, px) -> int:
        """Padding/size in px at the current display zoom."""
        return max(1, round(px * self._ui_scale))

    def _fit_window_to_scale(self):
        """minsize + initial geometry for the current zoom.

        Capped to the screen so 150%/200% on a small display
        still fits (the content area scrolls as a fallback).
        """
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        scale = self._ui_scale
        self.minsize(min(round(760 * scale), max(760, sw - 40)),
                     min(round(540 * scale), max(540, sh - 90)))
        self.geometry(
            f"{min(round(940 * scale), max(760, sw - 40))}x"
            f"{min(round(880 * scale), max(560, sh - 90))}")

    def _apply_ui_scale(self, scale, save=True):
        scale = normalize_ui_scale(scale)
        old = self._ui_scale
        self._ui_scale = scale
        if hasattr(self, "_scale_var"):
            self._scale_var.set(scale)
        self._setup_style()
        if hasattr(self, "log_text"):
            self.log_text.config(
                font=log_font_for(self.lang,
                                  tkfont.families(self), scale))
        if hasattr(self, "_menubar"):
            self._style_menus()
        if hasattr(self, "note_text"):
            self._render_note()
        # Grow/shrink the window with the zoom (unless maximized)
        # so bigger text is not squeezed into the same box.
        if scale != old and not self._is_maximized():
            try:
                sw = self.winfo_screenwidth()
                sh = self.winfo_screenheight()
                w = min(round(self.winfo_width() * scale / old),
                        max(760, sw - 40))
                h = min(round(self.winfo_height() * scale / old),
                        max(560, sh - 90))
                self.minsize(
                    min(round(760 * scale), max(760, sw - 40)),
                    min(round(540 * scale), max(540, sh - 90)))
                self.geometry(f"{w}x{h}")
            except Exception:
                pass
        self.after_idle(self._update_wraplengths)
        self.after_idle(self._fit_note_height)
        if save:
            self._save_settings()

    def _zoom_step(self, step):
        self._apply_ui_scale(next_ui_scale(self._ui_scale, step))
        return "break"

    def _is_maximized(self) -> bool:
        if getattr(self, "_pre_max_geometry", None):
            return True
        try:
            if self.state() == "zoomed":
                return True
        except Exception:
            pass
        for attr in ("-zoomed", "-fullscreen"):
            try:
                if self.attributes(attr):
                    return True
            except Exception:
                pass
        return False

    def _toggle_maximize(self, _event=None):
        """Maximize/restore toggle (View menu, F11)."""
        if self._is_maximized():
            try:
                self.state("normal")
            except Exception:
                pass
            for attr in ("-zoomed", "-fullscreen"):
                try:
                    self.attributes(attr, False)
                except Exception:
                    pass
            if self._pre_max_geometry:
                # Geometry fallback was used; restore by hand.
                self.geometry(self._pre_max_geometry)
                self._pre_max_geometry = None
        elif sys.platform == "win32":
            self.state("zoomed")  # Windows maximize
        else:
            # X11/macOS: -zoomed needs a window manager; without
            # one it silently does nothing, so fall back to
            # filling the screen and remember the old geometry.
            zoomed = False
            try:
                self.attributes("-zoomed", True)
                zoomed = bool(self.attributes("-zoomed"))
            except Exception:
                pass
            if not zoomed:
                self._pre_max_geometry = self.geometry()
                sw = self.winfo_screenwidth()
                sh = self.winfo_screenheight()
                self.geometry(f"{sw}x{sh}+0+0")
        self.after_idle(self._sync_maximize_menu)
        return "break"

    def _sync_maximize_menu(self):
        if not hasattr(self, "_view_menu"):
            return
        label = self.t("menu_restore" if self._is_maximized()
                       else "menu_maximize")
        if label == self._max_menu_label:
            return
        self._max_menu_label = label
        try:
            self._view_menu.entryconfig(0, label=label)
        except Exception:
            pass

    def _style_menus(self):
        menu_font = (self._font_family, self._fs(10))
        for menu in (self._menubar, self._lang_menu,
                     getattr(self, "_view_menu", None),
                     getattr(self, "_zoom_menu", None)):
            if menu is None:
                continue
            try:
                menu.config(font=menu_font)
            except Exception:
                pass

    # ---------- style / language / gating ----------
    def _setup_style(self):
        """Windows 11-ish look within tkinter/ttk limits.

        ttk has no true rounded corners or acrylic; we approximate
        with clam theme, a readable UI font (Yu Gothic UI /
        Meiryo UI for Japanese, Segoe UI for English), flat
        light surfaces, generous
        padding, and a Windows accent-blue primary button.
        """
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except Exception:
            pass
        bg, card, border = "#f3f3f3", "#ffffff", "#e0e0e0"
        text, muted, accent = "#1b1b1b", "#5d5d5d", "#0067c0"
        self.configure(bg=bg)
        family = font_family_for(self.lang,
                                 tkfont.families(self))
        self._font_family = family
        font = (family, self._fs(10))
        style.configure(".", font=font, background=bg,
                        foreground=text)
        style.configure("TFrame", background=bg)
        style.configure("Card.TLabelframe", background=card,
                        bordercolor=border, relief="solid",
                        borderwidth=1)
        style.configure("Card.TLabelframe.Label", background=card,
                        font=(family, self._fs(10), "bold"))
        style.configure("Card.TFrame", background=card)
        style.configure("Card.TLabel", background=card)
        style.configure("Muted.TLabel", background=card,
                        foreground=muted, font=(family, self._fs(9)))
        style.configure("Notice.TLabel", background=card,
                        foreground=accent, font=(family, self._fs(9), "bold"))
        style.configure("Title.TLabel", background=bg,
                        font=(family, self._fs(17), "bold"))
        style.configure("Subtitle.TLabel", background=bg,
                        foreground=muted, font=(family, self._fs(10)))
        style.configure("Step.TLabel", background=bg,
                        foreground=muted, font=(family, self._fs(10), "bold"))
        style.configure("TButton", padding=(self._sp(10), self._sp(4)),
                        background="#fbfbfb", bordercolor=border)
        style.map("TButton",
                  background=[("active", "#f0f0f0"),
                              ("disabled", "#f3f3f3")],
                  foreground=[("disabled", "#a0a0a0")])
        style.configure("Accent.TButton", background=accent,
                        foreground="#ffffff", bordercolor=accent,
                        font=(family, self._fs(10), "bold"))
        # Disabled first: clam on Windows otherwise keeps the
        # accent-blue background for a disabled accent button.
        style.map("Accent.TButton",
                  background=[("disabled", "#e5e5e5"),
                              ("active", "#005a9e")],
                  foreground=[("disabled", "#a0a0a0")],
                  bordercolor=[("disabled", border)])
        # Belt and braces: _refresh_gating swaps to this plainly
        # grey style while delivery is gated off, so the disabled
        # look does not depend on theme state mapping at all.
        style.configure("AccentDisabled.TButton",
                        background="#e5e5e5", foreground="#a0a0a0",
                        bordercolor=border,
                        font=(family, self._fs(10), "bold"))
        style.map("AccentDisabled.TButton",
                  background=[("disabled", "#e5e5e5"),
                              ("active", "#e5e5e5")],
                  foreground=[("disabled", "#a0a0a0")])
        style.configure("TEntry", font=font,
                        fieldbackground="#ffffff",
                        bordercolor=border, padding=self._sp(3))
        style.configure("TCombobox", font=font,
                        fieldbackground="#ffffff",
                        bordercolor=border, padding=self._sp(3))
        style.configure("Horizontal.TProgressbar",
                        background=accent, troughcolor="#e6e6e6",
                        bordercolor=border,
                        thickness=self._sp(14))
        style.configure("TScrollbar", arrowsize=self._sp(14),
                        width=self._sp(14))
        for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont",
                     "TkHeadingFont"):
            try:
                tkfont.nametofont(name).configure(
                    family=family, size=self._fs(10))
            except Exception:
                pass
        self._colors = {"card": card, "text": text,
                        "ok": "#107c10", "ng": "#b26a00"}

    def t(self, key, **fmt):
        return tr(self.lang, key, **fmt)

    def _reg(self, widget, key):
        self._i18n_widgets.append((widget, key))
        return widget

    def _update_wraplengths(self, width=None):
        if width is None:
            width = self.winfo_width()
        if width <= 1:
            return
        for label, reserve in self._wrap_labels:
            label.config(wraplength=max(
                200, width - round(reserve * self._ui_scale)))

    def _on_window_configure(self, event):
        if event.widget is self:
            self._update_wraplengths(event.width)
            self._sync_maximize_menu()

    def _apply_language(self, lang, save=True):
        self.lang = lang
        self.title(self.t("title"))
        # Fonts follow the language (Yu Gothic UI <-> Segoe UI).
        self._setup_style()
        if hasattr(self, "log_text"):
            self.log_text.config(
                font=log_font_for(lang, tkfont.families(self),
                                  self._ui_scale))
        if hasattr(self, "_menubar"):
            self._style_menus()
        for widget, key in self._i18n_widgets:
            try:
                widget.config(text=self.t(key))
            except Exception:
                pass
        if hasattr(self, "note_text"):
            self._render_note()
        if hasattr(self, "port_note"):
            self._render_port_note()
        self._render_carrier()
        self._render_guide()
        if hasattr(self, "_lang_menu"):
            relabel_first_cascade(self._menubar,
                                  self.t("menu_language"))
            relabel_cascade_at(self._menubar, 1,
                               self.t("menu_view"))
            self._lang_var.set(lang)
        if hasattr(self, "_view_menu"):
            try:
                self._view_menu.entryconfig(
                    2, label=self.t("menu_zoom"))
            except Exception:
                pass
            self._max_menu_label = None
            self._sync_maximize_menu()
        self._refresh_gating()
        if save:
            self._save_settings()

    def _render_note(self):
        """PC_SERVER note with clickable AIO name."""
        text = self.t("note_pc_server")
        w = self.note_text
        w.config(state="normal",
                 font=(self._font_family, self._fs(10), "bold"))
        w.delete("1.0", "end")
        idx = text.find(AIO_LINK_TEXT)
        if idx < 0:
            w.insert("1.0", text)
        else:
            w.insert("1.0", text[:idx])
            w.insert("end", AIO_LINK_TEXT, "aio_link")
            w.insert("end", text[idx + len(AIO_LINK_TEXT):])
        w.config(state="disabled")
        self.after_idle(self._fit_note_height)

    def _fit_note_height(self):
        if not hasattr(self, "note_text"):
            return
        try:
            lines = self.note_text.count(
                "1.0", "end", "displaylines")[0]
            self.note_text.config(height=max(2, lines))
        except Exception:
            pass

    def _refresh_gating(self):
        if not hasattr(self, "btn_flash"):
            return
        fw_dir = self.vars["nx2_fw_dir"].get().strip()
        port = self.vars["port"].get().strip()
        mode = normalize_mode(self.vars["mode"].get())
        can_flash = self.workflow.can_flash(fw_dir, mode)
        can_start = self.workflow.can_start(fw_dir, port, mode)
        busy = self._busy or bool(
            self.worker and self.worker.is_alive())
        self.btn_flash.config(
            state="normal" if can_flash and not busy else "disabled")
        start_enabled = can_start and not busy
        self.btn_start.config(
            state="normal" if start_enabled else "disabled",
            style="Accent.TButton" if start_enabled
            else "AccentDisabled.TButton")
        self.status_fw.config(
            text=self.t("status_fw_ok" if can_flash
                        else "status_fw_ng"),
            foreground=self._colors["ok" if can_flash else "ng"])
        flash_ok = bool(port) and self.workflow.flashed_port == port
        self.status_flash.config(
            text=self.t("status_flash_ok" if flash_ok
                        else "status_flash_ng"),
            foreground=self._colors["ok" if flash_ok else "ng"])

    def _on_fw_dir_changed(self):
        if self.workflow.validated_fw_dir != \
                self.vars["nx2_fw_dir"].get().strip():
            self.workflow.invalidate_validation()
        self._refresh_gating()

    def _on_mode_changed(self):
        # Legacy settings mode values normalize to firmware.
        if self.vars["mode"].get() != MODE_FIRMWARE:
            self.vars["mode"].set(MODE_FIRMWARE)
        self._refresh_gating()

    def _on_port_changed(self):
        if self.workflow.flashed_port != \
                self.vars["port"].get().strip():
            self.workflow.invalidate_flash()
        self._refresh_gating()

    # ---------- UI ----------
    def _build_ui(self):
        # Menu bar: Language / 言語 switch (applies immediately).
        self._menubar = tk.Menu(self, tearoff=0)
        self._lang_menu = tk.Menu(self._menubar, tearoff=0)
        self._lang_var = tk.StringVar(value=self.lang)
        self._lang_menu.add_radiobutton(
            label="日本語", value="ja", variable=self._lang_var,
            command=lambda: self._apply_language("ja"))
        self._lang_menu.add_radiobutton(
            label="English", value="en", variable=self._lang_var,
            command=lambda: self._apply_language("en"))
        self._lang_menu.add_radiobutton(
            label="Español", value="es", variable=self._lang_var,
            command=lambda: self._apply_language("es"))
        self._lang_menu.add_radiobutton(
            label="中文（简体）", value="zh", variable=self._lang_var,
            command=lambda: self._apply_language("zh"))
        self._lang_menu.add_radiobutton(
            label="Português (Brasil)", value="pt",
            variable=self._lang_var,
            command=lambda: self._apply_language("pt"))
        self._lang_menu.add_radiobutton(
            label="한국어", value="ko", variable=self._lang_var,
            command=lambda: self._apply_language("ko"))
        self._menubar.add_cascade(label=self.t("menu_language"),
                                  menu=self._lang_menu)
        # View menu: maximize/restore + display zoom.
        self._view_menu = tk.Menu(self._menubar, tearoff=0)
        self._view_menu.add_command(
            label=self.t("menu_maximize"), accelerator="F11",
            command=self._toggle_maximize)
        self._view_menu.add_separator()
        self._zoom_menu = tk.Menu(self._view_menu, tearoff=0)
        self._scale_var = tk.DoubleVar(value=self._ui_scale)
        for scale in UI_SCALES:
            accel = "Ctrl+0" if scale == 1.0 else ""
            self._zoom_menu.add_radiobutton(
                label=f"{round(scale * 100)}%", value=scale,
                variable=self._scale_var, accelerator=accel,
                command=lambda s=scale: self._apply_ui_scale(s))
        self._view_menu.add_cascade(label=self.t("menu_zoom"),
                                    menu=self._zoom_menu)
        self._menubar.add_cascade(label=self.t("menu_view"),
                                  menu=self._view_menu)
        self.config(menu=self._menubar)
        self._style_menus()
        self.bind_all("<F11>", self._toggle_maximize)
        for seq in ("<Control-plus>", "<Control-equal>",
                    "<Control-KP_Add>"):
            self.bind_all(seq, lambda _e: self._zoom_step(1))
        for seq in ("<Control-minus>", "<Control-KP_Subtract>"):
            self.bind_all(seq, lambda _e: self._zoom_step(-1))
        for seq in ("<Control-0>", "<Control-KP_0>"):
            self.bind_all(
                seq, lambda _e: (self._apply_ui_scale(1.0),
                                 "break")[1])

        # Scrollable content area (canvas + scrollbar + mousewheel)
        # as a fallback for small / heavily scaled displays; the
        # compact layout below fits Actions without scrolling at
        # 1080p, so scrolling is rarely needed.
        canvas = tk.Canvas(self, highlightthickness=0,
                           bg="#f3f3f3")
        vsb = ttk.Scrollbar(self, orient="vertical",
                            command=canvas.yview)
        canvas.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        root = ttk.Frame(canvas, padding=10)
        win = canvas.create_window((0, 0), window=root,
                                   anchor="nw")
        root.columnconfigure(0, weight=1)
        # Log card row absorbs extra height when the window is
        # maximized / enlarged, instead of leaving dead space
        # under the content.
        root.rowconfigure(6, weight=1)
        self._scroll_canvas = canvas

        def _sync_scroll(_event=None):
            canvas.configure(scrollregion=canvas.bbox("all"))
            height = max(root.winfo_reqheight(),
                         canvas.winfo_height())
            if canvas.itemcget(win, "height") != str(height):
                canvas.itemconfigure(win, height=height)
            canvas.itemconfigure(win, width=canvas.winfo_width())
        root.bind("<Configure>", _sync_scroll)
        canvas.bind("<Configure>", _sync_scroll)

        def _on_wheel(event):
            # Let the log pane scroll itself; elsewhere scroll
            # the whole content.
            if event.widget is getattr(self, "log_text", None):
                return
            delta = -1 if event.delta > 0 else 1
            canvas.yview_scroll(delta, "units")
        self.bind_all("<MouseWheel>", _on_wheel)
        self.bind_all("<Button-4>",
                      lambda e: _on_wheel(type("E", (), {
                          "delta": 1, "widget": e.widget})()))
        self.bind_all("<Button-5>",
                      lambda e: _on_wheel(type("E", (), {
                          "delta": -1, "widget": e.widget})()))

        header = ttk.Frame(root)
        header.grid(row=0, column=0, sticky="ew")
        self._reg(ttk.Label(header, style="Title.TLabel"),
                  "title").pack(side="left")
        steps = ttk.Frame(header)
        steps.pack(side="right")
        for key in ("step1", "step2", "step3"):
            self._reg(ttk.Label(steps, style="Step.TLabel"),
                      key).pack(side="left", padx=(0, 14))
        subtitle = self._reg(ttk.Label(root, style="Subtitle.TLabel"),
                             "subtitle")
        subtitle.grid(row=1, column=0, sticky="ew", pady=(1, 6))
        self._wrap_labels.append((subtitle, 40))

        def card(row, key):
            frame = ttk.LabelFrame(root, style="Card.TLabelframe",
                                   padding=8)
            frame.grid(row=row, column=0, sticky="ew", pady=(0, 6))
            frame.columnconfigure(1, weight=1)
            self._reg(frame, key)
            return frame

        pad = {"padx": 5, "pady": 2}
        # Device card: port + note on one compact row pair
        dev = card(2, "card_device")
        self._reg(ttk.Label(dev, style="Card.TLabel"), "port").grid(
            row=0, column=0, sticky="w", **pad)
        self.port_combo = ttk.Combobox(
            dev, textvariable=self.vars["port"], state="readonly",
            width=14)
        self.port_combo.grid(row=0, column=1, sticky="w", **pad)
        self._reg(ttk.Button(dev, command=self.rescan_ports),
                  "rescan").grid(row=0, column=2, **pad)
        self.port_note = ttk.Label(dev, text="",
                                   style="Muted.TLabel")
        self._wrap_labels.append((self.port_note, 260))
        self.port_note.grid(row=0, column=3, sticky="w", **pad)
        dev.columnconfigure(3, weight=1)

        # Files card
        files = card(3, "card_files")
        pickers = [("prod_keys", "file"), ("nx1_fw", "dir"),
                   ("nx2_fw_dir", "dir"), ("pc_server_dir", "dir")]
        for row, (key, kind) in enumerate(pickers):
            self._reg(ttk.Label(files, style="Card.TLabel"),
                      key).grid(row=row, column=0, sticky="w", **pad)
            ttk.Entry(files, textvariable=self.vars[key]).grid(
                row=row, column=1, columnspan=3, sticky="ew", **pad)
            self._reg(ttk.Button(
                files,
                command=lambda k=key, kd=kind: self._pick(k, kd)),
                "browse").grid(row=row, column=4, **pad)
        # Note as a read-only Text so the AIO name can be a
        # clickable link; wraps at full card width.
        self.note_text = tk.Text(
            files, height=3, wrap="word", borderwidth=0,
            highlightthickness=0, background="#ffffff",
            foreground="#0b5cad", font=(self._font_family, self._fs(10), "bold"),
            cursor="arrow", padx=0, pady=0)
        self.note_text.grid(row=4, column=0, columnspan=5,
                            sticky="ew", **pad)
        self.note_text.tag_configure(
            "aio_link", foreground="#0b5cad", underline=True)
        self.note_text.tag_bind(
            "aio_link", "<Button-1>",
            lambda _e: webbrowser.open(AIO_DOWNLOAD_URL))
        self.note_text.tag_bind(
            "aio_link", "<Enter>",
            lambda _e: self.note_text.config(cursor="hand2"))
        self.note_text.tag_bind(
            "aio_link", "<Leave>",
            lambda _e: self.note_text.config(cursor="arrow"))
        self.note_text.bind(
            "<Configure>", lambda _e: self._fit_note_height())
        self._render_note()
        # Nickname + channel share one row (two-column compact)
        self._reg(ttk.Label(files, style="Card.TLabel"),
                  "nickname").grid(row=5, column=0, sticky="w", **pad)
        ttk.Entry(files, textvariable=self.vars["nickname"]).grid(
            row=5, column=1, sticky="ew", **pad)
        self._reg(ttk.Label(files, style="Card.TLabel"),
                  "channel").grid(row=5, column=2, sticky="w", **pad)
        ttk.Combobox(files, textvariable=self.vars["channel"],
                     values=["1", "6", "11"], width=6,
                     state="readonly").grid(
            row=5, column=3, sticky="w", **pad)
        self._reg(ttk.Label(files, style="Card.TLabel"),
                  "carrier").grid(row=6, column=0, sticky="w", **pad)
        self.carrier_combo = ttk.Combobox(
            files, textvariable=self._carrier_label, state="readonly")
        self.carrier_combo.grid(row=6, column=1, columnspan=3,
                                sticky="ew", **pad)
        self.carrier_combo.bind(
            "<<ComboboxSelected>>", self._on_carrier_selected)
        carrier_fields = ttk.Frame(files, style="Card.TFrame")
        carrier_fields.grid(row=7, column=1, columnspan=4,
                            sticky="ew", **pad)
        for col, (label_key, var_key, width) in enumerate([
                ("carrier_tid", "carrier_tid", 20),
                ("carrier_app_version", "carrier_app_version", 10),
                ("carrier_display_version",
                 "carrier_display_version", 10)]):
            self._reg(ttk.Label(carrier_fields, style="Card.TLabel"),
                      label_key).grid(row=0, column=col * 2,
                                      sticky="w", padx=(0, 3))
            ttk.Entry(carrier_fields, textvariable=self.vars[var_key],
                      width=width).grid(row=0, column=col * 2 + 1,
                                        sticky="w", padx=(0, 10))
        self.carrier_note = ttk.Label(files, style="Muted.TLabel")
        self._wrap_labels.append((self.carrier_note, 230))
        self.carrier_note.grid(row=8, column=1, columnspan=4,
                               sticky="ew", **pad)
        # Actions card: buttons, both statuses side by side,
        # progress bar + label on one row.
        act = card(4, "card_actions")
        act.columnconfigure(0, weight=1)
        act.columnconfigure(1, weight=1)
        btns = ttk.Frame(act, style="Card.TFrame")
        btns.grid(row=0, column=0, columnspan=3, sticky="w", **pad)
        self.btn_validate = self._reg(
            ttk.Button(btns, command=self.on_validate), "validate")
        self.btn_validate.pack(side="left", padx=(0, 6))
        self.btn_flash = self._reg(
            ttk.Button(btns, command=self.on_flash), "flash")
        self.btn_flash.pack(side="left", padx=(0, 6))
        self.btn_start = self._reg(
            ttk.Button(btns, style="Accent.TButton",
                       command=self.on_start_delivery), "start")
        self.btn_start.pack(side="left", padx=(0, 6))
        self.btn_stop = self._reg(
            ttk.Button(btns, command=self.on_stop,
                       state="disabled"), "stop")
        self.btn_stop.pack(side="left")
        # Statuses stacked full-width: side-by-side columns
        # wrapped awkwardly (orphan fragments) at normal widths.
        self.status_fw = ttk.Label(act, style="Card.TLabel",
                                   justify="left")
        self._wrap_labels.append((self.status_fw, 48))
        self.status_fw.grid(row=1, column=0, columnspan=3,
                            sticky="ew", **pad)
        self.status_flash = ttk.Label(act, style="Card.TLabel",
                                      justify="left")
        self._wrap_labels.append((self.status_flash, 48))
        self.status_flash.grid(row=2, column=0, columnspan=3,
                               sticky="ew", **pad)
        self.progress = ttk.Progressbar(act, maximum=100)
        self.progress.grid(row=3, column=0, columnspan=2,
                           sticky="ew", **pad)
        self.progress_label = ttk.Label(act, text="",
                                        style="Muted.TLabel")
        self.progress_label.grid(row=3, column=2, sticky="w", **pad)

        # Guidance card: collapsible steps (status always shown).
        guide = card(5, "card_guide")
        guide.columnconfigure(0, weight=1)
        self.guide_status = ttk.Label(guide, style="Card.TLabel")
        self._wrap_labels.append((self.guide_status, 160))
        self.guide_status.grid(row=0, column=0, columnspan=2,
                               sticky="w", **pad)
        self._guide_open = tk.BooleanVar(value=True)
        self.guide_toggle = ttk.Button(
            guide, width=4, command=self._toggle_guide)
        self.guide_toggle.grid(row=0, column=2, sticky="e", **pad)
        self.guide_steps = ttk.Label(guide, style="Card.TLabel",
                                     justify="left")
        self._wrap_labels.append((self.guide_steps, 80))
        self.guide_steps.grid(row=1, column=0, columnspan=3,
                              sticky="w", **pad)
        self._sync_guide_toggle()

        # Log card: compact height, still readable / scrollable.
        # Stretches with the window (root row 6 has weight).
        log_card = card(6, "card_log")
        log_card.grid_configure(sticky="nsew")
        log_card.rowconfigure(0, weight=1)
        log_card.columnconfigure(0, weight=1)
        self.log_text = tk.Text(
            log_card, height=6, state="disabled", wrap="word",
            font=log_font_for(self.lang, tkfont.families(self),
                              self._ui_scale),
            bg="#ffffff", fg="#1b1b1b",
            relief="flat", borderwidth=0)
        self.log_text.grid(row=0, column=0, columnspan=3,
                           sticky="nsew", **pad)
        self.bind("<Configure>", self._on_window_configure)
        self.after_idle(self._update_wraplengths)

    def _toggle_guide(self):
        self._guide_open.set(not self._guide_open.get())
        self._sync_guide_toggle()

    def _sync_guide_toggle(self):
        if not hasattr(self, "guide_steps"):
            return
        if self._guide_open.get():
            self.guide_steps.grid()
            self.guide_toggle.config(text="▲")
        else:
            self.guide_steps.grid_remove()
            self.guide_toggle.config(text="▼")


    # ---------- Switch 2 guidance panel ----------
    def _render_guide(self):
        """Persistent steps panel (carrier/nickname dynamic)."""
        if not hasattr(self, "guide_steps"):
            return
        carrier_key = self._delivery_carrier or \
            self.vars["carrier"].get()
        if carrier_key not in CARRIERS:
            carrier_key = DEFAULT_CARRIER
        nickname = self._delivery_nickname or \
            self.vars["nickname"].get().strip() or "PCUpdater"
        mode = self._delivery_mode or \
            normalize_mode(self.vars["mode"].get())
        self.guide_steps.config(text=format_guide_steps(
            self.t("carrier_" + carrier_key), nickname, self.lang,
            mode=mode))
        phase = self._delivery_phase
        self.guide_status.config(
            text=self.t("guide_status_" + phase),
            foreground=self._colors[
                "ok" if phase in ("joined", "transferring", "finalizing",
                              "done")
                else "ng" if phase == "waiting" else "text"])

    def _set_delivery_phase(self, phase):
        if phase != self._delivery_phase:
            self._delivery_phase = phase
            self._render_guide()

    # ---------- carrier selection ----------
    def _render_carrier(self):
        """Dropdown labels + note in the current language."""
        if not hasattr(self, "carrier_combo"):
            return
        key = self.vars["carrier"].get()
        if key not in CARRIERS:
            key = DEFAULT_CARRIER
            self.vars["carrier"].set(key)
        self.carrier_combo["values"] = [
            self.t("carrier_" + k) for k in CARRIER_KEYS]
        self._carrier_label.set(self.t("carrier_" + key))
        if key == "custom":
            note = self.t("carrier_note_custom")
        elif CARRIERS[key]["confirmed"]:
            note = self.t("carrier_note_confirmed")
        else:
            note = self.t("carrier_note_unconfirmed",
                          source=CARRIER_SOURCES.get(key, "-"))
        self.carrier_note.config(text=note)

    def _on_carrier_selected(self, _event=None):
        idx = self.carrier_combo.current()
        if idx < 0:
            return
        key = CARRIER_KEYS[idx]
        self.vars["carrier"].set(key)
        if key != "custom":
            tid, app_ver, display = carrier_field_texts(key)
            self.vars["carrier_tid"].set(tid)
            self.vars["carrier_app_version"].set(app_ver)
            self.vars["carrier_display_version"].set(display)
        self._render_carrier()
        self._save_settings()

    # ---------- dialogs (always above the app window) ----------
    def _raise_app(self):
        """Bring the app to front so its popups open on top of it."""
        try:
            self.deiconify()
            self.lift()
            self.attributes("-topmost", True)
            self.focus_force()
            self.update_idletasks()
        except Exception:
            pass

    def _release_topmost(self):
        try:
            self.attributes("-topmost", False)
        except Exception:
            pass

    def _dialog(self, kind, title, message):
        """messagebox parented to the app: modal, centered over it
        (native dialog), and raised above it via brief -topmost."""
        self._raise_app()
        try:
            return getattr(messagebox, kind)(title, message,
                                             parent=self)
        finally:
            self._release_topmost()
            self.lift()

    def _pick(self, key, kind):
        self._raise_app()
        try:
            return self._pick_inner(key, kind)
        finally:
            self._release_topmost()
            self.lift()

    def _pick_inner(self, key, kind):
        if kind == "file":
            path = filedialog.askopenfilename(
                parent=self,
                title=self.t("pick_prod_keys"),
                filetypes=[("prod.keys", "prod.keys"),
                           (self.t("all_files"), "*.*")])
        else:
            path = filedialog.askdirectory(
                parent=self,
                title=self.t("pick_folder"))
        if path:
            self.vars[key].set(path)
            self._save_settings()

    def _write_delivery_log(self, line: str):
        with self._delivery_log_lock:
            log_file = self._delivery_log
        if log_file is not None:
            log_file.write(line)

    def log(self, msg: str):
        # Tee to the per-delivery log file (when a delivery is
        # running) at enqueue time, so lines are on disk even
        # if the UI drain has not run yet / the app dies.
        self._write_delivery_log(msg)
        self.log_queue.put(msg)

    def _start_delivery_log(self):
        """Create delivery-YYYYMMDD-HHMMSS.log; never blocks.

        A failure only logs a warning -- delivery proceeds
        without a file rather than not at all.
        """
        self._close_delivery_log()
        try:
            log_file = create_delivery_log()
        except Exception as e:
            self.log(self.t("delivery_log_failed", e=e))
            return
        with self._delivery_log_lock:
            self._delivery_log = log_file
        self.log(self.t("delivery_log_file", path=log_file.path))

    def _close_delivery_log(self):
        with self._delivery_log_lock:
            log_file, self._delivery_log = self._delivery_log, None
        if log_file is not None:
            log_file.close()

    # ---------- progress bar (verify / flash / delivery) ----------
    def _set_progress(self, pct, text):
        """Determinate bar at pct% with a status label (UI thread)."""
        self.progress.stop()
        self.progress.config(mode="determinate")
        self.progress["value"] = max(0, min(100, pct))
        self.progress_label.config(text=text)

    def _progress_indeterminate(self, text):
        """Animated bar while % is briefly unknown (UI thread)."""
        self.progress.config(mode="indeterminate")
        self.progress.start(12)
        self.progress_label.config(text=text)

    def _progress_reset(self, text=""):
        self.progress.stop()
        self.progress.config(mode="determinate")
        self.progress["value"] = 0
        self.progress_label.config(text=text)

    def _verify_progress_cb(self):
        """Catalog-hash callback (worker thread) -> progress bar.

        Throttled to whole-% changes so the UI queue is not flooded
        by per-chunk callbacks on a ~771 MiB folder.
        """
        last = [-1]

        def cb(done_bytes, total_bytes, done_files, total_files):
            pct = (round(done_bytes * 100 / total_bytes)
                   if total_bytes else 100)
            if pct == last[0]:
                return
            last[0] = pct
            self.after(0, self._set_progress, pct,
                       self.t("verifying_pct", pct=pct,
                              done=done_files, total=total_files))
        return cb

    def _drain_log(self):
        try:
            while True:
                line = self.log_queue.get_nowait()
                self._set_delivery_phase(detect_delivery_phase(
                    line, self._delivery_phase))
                if "nim transfer complete" in line:
                    # 100% transferred, console finalizing in
                    # the group: show waiting, do not finish.
                    self._set_progress(
                        100, self.t("delivery_finalizing"))
                if "nim delivery complete" in line:
                    self._delivery_completed = True
                    self._set_progress(
                        100, self.t("delivery_done"))
                m = PROGRESS_RE.search(line)
                if m:
                    pct = max(0, min(100, int(m.group(1))))
                    self.progress.stop()
                    self.progress.config(mode="determinate")
                    self.progress["value"] = pct
                    self.progress_label.config(text=self.t(
                        "delivering_rate", pct=pct,
                        mib=format_mib(int(m.group(2))),
                        rate=m.group(4), eta=int(m.group(5)) // 60))
                self.log_text.config(state="normal")
                self.log_text.insert("end", line + "\n")
                self.log_text.see("end")
                self.log_text.config(state="disabled")
        except queue.Empty:
            pass
        self.after(100, self._drain_log)

    # ---------- port scan ----------
    def rescan_ports(self):
        try:
            self._port_result = scan_ports()
            self._port_error = None
        except Exception as e:
            self._port_result = None
            self._port_error = e
            self._render_port_note()
            return
        result = self._port_result
        devices = [p.device for p in result.candidates]
        self.port_combo["values"] = devices
        self._suppress_autosave += 1
        try:
            if result.selected:
                self.vars["port"].set(result.selected)
            elif len(devices) > 1 and \
                    self.vars["port"].get() not in devices:
                self.vars["port"].set(devices[0])
            elif not devices:
                self.vars["port"].set("")
        finally:
            self._suppress_autosave -= 1
        if self.vars["port"].get():
            self._schedule_save_settings()
        self._render_port_note()
        write_debug_log(
            f"port scan: {self.port_note.cget('text')}",
            getattr(self, "debug", False))
        self._refresh_gating()

    def _render_port_note(self):
        """Port status line in the current UI language.

        Re-rendered on language switch from the last scan result,
        so no stale Japanese text remains in the English UI.
        """
        if not hasattr(self, "port_note"):
            return
        result = getattr(self, "_port_result", None)
        if result is None:
            err = getattr(self, "_port_error", None)
            self.port_note.config(
                text=self.t("port_scan_failed", e=err) if err else "")
            return
        note = result.guidance(self.lang)
        if result.uart_ports and result.candidates:
            names = ", ".join(p.device for p in result.uart_ports)
            note += self.t("uart_excluded", names=names)
        self.port_note.config(text=note)

    # ---------- validation (dry-run check) ----------
    def _preflight(self, pc_dir: str) -> bool:
        """Deps + PC_SERVER folder check; dialog + False on failure."""
        try:
            ensure_dependencies(self.lang)
            check_pc_server_dir(pc_dir, self.lang)
        except Exception as e:
            msg = format_error_hint(e, self.lang)
            self.log(self.t("preflight_ng", msg=msg))
            self._dialog("showerror", self.t("preflight_failed_title"), msg)
            return False
        return True

    def on_validate(self):
        pc_dir = self.vars["pc_server_dir"].get().strip()
        fw_dir = self.vars["nx2_fw_dir"].get().strip()
        if not pc_dir or not fw_dir:
            self._dialog("showwarning", 
                self.t("missing_input_title"),
                self.t("validate_missing"))
            return
        if not self._preflight(pc_dir):
            return
        self._save_settings()
        self._busy = True
        self._refresh_gating()
        self._set_progress(0, self.t("checking"))
        mode = normalize_mode(self.vars["mode"].get())
        threading.Thread(target=self._validate_worker,
                         args=(pc_dir, fw_dir, mode),
                         daemon=True).start()

    def _validate_worker(self, pc_dir, fw_dir, mode=MODE_FIRMWARE):
        try:
            from nx2esp.ldn_host import (load_and_validate_catalog,
                                         log_catalog_plan)
            modules = load_pc_server_modules(pc_dir, self.lang)
            _catalog, summary = load_and_validate_catalog(
                modules, Path(fw_dir),
                progress=self._verify_progress_cb())
            log_catalog_plan(summary, Path(fw_dir))
            self.log(self.t("validate_ok"))
            self.after(0, self._validate_finished, fw_dir, True,
                       mode)
        except Exception as e:
            msg = format_error_hint(e, self.lang)
            self.log(self.t("validate_ng", msg=msg))
            self.after(0, self._validate_finished, fw_dir, False,
                       mode)
            self.after(0, lambda: self._dialog("showerror", 
                self.t("validate_failed_title"),
                self.t("validate_failed_body", msg=msg)))

    def _validate_finished(self, fw_dir, ok, mode=MODE_FIRMWARE):
        self._busy = False
        if ok:
            self._set_progress(100, self.t("verifying_done"))
            self._validation_passed(fw_dir, mode)
        else:
            self._progress_reset(self.t("verify_failed_label"))
            self._refresh_gating()

    def _validation_passed(self, fw_dir, mode=MODE_FIRMWARE):
        # Only unlock flashing if folder+mode are still the
        # selected ones (user may have changed them meanwhile).
        if self.vars["nx2_fw_dir"].get().strip() == fw_dir and \
                normalize_mode(self.vars["mode"].get()) == \
                normalize_mode(mode):
            self.workflow.mark_validated(fw_dir, mode)
        self._refresh_gating()

    # ---------- ESP32 flash ----------
    def on_flash(self):
        port = self.vars["port"].get().strip()
        if not port:
            self._dialog("showwarning", 
                self.t("port_not_selected_title"),
                self.t("port_not_selected"))
            return
        bins = firmware_bins_dir()
        missing = [name for _off, name in FLASH_FILES
                   if not (bins / name).is_file()]
        if missing:
            self._dialog("showerror", 
                self.t("flash_bins_missing_title"),
                self.t("flash_bins_missing",
                       missing="\n".join(missing)))
            return
        if not self._dialog("askokcancel", 
                self.t("flash_confirm_title"),
                self.t("flash_confirm", port=port)):
            return
        self._busy = True
        self._refresh_gating()
        # % unknown until esptool starts writing: animate briefly.
        self._progress_indeterminate(self.t("flashing"))
        threading.Thread(target=self._flash_worker, args=(port,),
                         daemon=True).start()

    def _flash_line_handler(self, segments):
        """esptool output line -> log + overall progress %."""
        last = [-1]

        def on_line(line):
            self.log(line)
            pct = parse_esptool_progress(line, segments)
            if pct is not None and pct != last[0]:
                last[0] = pct
                self.after(0, self._set_progress, pct,
                           self.t("flashing_pct", pct=pct))
        return on_line

    def _flash_worker(self, port):
        bins = firmware_bins_dir()
        args = ["--chip", "esp32s3", "-p", port, "-b", "460800",
                "write_flash"]
        segments = []
        for offset, name in FLASH_FILES:
            args += [offset, str(bins / name)]
            segments.append((int(offset, 16),
                             (bins / name).stat().st_size))
        on_line = self._flash_line_handler(segments)
        self.log(self.t("esptool_run", args=" ".join(args)))
        if getattr(sys, "frozen", False):
            # In the exe, sys.executable is the exe itself, so
            # "python -m esptool" cannot work; run bundled esptool
            # in-process instead.
            rc = self._flash_in_process(args, on_line)
            self.after(0, self._flash_finished, port, rc)
            return
        cmd = [sys.executable, "-m", "esptool"] + args
        try:
            proc = subprocess.Popen(
                cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace")
        except Exception as e:
            self.log(self.t("esptool_start_failed", e=e))
            self.after(0, self._flash_finished, port, 1)
            return
        assert proc.stdout is not None
        writer = _ProgressLineWriter(on_line)
        while True:
            chunk = proc.stdout.read(256)
            if not chunk:
                break
            writer.write(chunk)
        writer.flush()
        rc = proc.wait()
        self.after(0, self._flash_finished, port, rc)

    def _flash_in_process(self, args, on_line) -> int:
        import contextlib
        try:
            import esptool
        except Exception as e:
            self.log(self.t("esptool_not_bundled", e=e))
            return 1
        writer = _ProgressLineWriter(on_line)
        try:
            with contextlib.redirect_stdout(writer), \
                    contextlib.redirect_stderr(writer):
                esptool.main(args)
            rc = 0
        except SystemExit as e:
            rc = int(e.code or 0)
        except Exception as e:
            self.log(self.t("esptool_error", e=e))
            rc = 1
        writer.flush()
        return rc

    def _try_auto_reset(self, port):
        """Toggle RTS/DTR to reset the board after flashing.

        Native-USB ESP32-S3 boards often stay in download mode
        after esptool; a reset pulse may boot the app. Best
        effort only -- the dialog still tells the user to press
        RST, which is the reliable path.
        """
        try:
            import serial
            import time as _time
            with serial.Serial(port, 115200, timeout=0.1) as ser:
                ser.dtr = False
                ser.rts = True
                _time.sleep(0.1)
                ser.rts = False
                _time.sleep(0.5)
            self.log(self.t("flash_auto_reset", result="OK"))
        except Exception as e:
            self.log(self.t("flash_auto_reset", result=e))

    def _flash_finished(self, port, rc):
        self._busy = False
        if rc == 0:
            self._set_progress(100, self.t("flash_done_label"))
            self.log(self.t("flash_done"))
            threading.Thread(target=self._try_auto_reset,
                             args=(port,), daemon=True).start()
            self._dialog("showinfo", self.t("flash_done_title"),
                                self.t("flash_done_dialog"))
            # Unlock delivery only for the still-selected port.
            if self.vars["port"].get().strip() == port:
                self.workflow.mark_flashed(port)
        else:
            self._progress_reset(self.t("flash_failed_label"))
            self.log(self.t("flash_failed", rc=rc))
        self._refresh_gating()

    # ---------- delivery ----------
    def on_start_delivery(self):
        if self.worker and self.worker.is_alive():
            return
        values = {k: v.get().strip() for k, v in self.vars.items()}
        required = ["port", "prod_keys", "nx1_fw", "nx2_fw_dir",
                    "pc_server_dir"]
        if any(not values[k] for k in required):
            self._dialog("showwarning", 
                self.t("missing_input_title"),
                self.t("start_missing"))
            return
        try:
            parse_carrier_values(
                values["carrier_tid"], values["carrier_app_version"],
                values["carrier_display_version"])
        except ValueError as e:
            self._dialog("showerror", 
                self.t("carrier_invalid_title"),
                self.t("carrier_invalid", msg=e))
            return
        if not self._preflight(values["pc_server_dir"]):
            return
        # Pre-check first (folder validation only; nothing is sent
        # to the ESP32 / Switch 2 until the user confirms the
        # dialog that shows these results).
        self._save_settings()
        self._busy = True
        self._refresh_gating()
        self._set_progress(0, self.t("checking"))
        self.log(self.t("precheck_log"))
        threading.Thread(target=self._precheck_worker,
                         args=(values,), daemon=True).start()

    def _precheck_worker(self, values):
        try:
            from nx2esp.ldn_host import (load_and_validate_catalog,
                                         log_catalog_plan)
            modules = load_pc_server_modules(values["pc_server_dir"], self.lang)
            catalog, summary = load_and_validate_catalog(
                modules, Path(values["nx2_fw_dir"]),
                progress=self._verify_progress_cb(),
                )
            log_catalog_plan(summary, Path(values["nx2_fw_dir"]))
        except Exception as e:
            msg = format_error_hint(e, self.lang)
            self.log(self.t("precheck_ng", msg=msg))
            self.after(0, self._precheck_failed, msg)
            return
        self.after(0, self._validation_passed,
                   values["nx2_fw_dir"],
                   normalize_mode(values.get("mode")))
        self.after(0, self._show_start_confirm,
                   values, modules, catalog, summary)

    def _precheck_failed(self, reason):
        self._busy = False
        self._refresh_gating()
        self._progress_reset(self.t("precheck_failed_label"))
        self._dialog("showerror", 
            self.t("precheck_failed_title"),
            self.t("precheck_failed_body", reason=reason))

    def _show_start_confirm(self, values, modules, catalog, summary):
        text = format_start_confirm(values, summary, self.lang)
        if not self._dialog("askokcancel", 
                self.t("start_confirm_title"), text):
            self.log(self.t("cancelled_log"))
            self._busy = False
            self._refresh_gating()
            self._progress_reset(self.t("cancelled_label"))
            self._set_delivery_phase("idle")
            return
        self.stop_event.clear()
        self._delivery_carrier = values.get("carrier",
                                            DEFAULT_CARRIER)
        self._delivery_nickname = values["nickname"] or "PCUpdater"
        self._delivery_mode = normalize_mode(values.get("mode"))
        self._delivery_completed = False
        self._set_delivery_phase("waiting")
        # Per-delivery log file, stamped with this start time.
        self._start_delivery_log()
        self.log(format_guide_steps(
            self.t("carrier_" + self._delivery_carrier),
            self._delivery_nickname, self.lang,
            mode=self._delivery_mode))
        self._progress_reset(self.t("preparing"))
        self.btn_stop.config(state="normal")
        self.worker = threading.Thread(
            target=self._delivery_worker,
            args=(values, modules, catalog), daemon=True)
        self.worker.start()

    def _delivery_worker(self, v, modules, catalog):
        host = client = None
        try:
            from nx2esp.esp32_client import Esp32Client
            from nx2esp.ldn_host import LdnHost
            secrets_obj = modules.extract_secrets(
                Path(v["prod_keys"]), Path(v["nx1_fw"]))
            client = Esp32Client(v["port"])
            carrier_tid, carrier_app_ver, carrier_display = \
                parse_carrier_values(
                    v["carrier_tid"], v["carrier_app_version"],
                    v["carrier_display_version"])
            host = LdnHost(modules, client,
                           channel=int(v["channel"]),
                           nickname=v["nickname"] or "PCUpdater",
                           carrier_tid=carrier_tid,
                           carrier_ver=carrier_display,
                           carrier_app_version=carrier_app_ver,
                           )
            self._host, self._client = host, client
            host.start_advertising(secrets_obj)
            host.enable_join()
            # --no-manual equivalent: auto-start on JOIN, real delivery.
            host.start_delivery(secrets_obj, Path(v["nx2_fw_dir"]),
                                manual=False, dry_run=False,
                                catalog=catalog,
                                )
            self.log(self.t(
                "waiting_join",
                nickname=v["nickname"] or "PCUpdater"))
            while not self.stop_event.is_set():
                if host.delivery_complete.is_set():
                    self._delivery_completed = True
                    self.log(self.t("delivery_done"))
                    break
                time.sleep(1)
                # Stats log every ~5 s, completion check every 1 s.
                if int(time.monotonic()) % 5:
                    continue
                try:
                    stats = client.get_stats()
                    self.log(
                        "advertisements=%d esp32_free_heap=%d "
                        "ap_running=%s" % (
                            stats["advertisement_count"],
                            stats["free_heap"], stats["ap_running"]))
                except Exception as e:
                    self.log(self.t("stats_failed", e=e))
                    break
        except Exception as e:
            logging.getLogger("app").exception("delivery failed")
            self.log(self.t("delivery_error", msg=format_error_hint(e, self.lang)))
            if "HELLO" in str(e):
                self.after(0, lambda: self._dialog("showerror", 
                    self.t("hello_failed_title"),
                    self.t("hello_failed_rst")))
        finally:
            try:
                if host is not None:
                    host.stop()
            finally:
                if client is not None:
                    client.close()
            self._host = self._client = None
            self.after(0, self._delivery_finished)

    def _delivery_finished(self):
        self._busy = False
        self.btn_stop.config(state="disabled")
        self._refresh_gating()
        # 100% alone is not done (manual stop during the
        # finalize wait must read as stopped, not complete).
        if (getattr(self, "_delivery_completed", False)
                or self._delivery_phase == "done"):
            self._set_progress(100, self.t("delivery_done"))
            self._set_delivery_phase("done")
        else:
            self.progress_label.config(text=self.t("stopped"))
            self._set_delivery_phase("stopped")
        with self._delivery_log_lock:
            log_file = self._delivery_log
        if log_file is not None:
            self.log(self.t("delivery_log_saved",
                            path=log_file.path))
            self._close_delivery_log()

    def on_stop(self):
        self.stop_event.set()
        self.log(self.t("stop_requested"))
        # host.stop()/client.close() run in the worker's finally;
        # also poke them here so a blocked stats call unwinds.
        try:
            if self._host is not None:
                self._host.stop()
        except Exception:
            pass


if __name__ == "__main__":
    enable_dpi_awareness()  # before Tk root creation (anti-blur)
    # --debug: startup diagnostics to app_debug.log next to the
    # exe; without it they are dropped entirely (GUI stays clean).
    App(debug="--debug" in sys.argv[1:]).mainloop()
