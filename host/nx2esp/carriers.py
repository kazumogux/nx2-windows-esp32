"""Carrier game presets for the LCS advertisement.

The carrier is the Switch 1 title whose local-version-matching
session the Switch 2 joins; its title_id / app version / display
version go into LcsAdvertiseData (see lcs_host.build_lcs_advertise_data).

Confirmed in NX2 thread success reports (config.ini examples):
  mk8d     0x0100152000022000 / 0x40000 / 4.0.1
  BUT the PC_SERVER route (and this project's Gate 2/3 rehearsal)
  proved app_version=0 / display "3.0.4" for MK8D, so the mk8d
  preset keeps those proven values; fields are editable.
  odyssey  0x0100000000010000 / 0x40000 / 4.0.1
  minecraft 0x0100D71004694000 / 0x0 / 1.2.12.0
Title IDs known from public title lists, but carrier version /
display version NOT confirmed for NX2 (sample values prefilled,
editable in the GUI):
  botw  0x01007EF00011E000  (switchbrew Title list/Games)
  civ7  0x0100C3601518C000  (github seedds/nxnative games README;
        NX2 report said only carrier_title_id needed changing,
        version left as in the sample)
"""

from __future__ import annotations

CARRIERS = {
    "mk8d": {
        "title_id": 0x0100152000022000,
        "app_version": 0,
        "display_version": "3.0.4",
        "confirmed": True,
    },
    "odyssey": {
        "title_id": 0x0100000000010000,
        "app_version": 0x40000,
        "display_version": "4.0.1",
        "confirmed": True,
    },
    "botw": {
        "title_id": 0x01007EF00011E000,
        "app_version": 0x40000,
        "display_version": "4.0.1",
        "confirmed": False,
    },
    "minecraft": {
        "title_id": 0x0100D71004694000,
        "app_version": 0x0,
        "display_version": "1.2.12.0",
        "confirmed": True,
    },
    "civ7": {
        "title_id": 0x0100C3601518C000,
        "app_version": 0x40000,
        "display_version": "4.0.1",
        "confirmed": False,
    },
    "custom": {
        "title_id": 0x0100152000022000,
        "app_version": 0x40000,
        "display_version": "4.0.1",
        "confirmed": False,
    },
}

DEFAULT_CARRIER = "mk8d"


def parse_carrier_values(title_id_text, app_version_text,
                         display_version_text):
    """Parse GUI/CLI carrier fields -> (tid, app_version, display).

    Raises ValueError with a plain message on bad input.
    """
    try:
        tid = int(str(title_id_text).strip(), 0)
    except (TypeError, ValueError):
        raise ValueError(
            f"carrier title_id is not a number: {title_id_text!r}")
    try:
        app_version = int(str(app_version_text).strip(), 0)
    except (TypeError, ValueError):
        raise ValueError(
            f"carrier version is not a number: {app_version_text!r}")
    display = str(display_version_text).strip()
    if not (0 < tid <= 0xFFFFFFFFFFFFFFFF):
        raise ValueError(f"carrier title_id out of range: {tid:#x}")
    if not (0 <= app_version <= 0xFFFFFFFF):
        raise ValueError(
            f"carrier version out of range: {app_version:#x}")
    if not display or len(display.encode("utf-8")) > 15:
        raise ValueError(
            "carrier display version must be 1-15 bytes of text")
    return tid, app_version, display
