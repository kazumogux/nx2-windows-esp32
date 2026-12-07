# PyInstaller spec: single-file Windows exe for the GUI prototype.
# Build (on Windows, from app/):  build_windows.bat
# (it checks dependencies first; do not build with a Python that
# lacks cryptography/pyserial/esptool/PyInstaller).
#
# Bundles: app/main.py + port_scan + i18n, host/nx2esp package,
# firmware_bins/*.bin (place build outputs there first; see
# firmware_bins/README.md), and the cryptography + pyserial
# libraries.
#
# cryptography MUST be collected explicitly: nothing in the
# bundled code imports it statically -- only the user-supplied
# PC_SERVER/nx1_keys.py imports it at runtime, so PyInstaller's
# static analysis misses it and the exe dies with
# "No module named 'cryptography'" during validation.
#
# Never bundles: prod.keys, Switch firmware, PC_SERVER modules
# (GPL bundling decision pending; user selects the folder in GUI;
# the app adds that folder to sys.path before importing them).
# Never bundles or deletes settings.json either: user settings
# live in %APPDATA%\nx2-esp32-updater\settings.json (legacy copies
# in app/dist are preserved by build_windows.bat across cleans).

import os
import sys

from PyInstaller.utils.hooks import collect_all, collect_submodules

APP_DIR = os.path.abspath(SPECPATH)
HOST_DIR = os.path.join(APP_DIR, "..", "host")
BINS_DIR = os.path.join(APP_DIR, "firmware_bins")

datas = []
binaries = []
hiddenimports = [
    "i18n", "port_scan",
    "nx2esp", "nx2esp.cli", "nx2esp.esp32_client",
    "nx2esp.carriers", "nx2esp.ldn_host", "nx2esp.proto", "nx2esp.radio_backend",
    "nx2esp.virtual_socket", "nx2esp.ldn_protocol",
    "nx2esp.delivery_protocol", "nx2esp.lcs_protocol",
    "serial", "serial.tools", "serial.tools.list_ports",
    "cryptography",
    "esptool",
]

for pkg in ("cryptography", "serial", "esptool"):
    try:
        pkg_datas, pkg_binaries, pkg_hidden = collect_all(pkg)
    except Exception as e:
        raise SystemExit(
            f"ERROR: cannot collect '{pkg}' ({e}).\n"
            "Install dependencies into THIS Python first:\n"
            f'    "{sys.executable}" -m pip install '
            "-r requirements-app.txt\n"
            "then rebuild with build_windows.bat.")
    datas += pkg_datas
    binaries += pkg_binaries
    hiddenimports += pkg_hidden

hiddenimports += collect_submodules("cryptography")
hiddenimports += collect_submodules("serial")

# App icon (original handheld-console mark; regenerate with
# tools/make_icon.py).  icon.ico is the exe icon; both files are
# also bundled as datas so the GUI can set its window icon from
# _MEIPASS at runtime.
ICON_ICO = os.path.abspath(os.path.join(APP_DIR, "icon.ico"))
# Fail loudly instead of silently shipping the default
# PyInstaller icon: a missing/invalid icon.ico must stop the
# build, not produce an exe that merely looks unbranded.
if not os.path.isfile(ICON_ICO):
    raise SystemExit(
        f"ERROR: exe icon not found: {ICON_ICO}\n"
        "Copy app/icon.ico next to nx2esp_app.spec "
        "(or regenerate: python tools/make_icon.py), then rebuild.")
with open(ICON_ICO, "rb") as fh:
    _magic = fh.read(4)
if _magic[:3] != b"\x00\x00\x01":
    raise SystemExit(
        f"ERROR: {ICON_ICO} is not a valid .ico file "
        f"(magic={_magic!r}); regenerate with tools/make_icon.py.")
print(f"exe icon: {ICON_ICO} ({os.path.getsize(ICON_ICO)} bytes)")
for name in ("icon.ico", "icon.png"):
    path = os.path.join(APP_DIR, name)
    if os.path.isfile(path):
        datas.append((path, "."))
        print(f"bundled data: {name} ({os.path.getsize(path)} bytes)")
    else:
        # Window icon would silently vanish; fail the build.
        raise SystemExit(
            f"ERROR: {path} missing; run tools/make_icon.py")

for name in ("bootloader.bin", "partition-table.bin",
             "nx2_esp32_radio.bin"):
    path = os.path.join(BINS_DIR, name)
    if os.path.isfile(path):
        datas.append((path, "firmware_bins"))
    else:
        print(f"WARNING: {path} missing; exe will lack flash support "
              "for this file (see firmware_bins/README.md)")

a = Analysis(
    [os.path.join(APP_DIR, "main.py")],
    pathex=[APP_DIR, HOST_DIR],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="nx2-esp32-updater",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,  # GUI app; logs go to the in-window log pane
    disable_windowed_traceback=False,
    icon=ICON_ICO,  # absolute path; validated above
)
