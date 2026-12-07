"""Start-confirmation dialog text tests.

Run: python app/tests/test_confirm_dialog.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from main import format_start_confirm  # noqa: E402

VALUES = {"nx2_fw_dir": r"D:\fw\sw2_2301", "port": "COM10",
          "nickname": "PCUpdater", "channel": "1"}
SUMMARY = {"file_count": 299, "meta_count": 150,
           "total_bytes": int(771.5 * 1024 * 1024),
           "sysupdate_version": 0x5C01753C, "has_exfat": True}


def test_dialog_contains_check_results():
    text = format_start_confirm(VALUES, SUMMARY)
    for needle in ("299", "150", "771.5 MiB", "0x5c01753c",
                   "exFAT: あり", "SHA-256検証: OK",
                   "推定転送時間", "COM10", "PCUpdater",
                   "キャンセルした場合"):
        assert needle in text, needle


def test_dialog_no_exfat():
    text = format_start_confirm(VALUES, {**SUMMARY, "has_exfat": False})
    assert "exFAT: なし" in text


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print(f"ok {name}")
    print("all confirm dialog tests passed")
