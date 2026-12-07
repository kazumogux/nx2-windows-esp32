"""exFAT-only mode was removed 2026-12-07 (revert to proven FW
delivery).  Guard that the CLI no longer exposes it."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from nx2esp.cli import parse_args  # noqa: E402

BASE = ["--pc-server-dir", "x", "--port", "COM10"]


def test_no_exfat_cli_flags():
    args = parse_args(BASE)
    assert not hasattr(args, "exfat_only")
    for flag in ("--exfat-only", "--exfat-version-spoof"):
        try:
            parse_args(BASE + [flag])
        except SystemExit:
            pass
        else:
            raise AssertionError(f"{flag} must be rejected")


if __name__ == "__main__":
    test_no_exfat_cli_flags()
    print("test_exfat_mode: OK (mode removed)")
