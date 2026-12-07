"""Dependency / PC_SERVER folder check tests.

Run: python app/tests/test_app_checks.py
"""

import sys
import tempfile
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import main as app_main  # noqa: E402


def _make_pc_server(root: Path) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    for name in app_main.REQUIRED_PC_SERVER_FILES:
        (root / name).write_text("# stub\n", encoding="utf-8")
    return root


def test_check_pc_server_dir_ok():
    with tempfile.TemporaryDirectory() as td:
        pc = _make_pc_server(Path(td) / "PC_SERVER")
        assert app_main.check_pc_server_dir(str(pc)) == pc


def test_check_pc_server_dir_wrong_folder_suggests_nested():
    with tempfile.TemporaryDirectory() as td:
        aio = Path(td) / "AIO_nx2-local-updater_1.0.1"
        _make_pc_server(aio / "PC_SERVER")
        try:
            app_main.check_pc_server_dir(str(aio))
        except ValueError as e:
            msg = str(e)
            assert "nx1_keys.py" in msg
            assert str(aio / "PC_SERVER") in msg
        else:
            raise AssertionError("expected ValueError")


def test_check_pc_server_dir_missing():
    try:
        app_main.check_pc_server_dir("/nonexistent/PC_SERVER")
    except ValueError as e:
        assert "見つかりません" in str(e)
    else:
        raise AssertionError("expected ValueError")


def test_prepare_pc_server_path_evicts_stale_module():
    with tempfile.TemporaryDirectory() as td:
        pc = _make_pc_server(Path(td) / "PC_SERVER")
        stale = types.ModuleType("nx1_keys")
        stale.__file__ = str(Path(td) / "elsewhere" / "nx1_keys.py")
        sys.modules["nx1_keys"] = stale
        try:
            app_main.prepare_pc_server_path(pc)
            assert "nx1_keys" not in sys.modules
            assert sys.path[0] == str(pc.resolve())
        finally:
            sys.modules.pop("nx1_keys", None)
            if str(pc.resolve()) in sys.path:
                sys.path.remove(str(pc.resolve()))


def test_missing_dependencies_and_message():
    def fake_importer(name):
        if name == "cryptography":
            raise ModuleNotFoundError(
                "No module named 'cryptography'", name="cryptography")
        return types.ModuleType(name)

    missing = app_main.missing_dependencies(fake_importer)
    assert missing == ["cryptography"]
    msg = app_main.dependency_error_message(missing)
    assert sys.executable in msg
    assert "-m pip install cryptography" in msg


def test_format_error_hint_cryptography():
    e = ModuleNotFoundError(
        "No module named 'cryptography'", name="cryptography")
    msg = app_main.format_error_hint(e)
    assert "cryptography" in msg
    assert sys.executable in msg
    assert "pip install" in msg


def test_format_error_hint_nx1_keys():
    e = ModuleNotFoundError(
        "No module named 'nx1_keys'", name="nx1_keys")
    msg = app_main.format_error_hint(e)
    assert "PC_SERVER" in msg
    assert "nx1_keys.py" in msg


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print(f"ok {name}")
    print("all app check tests passed")
