"""Settings persistence: AppData location, migration, atomic save."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent
                       / "host"))


def test_primary_path_is_appdata_on_windows():
    import main as m
    p = m.primary_settings_path(
        env={"APPDATA": r"C:\Users\x\AppData\Roaming"},
        platform="win32", home=r"C:\Users\x")
    assert str(p).endswith(
        r"nx2-esp32-updater\settings.json") or \
        str(p).endswith("nx2-esp32-updater/settings.json")
    assert "dist" not in str(p) and "_MEI" not in str(p)


def test_primary_path_appdata_fallback_from_home():
    import main as m
    p = m.primary_settings_path(env={}, platform="win32",
                                home="/home/x")
    assert "AppData" in str(p) and "Roaming" in str(p)


def test_save_load_roundtrip_and_migration(tmp_path=None):
    import tempfile
    import main as m
    with tempfile.TemporaryDirectory() as d:
        legacy = Path(d) / "dist" / "settings.json"
        primary = Path(d) / "AppData" / "nx2-esp32-updater" \
            / "settings.json"
        data = {"prod_keys": r"D:\k\prod.keys", "language": "ja",
                "carrier": "mk8d", "nickname": "PCUpdater",
                "channel": "1"}
        assert m.save_settings_data(data, candidates=[legacy])
        loaded, source = m.load_settings_data(
            candidates=[primary, legacy])
        assert loaded == data and source == legacy
        # migrate
        assert m.save_settings_data(loaded, candidates=[primary])
        loaded2, source2 = m.load_settings_data(
            candidates=[primary, legacy])
        assert loaded2 == data and source2 == primary
        # no tmp left behind
        assert not list(Path(d).rglob("*.tmp"))


def test_save_falls_back_when_primary_unwritable(tmp_path=None):
    import tempfile
    import main as m
    with tempfile.TemporaryDirectory() as d:
        blocker = Path(d) / "blocker"
        blocker.write_text("x")  # file where a dir is needed
        primary = blocker / "settings.json"
        fallback = Path(d) / "settings.json"
        saved = m.save_settings_data(
            {"language": "en"}, candidates=[primary, fallback])
        assert saved == fallback


def test_autosave_wiring_present():
    src = (Path(__file__).resolve().parent.parent
           / "main.py").read_text(encoding="utf-8")
    assert "_schedule_save_settings" in src
    assert "WM_DELETE_WINDOW" in src
    assert "for var in self.vars.values()" in src


def test_build_script_preserves_settings_json():
    app = Path(__file__).resolve().parent.parent
    bat = (app / "build_windows.bat").read_text(encoding="utf-8")
    # Backup of every legacy location happens before any clean.
    backup = bat.index("SETTINGS_BACKUP")
    for loc in ("settings.json", r"dist\settings.json",
                r"build\settings.json"):
        assert loc in bat
    assert backup < bat.index("rmdir /s /q dist")
    assert backup < bat.index("rmdir /s /q build")
    # Restore runs after PyInstaller, on success and failure alike
    # (BUILD_RC captured before the restore call).
    assert bat.index("PyInstaller --clean") \
        < bat.index('set "BUILD_RC=%ERRORLEVEL%"') \
        < bat.index("call :restore_settings")
    assert ":restore_settings" in bat
    # The AppData primary copy is never deleted or overwritten:
    # no del/rmdir/copy line may target %APPDATA%.
    for line in bat.splitlines():
        low = line.lower()
        if "%appdata%" in low:
            assert not any(cmd in low for cmd in
                           ("del ", "rmdir", "copy ", "move "))
    # Spec must not bundle settings.json into the exe.
    spec = (app / "nx2esp_app.spec").read_text(encoding="utf-8")
    assert "settings.json" not in spec.split("datas.append")[0] \
        or "Never bundles or deletes settings.json" in spec
    for line in spec.splitlines():
        if "datas.append" in line or "datas +=" in line:
            assert "settings" not in line
