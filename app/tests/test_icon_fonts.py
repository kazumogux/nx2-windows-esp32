"""Icon assets, spec/GUI wiring, font selection, DPI awareness."""

import struct
import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP_DIR))
sys.path.insert(0, str(APP_DIR.parent / "host"))

import main  # noqa: E402


def test_ico_is_real_multi_size():
    data = (APP_DIR / "icon.ico").read_bytes()
    reserved, typ, count = struct.unpack("<HHH", data[:6])
    assert (reserved, typ) == (0, 1)
    sizes = []
    for i in range(count):
        w, h = data[6 + i * 16], data[7 + i * 16]
        sizes.append(w or 256)
        assert (h or 256) == (w or 256)
    assert sizes == [16, 32, 48, 64, 128, 256]
    # Classic layout: BMP/DIB entries up to 128 (BITMAPINFOHEADER
    # size 40), PNG only for 256 -- max PyInstaller/Explorer compat.
    for i, size in enumerate(sizes):
        off = struct.unpack("<I", data[6 + i * 16 + 12:6 + i * 16 + 16])[0]
        if size == 256:
            assert data[off:off + 4] == b"\x89PNG"
        else:
            assert struct.unpack("<I", data[off:off + 4])[0] == 40


def test_png_assets_exist():
    assert (APP_DIR / "icon.png").read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    for size in (16, 32, 48, 64, 128, 256):
        p = APP_DIR / "icons" / f"icon-{size}.png"
        assert p.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"


def test_spec_wires_icon():
    spec = (APP_DIR / "nx2esp_app.spec").read_text(encoding="utf-8")
    assert "icon=ICON_ICO" in spec
    assert '"icon.ico", "icon.png"' in spec
    assert "datas.append((path, \".\"))" in spec
    # Absolute icon path, validated loudly (no silent default icon).
    assert 'ICON_ICO = os.path.abspath(os.path.join(APP_DIR, "icon.ico"))' in spec
    assert "exe icon not found" in spec
    assert "icon=ICON_ICO," in spec
    assert "else None" not in spec.split("icon=ICON_ICO")[1].splitlines()[0]
    bat = (APP_DIR / "build_windows.bat").read_text(encoding="utf-8")
    assert "rmdir /s /q build" in bat and "rmdir /s /q dist" in bat
    assert "exe icon:" in bat and "ie4uinit" in bat


def test_gui_sets_window_icon_frozen_aware():
    src = (APP_DIR / "main.py").read_text(encoding="utf-8")
    assert "iconbitmap" in src and "iconphoto" in src
    assert "_MEIPASS" in src  # resource_path frozen handling
    assert main.resource_path("icon.ico").name == "icon.ico"


def test_font_family_selection():
    ja_families = ["Meiryo", "Segoe UI"]
    assert main.font_family_for("ja", ja_families) == "Meiryo"
    assert main.font_family_for(
        "ja", ["Yu Gothic UI", "Meiryo UI"]) == "Yu Gothic UI"
    assert main.font_family_for(
        "ja", ["Meiryo UI", "Segoe UI"]) == "Meiryo UI"
    assert main.font_family_for("en", ["Segoe UI"]) == "Segoe UI"
    # Unknown availability: first candidate is the sane default.
    assert main.font_family_for("ja", []) == "Yu Gothic UI"
    assert main.font_family_for("en", []) == "Segoe UI"


def test_log_font_selection():
    assert main.log_font_for("en", ["Consolas"]) == ("Consolas", 10)
    assert main.log_font_for(
        "ja", ["Yu Gothic UI", "Consolas"]) == ("Yu Gothic UI", 10)


def test_dpi_awareness_noop_off_windows():
    if sys.platform != "win32":
        main.enable_dpi_awareness()  # must not raise
    src = (APP_DIR / "main.py").read_text(encoding="utf-8")
    assert "SetProcessDpiAwareness" in src
    assert src.index("enable_dpi_awareness()  # before") < \
        src.index("App(debug=")


def _synthetic_pe_with_icon():
    """Minimal PE32+ with RT_ICON + RT_GROUP_ICON resources."""
    # Resource blob layout (offsets relative to resource start):
    # root dir(16+2*8) -> name dirs -> lang dirs -> data entries.
    blob = bytearray(512)

    def put_dir(off, entries):
        struct.pack_into("<IIHHHH", blob, off, 0, 0, 0, 0, 0,
                         len(entries))
        for i, (eid, target) in enumerate(entries):
            struct.pack_into("<II", blob, off + 16 + i * 8,
                             eid, target)

    # root: type 3 -> 0x40, type 14 -> 0x80
    put_dir(0, [(3, 0x80000040), (14, 0x80000080)])
    put_dir(0x40, [(1, 0x800000C0)])    # name 1
    put_dir(0x80, [(1, 0x80000100)])    # name 1
    put_dir(0xC0, [(0x409, 0x140)])     # lang -> data entry
    put_dir(0x100, [(0x409, 0x150)])
    struct.pack_into("<IIII", blob, 0x140, 0x1000 + 0x160, 1128, 0, 0)
    struct.pack_into("<IIII", blob, 0x150, 0x1000 + 0x180, 90, 0, 0)

    pe = bytearray(0x200 + len(blob))
    pe[:2] = b"MZ"
    struct.pack_into("<I", pe, 0x3C, 0x80)
    pe[0x80:0x84] = b"PE\x00\x00"
    coff = 0x84
    struct.pack_into("<HHIIIHH", pe, coff, 0x8664, 1, 0, 0, 0,
                     240, 0)
    opt = coff + 20
    struct.pack_into("<H", pe, opt, 0x20B)
    struct.pack_into("<II", pe, opt + 112 + 16, 0x1000, len(blob))
    sec = opt + 240
    pe[sec:sec + 8] = b".rsrc\x00\x00\x00"
    struct.pack_into("<IIII", pe, sec + 8, len(blob), 0x1000,
                     len(blob), 0x200)
    pe[0x200:0x200 + len(blob)] = blob
    return bytes(pe)


def test_verify_exe_icon_parser():
    sys.path.insert(0, str(APP_DIR / "tools"))
    import verify_exe_icon
    res = verify_exe_icon.parse_resources(_synthetic_pe_with_icon())
    assert [(a, b, c) for a, b, c, _ in
            res[verify_exe_icon.RT_ICON]] == [(1, 0x409, 1128)]
    assert [(a, b, c) for a, b, c, _ in
            res[verify_exe_icon.RT_GROUP_ICON]] == [(1, 0x409, 90)]
    # Payload comparison: presence alone passes PyInstaller's
    # default icon, so verify() must compare against icon.ico.
    entries = verify_exe_icon.ico_entries(str(APP_DIR / "icon.ico"))
    # BMP/DIB entries (16..128) have deterministic sizes; the
    # 256 entry is PNG, whose byte size depends on the Pillow
    # version that regenerated icon.ico in CI, so do not pin it.
    assert [len(e) for e in entries[:5]] == \
        [1128, 4264, 9640, 16936, 67624]
    assert len(entries) == 6
    assert entries[5][:8] == b"\x89PNG\r\n\x1a\n"
    assert len(entries[5]) > 1000
    try:
        verify_exe_icon.parse_resources(b"not a pe")
        raise AssertionError("should have raised")
    except verify_exe_icon.PEError:
        pass
    bat = (APP_DIR / "build_windows.bat").read_text(encoding="utf-8")
    assert "verify_exe_icon.py" in bat and "icon.ico" in bat


def test_window_icon_order_and_status_log():
    src = (APP_DIR / "main.py").read_text(encoding="utf-8")
    body = src.split("def _set_window_icon")[1].split(
        "def _check_dependencies")[0]
    # iconphoto first, iconbitmap last (Windows override order),
    # 64px subsample, and no silent failure.
    assert body.index("iconphoto") < body.index("iconbitmap")
    assert "subsample(8, 8)" in body
    assert "_icon_status" in body and "iconbitmap NG" in body
    # Diagnostics go to the --debug file only, never the GUI log.
    assert 'self.t("icon_status"' not in src
    assert "write_debug_log(" in src and "app_debug.log" in src


if __name__ == "__main__":
    for name, fn in sorted(list(globals().items())):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)
    print("all icon/font tests passed")
