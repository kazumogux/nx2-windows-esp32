"""Compact-layout regression checks (static, no display needed).

Run: python app/tests/test_compact_layout.py
"""
import pathlib

SRC = (pathlib.Path(__file__).resolve().parent.parent
       / "main.py").read_text(encoding="utf-8")


def test_geometry_capped_and_minsize():
    assert "min(880" in SRC and "sh - 90" in SRC
    assert "self.minsize(760, 540)" in SRC


def test_scrollable_content():
    assert "tk.Canvas" in SRC and "yscrollcommand" in SRC
    assert "<MouseWheel>" in SRC


def test_compact_log_and_guide_toggle():
    assert "height=6" in SRC
    assert "_toggle_guide" in SRC and "grid_remove" in SRC


def test_compact_fonts():
    # Base sizes unchanged; display zoom scales them via _fs().
    assert "font = (family, self._fs(10))" in SRC
    assert "(family, self._fs(17)" in SRC


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
    print("all compact layout tests passed")
