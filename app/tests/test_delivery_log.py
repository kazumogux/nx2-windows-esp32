"""Per-delivery log file: datetime name, tee, thread safety."""
import datetime
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent
                       / "host"))


def test_filename_is_start_datetime():
    import main as m
    now = datetime.datetime(2026, 12, 9, 11, 13, 5)
    assert m.delivery_log_filename(now) == \
        "delivery-20261209-111305.log"


def test_create_write_close_and_collision(tmp_path=None):
    import tempfile
    import main as m
    now = datetime.datetime(2026, 12, 9, 11, 13, 5)
    with tempfile.TemporaryDirectory() as d:
        base = Path(d) / "nx2-esp32-updater"
        log1 = m.create_delivery_log(base_dir=base, now=now)
        assert log1.path.name == "delivery-20261209-111305.log"
        assert log1.path.parent == base
        log1.write("line one")
        log1.write("meta missing tid=0x040000000000084e\n")
        # Flushed before close: readable mid-delivery.
        assert "meta missing" in log1.path.read_text(
            encoding="utf-8")
        log1.close()
        log1.write("after close")  # swallowed, no crash
        # Same-second second run gets its own file, no clobber.
        log2 = m.create_delivery_log(base_dir=base, now=now)
        assert log2.path.name == "delivery-20261209-111305-2.log"
        log2.close()
        assert log1.path.read_text(encoding="utf-8") == \
            "line one\nmeta missing tid=0x040000000000084e\n"


def test_thread_safe_writes(tmp_path=None):
    import tempfile
    import main as m
    with tempfile.TemporaryDirectory() as d:
        log = m.create_delivery_log(base_dir=Path(d))
        threads = [threading.Thread(
            target=lambda n=n: [log.write(f"t{n}-{i}")
                                for i in range(50)])
            for n in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        log.close()
        lines = log.path.read_text(encoding="utf-8").splitlines()
        assert len(lines) == 400
        assert len(set(lines)) == 400


def test_i18n_keys_all_languages():
    from i18n import STRINGS
    for lang, table in STRINGS.items():
        for key in ("delivery_log_file", "delivery_log_saved",
                    "delivery_log_failed"):
            assert key in table, (lang, key)


def test_wiring_present():
    src = (Path(__file__).resolve().parent.parent
           / "main.py").read_text(encoding="utf-8")
    # Created at confirmed delivery start, closed on finish/close,
    # GUI + host (logging handler) lines both teed.
    assert "self._start_delivery_log()" in src
    assert "on_line=self._write_delivery_log" in src
    assert src.count("self._close_delivery_log()") >= 3
    assert "SETTINGS_PATH.parent" in src


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print(f"ok {name}")
    print("all delivery log tests passed")
