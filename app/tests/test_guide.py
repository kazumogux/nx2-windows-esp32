"""Guidance panel / confirm-dialog steps tests.

Run: python app/tests/test_guide.py
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from i18n import STRINGS  # noqa: E402
from main import (detect_delivery_phase, format_guide_steps,  # noqa: E402
                  format_start_confirm)

VALUES = {"nx2_fw_dir": r"D:\fw", "port": "COM10", "nickname": "MyGroup",
          "channel": "1", "carrier": "odyssey",
          "carrier_tid": "0x0100000000010000",
          "carrier_app_version": "0x40000",
          "carrier_display_version": "4.0.1"}
SUMMARY = {"file_count": 299, "meta_count": 150,
           "total_bytes": int(771.5 * 1024 * 1024),
           "sysupdate_version": 0x5C01753C, "has_exfat": True}

def test_guide_steps_ja_dynamic():
    t = format_guide_steps("スーパーマリオ オデッセイ", "MyGroup", "ja")
    for n in ("スーパーマリオ オデッセイ", "HOMEメニュー", "+ボタン",
              "ゲームは起動しない", "ソフトの更新",
              "近くの人とバージョンをそろえる",
              "MyGroup", "承認", "USB"):
        assert n in t, n
    assert t.count("\n") == 5
    assert "ゲーム内で" not in t

def test_guide_steps_en_dynamic():
    t = format_guide_steps("Mario Kart 8 Deluxe", "PCUpdater", "en")
    for n in ("Mario Kart 8 Deluxe", "HOME Menu", "+ Button",
              "do not start the game", "Software Update",
              "Match Version with Local Users",
              "PCUpdater", "approve", "USB"):
        assert n in t, n

def test_confirm_dialog_includes_steps():
    ja = format_start_confirm(VALUES, SUMMARY, "ja")
    assert "近くの人とバージョンをそろえる" in ja
    assert "+ボタン" in ja and "ソフトの更新" in ja
    assert "ゲームは起動しない" in ja and "ゲーム内で" not in ja
    assert "スーパーマリオ オデッセイ" in ja and "MyGroup" in ja
    en = format_start_confirm(VALUES, SUMMARY, "en")
    assert "Match Version with Local Users" in en
    assert "+ Button" in en and "Software Update" in en
    assert "do not start the game" in en
    assert "Super Mario Odyssey" in en

def test_phase_detection():
    assert detect_delivery_phase("Client JOIN: nick='x'", "waiting") == "joined"
    assert detect_delivery_phase("nim client connected", "waiting") == "joined"
    assert detect_delivery_phase("nim delivery progress: 42%", "joined") == "transferring"
    assert detect_delivery_phase("advertisements=54", "waiting") == "waiting"
    assert detect_delivery_phase("Client JOIN", "idle") == "idle"
    assert detect_delivery_phase(
        "nim delivery complete: 100% (nim Exit) -- 配信完了",
        "transferring") == "done"
    assert detect_delivery_phase(
        "nim transfer complete: 100% (nim Exit) -- waiting",
        "transferring") == "finalizing"

def test_i18n_keys_complete():
    for lang in ("en", "es", "zh", "pt", "ko"):
        assert set(STRINGS["ja"]) == set(STRINGS[lang])

if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn(); print(f"ok {name}")
    print("all guide tests passed")
