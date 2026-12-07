"""Verify a built exe actually embeds an icon resource.

Parses the PE resource directory with the stdlib only (no pefile)
and reports RT_ICON (3) / RT_GROUP_ICON (14) entries.  This
separates "PyInstaller did not embed the icon" from "Explorer
icon cache shows the old icon": if RT_GROUP_ICON is present here
but Explorer shows the default icon, it is the cache.

Usage: python tools/verify_exe_icon.py dist/nx2-esp32-updater.exe [icon.ico]
Exit: 0 = icon resource present (and, when icon.ico is given,
its entries match the exe RT_ICON payloads exactly),
1 = no/mismatched icon resource, 2 = parse error.

NOTE: presence alone is NOT proof: PyInstaller's default icon
also has RT_GROUP_ICON/RT_ICON entries, so a build that silently
fell back to the default icon passed this check before
2026-12-07.  Always pass icon.ico in CI/local builds so the
payload comparison catches that.
"""

import struct
import sys

RT_ICON = 3
RT_GROUP_ICON = 14


class PEError(Exception):
    pass


def _u16(data, off):
    return struct.unpack_from("<H", data, off)[0]


def _u32(data, off):
    return struct.unpack_from("<I", data, off)[0]


def parse_resources(data):
    """Return {type_id: [(name_id, lang_id, size), ...]}."""
    if len(data) < 0x40 or data[:2] != b"MZ":
        raise PEError("not a PE file (no MZ header)")
    pe_off = _u32(data, 0x3C)
    if data[pe_off:pe_off + 4] != b"PE\x00\x00":
        raise PEError("not a PE file (no PE signature)")
    coff = pe_off + 4
    num_sections = _u16(data, coff + 2)
    opt_size = _u16(data, coff + 16)
    opt = coff + 20
    magic = _u16(data, opt)
    if magic == 0x20B:      # PE32+
        dd_base = opt + 112
    elif magic == 0x10B:    # PE32
        dd_base = opt + 96
    else:
        raise PEError(f"unknown optional-header magic {magic:#x}")
    # Data directory #2 = resource table.
    rsrc_rva = _u32(data, dd_base + 2 * 8)
    rsrc_size = _u32(data, dd_base + 2 * 8 + 4)
    if not rsrc_rva or not rsrc_size:
        return {}

    sections = []
    sec_off = opt + opt_size
    for i in range(num_sections):
        o = sec_off + i * 40
        vsize, vaddr, raw_size, raw_ptr = struct.unpack_from(
            "<IIII", data, o + 8)
        sections.append((vaddr, max(vsize, raw_size), raw_ptr))

    def rva_to_off(rva):
        for vaddr, span, raw_ptr in sections:
            if vaddr <= rva < vaddr + span:
                return raw_ptr + (rva - vaddr)
        raise PEError(f"RVA {rva:#x} not in any section")

    rsrc_off = rva_to_off(rsrc_rva)
    out = {}

    def walk(dir_off, level, type_id, name_id):
        named = _u16(data, dir_off + 12)
        ids = _u16(data, dir_off + 14)
        for i in range(named + ids):
            e = dir_off + 16 + i * 8
            entry_id = _u32(data, e) & 0x7FFFFFFF
            target = _u32(data, e + 4)
            if target & 0x80000000:
                sub = rsrc_off + (target & 0x7FFFFFFF)
                if level == 0:
                    walk(sub, 1, entry_id, None)
                elif level == 1:
                    walk(sub, 2, type_id, entry_id)
                else:
                    walk(sub, 3, type_id, name_id)
            else:
                # Data entry: RVA, size, codepage, reserved.
                de = rsrc_off + target
                rva = _u32(data, de)
                size = _u32(data, de + 4)
                lang_id = entry_id if level == 2 else None
                try:
                    off = rva_to_off(rva)
                    payload = data[off:off + size]
                except PEError:
                    payload = b""
                out.setdefault(type_id, []).append(
                    (name_id, lang_id, size, payload))

    walk(rsrc_off, 0, None, None)
    return out


def ico_entries(path):
    """Return list of entry payload bytes from an .ico file."""
    with open(path, "rb") as fh:
        data = fh.read()
    if len(data) < 6 or data[:3] != b"\x00\x00\x01":
        raise PEError(f"{path} is not a valid .ico")
    count = _u16(data, 4)
    entries = []
    for i in range(count):
        size, off = struct.unpack_from("<II", data, 6 + 16 * i + 8)
        entries.append(data[off:off + size])
    return entries


def verify(path, ico_path=None):
    with open(path, "rb") as fh:
        data = fh.read()
    resources = parse_resources(data)
    icons = resources.get(RT_ICON, [])
    groups = resources.get(RT_GROUP_ICON, [])
    print(f"exe icon check: {path} ({len(data)} bytes)")
    print(f"  RT_ICON entries: {len(icons)}"
          + (f" sizes={[e[2] for e in icons]}" if icons else ""))
    print(f"  RT_GROUP_ICON entries: {len(groups)}"
          + (f" sizes={[e[2] for e in groups]}" if groups else ""))
    if groups and icons:
        if ico_path:
            expected = ico_entries(ico_path)
            actual = [e[3] for e in icons]
            print(f"  icon.ico entries: {len(expected)}"
                  f" sizes={[len(e) for e in expected]}")
            if sorted(actual) != sorted(expected):
                print("  NG: exe icon payloads do not match "
                      "icon.ico (PyInstaller default icon?).")
                return 1
            print("  OK: exe icon payloads match icon.ico exactly.")
            return 0
        print("  OK: icon resource embedded (presence only; "
              "pass icon.ico to rule out the PyInstaller "
              "default icon).")
        return 0
    print("  NG: no icon resource in exe. PyInstaller did not "
          "embed icon.ico; check the spec icon= path in the "
          "build log ('exe icon: ...').")
    return 1


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        print(__doc__)
        sys.exit(2)
    try:
        sys.exit(verify(sys.argv[1],
                        sys.argv[2] if len(sys.argv) == 3 else None))
    except (PEError, OSError, struct.error) as e:
        print(f"exe icon check: cannot parse {sys.argv[1]}: {e}")
        sys.exit(2)
