"""Progress-bar parsers + carrier selection tests.

Run: python app/tests/test_progress_carrier.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent
                       / "host"))

from i18n import STRINGS  # noqa: E402
from main import (CARRIER_KEYS, _ProgressLineWriter,  # noqa: E402
                  carrier_field_texts, format_start_confirm,
                  parse_esptool_progress)
from nx2esp.carriers import CARRIERS, parse_carrier_values  # noqa: E402

SEGMENTS = [(0x0, 1000), (0x8000, 1000), (0x10000, 8000)]


def test_esptool_writing_pct_weighted_by_size():
    assert parse_esptool_progress(
        "Writing at 0x00000000... (50 %)", SEGMENTS) == 5
    assert parse_esptool_progress(
        "Writing at 0x00008000... (100 %)", SEGMENTS) == 20
    assert parse_esptool_progress(
        "Writing at 0x00010000... (50 %)", SEGMENTS) == 60
    assert parse_esptool_progress(
        "Writing at 0x0001f000... (100 %)", SEGMENTS) == 100


def test_esptool_wrote_and_unrelated_lines():
    assert parse_esptool_progress(
        "Wrote 1000 bytes (600 compressed) at 0x00000000 in 0.1s",
        SEGMENTS) == 10
    assert parse_esptool_progress(
        "Wrote 8000 bytes (4000 compressed) at 0x00010000 in 1s",
        SEGMENTS) == 100
    assert parse_esptool_progress("Hash of data verified.",
                                  SEGMENTS) is None
    assert parse_esptool_progress("Connecting....", SEGMENTS) is None
    assert parse_esptool_progress(
        "Writing at 0x00000000... (50 %)", []) is None


def test_progress_line_writer_splits_cr():
    lines = []
    w = _ProgressLineWriter(lines.append)
    w.write("Writing at 0x00010000... (10 %)\rWriting at "
            "0x00010000... (20 %)\r")
    w.write("Wrote 8000 bytes at 0x00010000\npartial")
    w.flush()
    assert lines == ["Writing at 0x00010000... (10 %)",
                     "Writing at 0x00010000... (20 %)",
                     "Wrote 8000 bytes at 0x00010000", "partial"]


def test_carrier_presets():
    assert CARRIER_KEYS == ["mk8d", "odyssey", "botw", "minecraft",
                            "civ7", "custom"]
    assert CARRIERS["odyssey"]["title_id"] == 0x0100000000010000
    assert CARRIERS["odyssey"]["app_version"] == 0x40000
    assert CARRIERS["minecraft"]["title_id"] == 0x0100D71004694000
    assert CARRIERS["minecraft"]["display_version"] == "1.2.12.0"
    assert CARRIERS["botw"]["title_id"] == 0x01007EF00011E000
    assert CARRIERS["civ7"]["title_id"] == 0x0100C3601518C000
    assert not CARRIERS["botw"]["confirmed"]
    assert not CARRIERS["civ7"]["confirmed"]
    # MK8D keeps the PC-route-proven values.
    assert carrier_field_texts("mk8d") == (
        "0x0100152000022000", "0x0", "3.0.4")


def test_parse_carrier_values():
    assert parse_carrier_values(
        "0x0100D71004694000", "0x0", "1.2.12.0") == (
            0x0100D71004694000, 0, "1.2.12.0")
    for bad in [("xyz", "0", "1.0"), ("0x0", "0", "1.0"),
                ("0x0100152000022000", "zz", "1.0"),
                ("0x0100152000022000", "0", "")]:
        try:
            parse_carrier_values(*bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"accepted {bad}")


def test_confirm_dialog_shows_carrier():
    values = {"nx2_fw_dir": "D:/fw", "port": "COM10",
              "nickname": "PCUpdater", "channel": "1",
              "carrier": "odyssey",
              "carrier_tid": "0x0100000000010000",
              "carrier_app_version": "0x40000",
              "carrier_display_version": "4.0.1"}
    summary = {"total_bytes": 771 * 1024 * 1024, "file_count": 299,
               "meta_count": 150, "sysupdate_version": 0x5C01753C,
               "has_exfat": True}
    for lang in ("ja", "en"):
        text = format_start_confirm(values, summary, lang)
        assert "0x0100000000010000" in text
        assert "4.0.1" in text


def test_progress_i18n_keys_both_languages():
    for key in ("verifying_pct", "verifying_done", "flashing",
                "flashing_pct", "flash_done_label", "carrier",
                "carrier_custom", "carrier_note_unconfirmed"):
        assert key in STRINGS["ja"] and key in STRINGS["en"], key


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print(f"ok {name}")
    print("all progress/carrier tests passed")
