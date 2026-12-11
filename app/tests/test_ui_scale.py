"""Display zoom / maximize checks (no display needed).

Run: python app/tests/test_ui_scale.py
"""
import pathlib
import sys

APP = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP))
sys.path.insert(0, str(APP.parent / "host"))

SRC = (APP / "main.py").read_text(encoding="utf-8")


def test_normalize_ui_scale():
    from main import normalize_ui_scale
    assert normalize_ui_scale(1.0) == 1.0
    assert normalize_ui_scale(1.25) == 1.25
    assert normalize_ui_scale("1.5") == 1.5
    assert normalize_ui_scale(2) == 2.0
    assert normalize_ui_scale(None) == 1.0
    assert normalize_ui_scale("junk") == 1.0
    assert normalize_ui_scale(3.0) == 1.0
    assert normalize_ui_scale(0.5) == 1.0


def test_next_ui_scale_clamped():
    from main import next_ui_scale
    assert next_ui_scale(1.0, 1) == 1.25
    assert next_ui_scale(1.25, 1) == 1.5
    assert next_ui_scale(1.5, 1) == 2.0
    assert next_ui_scale(2.0, 1) == 2.0
    assert next_ui_scale(1.0, -1) == 1.0
    assert next_ui_scale(2.0, -1) == 1.5


def test_scaled_font_size_and_log_font():
    from main import log_font_for, scaled_font_size
    assert scaled_font_size(10, 1.0) == 10
    assert scaled_font_size(10, 1.25) == 12
    assert scaled_font_size(10, 1.5) == 15
    assert scaled_font_size(10, 2.0) == 20
    assert scaled_font_size(17, 1.5) == 26
    assert log_font_for("en", ["Consolas"], 1.5) == ("Consolas", 15)
    assert log_font_for("en", ["Consolas"]) == ("Consolas", 10)


def test_view_menu_i18n_all_languages():
    from i18n import LANGUAGES, STRINGS
    keys = ("menu_view", "menu_maximize", "menu_restore",
            "menu_zoom")
    for lang in LANGUAGES:
        for key in keys:
            assert STRINGS[lang][key].strip(), (lang, key)
    # Key parity across all six languages.
    base = set(STRINGS["en"])
    for lang in LANGUAGES:
        assert set(STRINGS[lang]) == base, lang


def test_zoom_and_maximize_wiring():
    # Menu + keyboard shortcuts.
    assert '"<F11>"' in SRC and "_toggle_maximize" in SRC
    assert '"<Control-plus>"' in SRC
    assert '"<Control-minus>"' in SRC
    assert '"<Control-0>"' in SRC
    assert 'state("zoomed")' in SRC
    # Persisted in settings.json, restored on load.
    assert 'data["ui_scale"] = self._ui_scale' in SRC
    assert 'normalize_ui_scale(data.get("ui_scale"))' in SRC
    # Log area stretches when maximized.
    assert "root.rowconfigure(6, weight=1)" in SRC
    assert 'log_card.grid_configure(sticky="nsew")' in SRC


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
    print("all ui scale tests passed")
