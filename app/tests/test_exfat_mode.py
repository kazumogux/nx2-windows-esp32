"""exFAT-only mode was removed 2026-12-07.  Legacy settings
mode values must fall back to firmware safely."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from main import MODE_FIRMWARE, MODE_KEYS, WorkflowState, normalize_mode  # noqa: E402


def test_legacy_mode_falls_back():
    assert MODE_KEYS == [MODE_FIRMWARE]
    for old in ("exfat_only", "exfat_spoof", "", None, "bogus"):
        assert normalize_mode(old) == MODE_FIRMWARE
    w = WorkflowState()
    w.mark_validated(r"D:\fw", "exfat_only")
    assert w.can_flash(r"D:\fw")
    w.mark_flashed("COM10")
    assert w.can_start(r"D:\fw", "COM10")


if __name__ == "__main__":
    test_legacy_mode_falls_back()
    print("test_exfat_mode: OK (mode removed, legacy fallback)")
