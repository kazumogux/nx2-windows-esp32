"""Workflow gating + language selection tests.

Run: python app/tests/test_gating_i18n.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from i18n import (LANGUAGES, STRINGS, detect_language,  # noqa: E402
                  system_language_info, tr)
from main import WorkflowState, format_start_confirm  # noqa: E402


def test_flash_requires_validation():
    w = WorkflowState()
    assert not w.can_flash(r"D:\fw")
    w.mark_validated(r"D:\fw")
    assert w.can_flash(r"D:\fw")
    assert not w.can_flash(r"D:\other")  # folder changed


def test_validation_invalidation():
    w = WorkflowState()
    w.mark_validated(r"D:\fw")
    w.invalidate_validation()
    assert not w.can_flash(r"D:\fw")


def test_start_requires_flash_same_port():
    w = WorkflowState()
    w.mark_validated(r"D:\fw")
    assert not w.can_start(r"D:\fw", "COM10")
    w.mark_flashed("COM10")
    assert w.can_start(r"D:\fw", "COM10")
    assert not w.can_start(r"D:\fw", "COM11")  # port changed
    assert not w.can_start(r"D:\other", "COM10")


def test_flash_invalidation():
    w = WorkflowState()
    w.mark_validated(r"D:\fw")
    w.mark_flashed("COM10")
    w.invalidate_flash()
    assert not w.can_start(r"D:\fw", "COM10")
    assert w.can_flash(r"D:\fw")  # validation survives


def test_detect_language_saved_wins():
    assert detect_language(saved="en", langid=0x0411) == "en"
    assert detect_language(saved="ja", langid=0x0409) == "ja"
    assert detect_language(saved="es", langid=0x0409) == "es"
    assert detect_language(saved="zh", langid=0x0409) == "zh"
    assert detect_language(saved="pt", langid=0x0409) == "pt"
    assert detect_language(saved="ko", langid=0x0409) == "ko"


def test_detect_language_windows_langid():
    assert detect_language(langid=0x0411) == "ja"  # ja-JP
    assert detect_language(langid=0x0409) == "en"  # en-US
    assert detect_language(langid=0x0809) == "en"  # en-GB
    assert detect_language(langid=0x0C0A) == "es"  # es-ES
    assert detect_language(langid=0x080A) == "es"  # es-MX
    assert detect_language(langid=0x0804) == "zh"  # zh-CN
    assert detect_language(langid=0x0404) == "zh"  # zh-TW
    assert detect_language(langid=0x0416) == "pt"  # pt-BR
    assert detect_language(langid=0x0816) == "pt"  # pt-PT
    assert detect_language(langid=0x0412) == "ko"  # ko-KR


def test_detect_language_locale_fallback():
    assert detect_language(langid=None, locale_name="ja_JP") == "ja"
    assert detect_language(langid=None, locale_name="en_US") == "en"
    assert detect_language(langid=None, locale_name="") == "en"
    assert detect_language(langid=None, locale_name="es_ES") == "es"
    assert detect_language(langid=None, locale_name="zh_CN") == "zh"
    assert detect_language(langid=None, locale_name="pt_BR") == "pt"
    assert detect_language(
        langid=None, locale_name="Portuguese_Brazil") == "pt"
    assert detect_language(langid=None, locale_name="ko_KR") == "ko"
    assert detect_language(
        langid=None, locale_name="Korean_Korea") == "ko"


def test_string_tables_complete():
    import string
    langs = ("ja", "en", "es", "zh", "pt", "ko")
    assert LANGUAGES == langs
    assert set(STRINGS) == set(langs)
    for lang in langs:
        assert set(STRINGS[lang]) == set(STRINGS["en"])
        for key in STRINGS["en"]:
            assert STRINGS[lang][key]
            # Same format placeholders in every language.
            fields = lambda t: sorted(
                f for _, f, _, _ in string.Formatter().parse(t) if f)
            assert fields(STRINGS[lang][key]) == \
                fields(STRINGS["en"][key]), (lang, key)
        # Clickable AIO name must appear verbatim in the note.
        assert "AIO NX2 Local Updater v1.0.1" in \
            STRINGS[lang]["note_pc_server"]


def test_confirm_dialog_english():
    values = {"nx2_fw_dir": r"D:\fw", "port": "COM10",
              "nickname": "PCUpdater", "channel": "1"}
    summary = {"file_count": 299, "meta_count": 150,
               "total_bytes": int(771.5 * 1024 * 1024),
               "sysupdate_version": 0x5C01753C, "has_exfat": True}
    text = format_start_confirm(values, summary, "en")
    assert "exFAT: yes" in text
    assert "Start delivery?" in text
    assert tr("en", "flash") == "Flash ESP32"
    assert tr("ja", "flash") == "ESP32へ書き込み"


def test_confirm_dialog_portuguese():
    values = {"nx2_fw_dir": r"D:\fw", "port": "COM10",
              "nickname": "PCUpdater", "channel": "1"}
    summary = {"file_count": 299, "meta_count": 150,
               "total_bytes": int(771.5 * 1024 * 1024),
               "sysupdate_version": 0x5C01753C, "has_exfat": True}
    text = format_start_confirm(values, summary, "pt")
    assert "exFAT: sim" in text
    assert "Iniciar o envio?" in text
    assert tr("pt", "flash") == "Gravar no ESP32"
    assert tr("pt", "menu_language") == "Idioma"


def test_confirm_dialog_korean():
    values = {"nx2_fw_dir": r"D:\fw", "port": "COM10",
              "nickname": "PCUpdater", "channel": "1"}
    summary = {"file_count": 299, "meta_count": 150,
               "total_bytes": int(771.5 * 1024 * 1024),
               "sysupdate_version": 0x5C01753C, "has_exfat": True}
    text = format_start_confirm(values, summary, "ko")
    assert "exFAT: 예" in text
    assert "전송을 시작하시겠습니까?" in text
    assert tr("ko", "flash") == "ESP32에 쓰기"
    assert tr("ko", "menu_language") == "언어"



def test_relabel_first_cascade_skips_tearoff():
    """Regression: menubar tearoff at index 0 rejects -label."""
    from main import relabel_first_cascade

    class FakeMenu:
        def __init__(self):
            self.entries = [("tearoff", None), ("cascade", "言語")]

        def index(self, what):
            return len(self.entries) - 1

        def type(self, i):
            return self.entries[i][0]

        def entryconfig(self, i, label=None):
            if self.entries[i][0] == "tearoff":
                raise Exception('unknown option "-label"')
            self.entries[i] = (self.entries[i][0], label)

    m = FakeMenu()
    assert relabel_first_cascade(m, "Language")
    assert m.entries[1][1] == "Language"
    # No cascade / empty menu: no raise, returns False.
    m.entries = [("tearoff", None)]
    assert not relabel_first_cascade(m, "Language")


def test_system_language_info():
    desc, detected = system_language_info(langid=0x0411)
    assert detected == "ja" and "0x0411" in desc
    desc, detected = system_language_info(langid=0x0409)
    assert detected == "en" and "0x0409" in desc
    # Fresh install (no saved) on Japanese Windows starts Japanese.
    assert detect_language(saved=None, langid=0x0411) == "ja"


def test_settings_path_not_in_temp_or_dist():
    import main as app_main
    old_frozen = getattr(app_main.sys, "frozen", None)
    old_exe = app_main.sys.executable
    try:
        app_main.sys.frozen = True
        app_main.sys.executable = r"D:\tools\nx2-esp32-updater.exe"
        path = app_main.settings_path()
        assert path.name == "settings.json"
        assert "_MEI" not in str(path)
    finally:
        if old_frozen is None:
            del app_main.sys.frozen
        else:
            app_main.sys.frozen = old_frozen
        app_main.sys.executable = old_exe


def test_no_hardcoded_japanese_ui_strings():
    """main.py/port_scan.py: only the 日本語 menu label may remain."""
    import re
    app_dir = Path(__file__).resolve().parent.parent
    for name in ("main.py", "port_scan.py"):
        for line in (app_dir / name).read_text(
                encoding="utf-8").splitlines():
            if re.search(r"[\u3040-\u30ff\u4e00-\u9fff]", line):
                assert ("日本語" in line or "中文" in line
                        or "한국어" in line
                        or line.strip().startswith("#")), \
                    f"{name}: {line}"




def test_startup_diagnostics_not_in_gui_log():
    # Language/icon/port diagnostics must not reach the GUI log
    # pane; they go to app_debug.log only under --debug.
    src = (Path(__file__).resolve().parent.parent
           / "main.py").read_text(encoding="utf-8")
    assert 'self.t("lang_startup"' not in src
    assert 'self.t("icon_status"' not in src
    assert "self.log(self.port_note" not in src
    assert '"--debug" in sys.argv' in src
    for lang in ("ja", "en", "es", "zh", "pt", "ko"):
        assert "lang_startup" not in STRINGS[lang]
        assert "icon_status" not in STRINGS[lang]


def test_write_debug_log_only_when_enabled(tmp_path=None):
    import tempfile
    import main as app_main
    with tempfile.TemporaryDirectory() as d:
        orig = app_main.SETTINGS_PATH
        app_main.SETTINGS_PATH = Path(d) / "settings.json"
        try:
            app_main.write_debug_log("icon: test", enabled=False)
            assert not (Path(d) / "app_debug.log").exists()
            app_main.write_debug_log("icon: test", enabled=True)
            text = (Path(d) / "app_debug.log").read_text(
                encoding="utf-8")
            assert "icon: test" in text
        finally:
            app_main.SETTINGS_PATH = orig


def test_font_candidates_per_language():
    from main import font_family_for, log_font_for
    fams = ["Segoe UI", "Yu Gothic UI", "Microsoft YaHei UI",
            "Malgun Gothic", "Consolas"]
    assert font_family_for("ja", fams) == "Yu Gothic UI"
    assert font_family_for("en", fams) == "Segoe UI"
    assert font_family_for("es", fams) == "Segoe UI"
    assert font_family_for("zh", fams) == "Microsoft YaHei UI"
    assert font_family_for("pt", fams) == "Segoe UI"
    assert log_font_for("zh", fams)[0] == "Microsoft YaHei UI"
    assert log_font_for("es", fams)[0] == "Consolas"
    assert log_font_for("pt", fams)[0] == "Consolas"
    assert font_family_for("ko", fams) == "Malgun Gothic"
    assert log_font_for("ko", fams)[0] == "Malgun Gothic"

if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print(f"ok {name}")
    print("all gating/i18n tests passed")


