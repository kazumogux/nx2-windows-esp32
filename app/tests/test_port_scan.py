"""Port detection tests with mocked list_ports entries.

Run: python -m pytest app/tests/test_port_scan.py
 or: python app/tests/test_port_scan.py
"""

import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from port_scan import classify_ports  # noqa: E402


def port(device, vid, pid, description=""):
    return SimpleNamespace(device=device, vid=vid, pid=pid,
                           description=description)


NATIVE = lambda d: port(d, 0x303A, 0x1001, "USB シリアル デバイス")  # noqa: E731
CH343 = lambda d: port(d, 0x1A86, 0x55D3, "USB-Enhanced-SERIAL CH343")  # noqa: E731


def test_single_native_auto_selected():
    r = classify_ports([CH343("COM9"), NATIVE("COM10")])
    assert r.selected == "COM10"
    assert [p.device for p in r.uart_ports] == ["COM9"]
    assert "COM10" in r.guidance()


def test_only_uart_excluded_with_guidance():
    r = classify_ports([CH343("COM9")])
    assert r.selected is None
    assert r.candidates == []
    g = r.guidance()
    assert "見つかりません" in g and "COM9" in g and "UART" in g


def test_multiple_native_ambiguous():
    r = classify_ports([NATIVE("COM10"), NATIVE("COM12")])
    assert r.selected is None
    assert [p.device for p in r.candidates] == ["COM10", "COM12"]
    assert "複数" in r.guidance()


def test_no_ports():
    r = classify_ports([])
    assert r.selected is None
    assert "ネイティブUSB" in r.guidance()


def test_unrelated_ports_ignored():
    r = classify_ports([port("COM3", 0x0403, 0x6001), NATIVE("COM10")])
    assert r.selected == "COM10"
    assert [p.device for p in r.other_ports] == ["COM3"]


def test_guidance_english():
    r = classify_ports([NATIVE("COM10")])
    g = r.guidance("en")
    assert g == "Detected ESP32-S3 (native USB): COM10"
    r = classify_ports([CH343("COM9")])
    g = r.guidance("en")
    assert "not found" in g and "COM9" in g
    assert not any("\u3040" <= c <= "\u30ff" for c in g)
    r = classify_ports([NATIVE("COM10"), NATIVE("COM12")])
    assert "Multiple" in r.guidance("en")


def test_missing_vid_pid_tolerated():
    r = classify_ports([SimpleNamespace(device="COM1")])
    assert r.selected is None
    assert len(r.other_ports) == 1


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print(f"ok {name}")
    print("all port_scan tests passed")
