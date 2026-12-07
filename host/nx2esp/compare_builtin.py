"""Compare legacy PC_SERVER protocol output with the built-in modules.

Run this on the PC that holds prod.keys / the Switch 1 dump /
the firmware folder, before trusting ``--builtin-ldn`` or
``--builtin-delivery`` on hardware:

    python -m nx2esp.compare_builtin ^
      --pc-server-dir <PC_SERVER> ^
      --prod-keys <prod.keys> ^
      --nx1-fw <Switch 1 dump> ^
      --nx2-fw-dir <23.0.1 folder>

Secret material is extracted in RAM by the legacy ``nx1_keys``
exactly as in normal operation.  This tool prints only PASS/FAIL
per check plus catalog counts; it never prints keys, derived keys,
HMACs, or digests.  Do not paste secret material anywhere to
debug a FAIL -- the check name is enough to report.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import delivery_protocol, lcs_protocol, ldn_protocol
from .ldn_host import PcServerModules


def _check(results: list[tuple[str, bool]], name: str, fn) -> None:
    try:
        results.append((name, bool(fn())))
    except Exception as exc:  # report class only, never values
        results.append((f"{name} (error: {type(exc).__name__})", False))


def compare_ldn(legacy, builtin, secrets_obj) -> list[tuple[str, bool]]:
    """Byte/equality comparison of LDN pure functions.

    ``legacy`` is the user-supplied ldn_nl80211 module, ``builtin``
    is nx2esp.ldn_protocol.  Fixed synthetic inputs are used so the
    only secret-dependent part is the key derivation itself.
    """
    results: list[tuple[str, bool]] = []
    legacy_kd = legacy.LdnKeyDerivation(secrets_obj)
    builtin_kd = builtin.LdnKeyDerivation(secrets_obj)

    session_info = bytes(range(32))
    _check(results, "derive_advertise_key", lambda:
           legacy_kd.derive_advertise_key(session_info)
           == builtin_kd.derive_advertise_key(session_info))

    server_random = bytes(range(16))
    _check(results, "derive_data_key", lambda:
           legacy_kd.derive_data_key(
               server_random, secrets_obj.lcs_passphrase)
           == builtin_kd.derive_data_key(
               server_random, secrets_obj.lcs_passphrase))

    _check(results, "challenge_key", lambda:
           legacy_kd.challenge_key == builtin_kd.challenge_key)

    def participant(module):
        return module.ParticipantInfo(
            ip_address="169.254.1.1",
            mac_address=bytes.fromhex("001122334455"),
            connected=True,
            name=b"LcsHost",
            app_version=1,
            platform=module.PLATFORM_OUNCE,
        )

    def advertisement_info(module):
        return module.encode_advertisement_info_v1(
            server_random=server_random,
            security_mode=module.SECURITY_MODE_PROD,
            accept_policy=module.ACCEPT_ALL,
            band=1,
            channel=1,
            max_participants=8,
            num_participants=1,
            participants=[participant(module)],
            application_data=bytes(range(256)),
            challenge=0,
        )

    _check(results, "advertisement_info", lambda:
           advertisement_info(legacy) == advertisement_info(builtin))

    def advertisement_action(module, kd):
        return module.encode_advertisement_action(
            kd,
            local_comm_id=module.QLAUNCH_LOCAL_COMM_ID,
            scene_id=module.LCS_SCENE_ID,
            ssid=b"0123456789abcdef",
            version=4,
            nonce4=b"\x01\x02\x03\x04",
            plaintext_0x500=advertisement_info(module),
        )

    _check(results, "advertisement_action", lambda:
           advertisement_action(legacy, legacy_kd)
           == advertisement_action(builtin, builtin_kd))

    _check(results, "action_frame", lambda:
           legacy.build_action_frame(
               bytes.fromhex("001122334455"), b"body", 7)
           == builtin.build_action_frame(
               bytes.fromhex("001122334455"), b"body", 7))

    def auth_response(module, status_code):
        return module.encode_auth_response(
            version=4,
            status_code=status_code,
            local_comm_id=module.QLAUNCH_LOCAL_COMM_ID,
            scene_id=module.LCS_SCENE_ID,
            ssid=b"0123456789abcdef",
            server_random=server_random,
            client_random=bytes(range(16, 32)),
            platform=module.PLATFORM_OUNCE,
            challenge_resp=b"",
        )

    _check(results, "auth_response_success", lambda:
           auth_response(legacy, legacy.AUTH_SUCCESS)
           == auth_response(builtin, builtin.AUTH_SUCCESS))
    _check(results, "auth_response_error", lambda:
           auth_response(legacy, legacy.AUTH_INVALID_VERSION)
           == auth_response(builtin, builtin.AUTH_INVALID_VERSION))

    _check(results, "disconnect_frame", lambda:
           legacy.encode_disconnect_frame(
               legacy.DISCONNECT_NETWORK_DESTROYED)
           == builtin.encode_disconnect_frame(
               builtin.DISCONNECT_NETWORK_DESTROYED))

    _check(results, "arp_reply", lambda:
           legacy.build_arp_reply_eth(
               bytes.fromhex("001122334455"), "169.254.1.1",
               bytes.fromhex("66778899aabb"), "169.254.1.2")
           == builtin.build_arp_reply_eth(
               bytes.fromhex("001122334455"), "169.254.1.1",
               bytes.fromhex("66778899aabb"), "169.254.1.2"))

    return results


def compare_lcs(legacy, builtin) -> list[tuple[str, bool]]:
    """Byte comparison of LCS pure builders (synthetic inputs).

    Covers the advertise data, JOIN ACK, lobby state, and the
    framing/parse round-trip.  The full lobby sequence needs a
    peer, so it is validated by unit tests + a hardware round,
    not here.  No secret material is involved.
    """
    results: list[tuple[str, bool]] = []

    def advertise(module):
        return module.build_lcs_advertise_data(
            nickname="PCUpdater", session_token=0x12345678,
            accept_join=True, current_members=1, max_members=8,
            lobby_state=0, carrier_title_id=0x0100152000022000,
            carrier_app_version=0, carrier_size=0,
            carrier_display_version="3.0.4")

    _check(results, "lcs_advertise_data",
           lambda: advertise(legacy) == advertise(builtin))
    _check(results, "lcs_join_ack",
           lambda: legacy.build_join_ack(2) == builtin.build_join_ack(2))

    app_block = bytes(range(0x88))

    def lobby(module):
        return module.build_lobby_state_broadcast(
            [(1, "PCUpdater"), (2, "Switch2")], app_block=app_block)

    _check(results, "lcs_lobby_state",
           lambda: lobby(legacy) == lobby(builtin))

    def join_payload():
        payload = bytearray(0x188)
        payload[1] = 1
        nick = "Switch2".encode()
        payload[3:3 + len(nick)] = nick
        payload[0x88 + 0x08] = 1
        payload[0x88 + 0x0C:0x88 + 0x10] = (0x5C01753C).to_bytes(4, "little")
        payload[0x88 + 0x1B] = 1
        return bytes(payload) + app_block

    def parse_fields(module):
        client = module.parse_join_payload(join_payload())
        return (client.nickname, client.app_count,
                bytes(client.app_block))

    _check(results, "lcs_parse_join",
           lambda: parse_fields(legacy) == parse_fields(builtin))
    return results


def catalog_summary(catalog) -> tuple:
    total = sum(entry.size for entry in catalog.files_by_id.values())
    meta = catalog.sysupdate_meta
    return (
        len(catalog.files_by_id),
        len(catalog.metas_by_key),
        total,
        meta.version if meta is not None else None,
        meta.title_id if meta is not None else None,
        bool(catalog.has_exfat),
    )


def compare_delivery(legacy, builtin, secrets_obj, legacy_catalog,
                     builtin_catalog, *,
                     variation_id: int = 12,
                     group_id: int = 8) -> list[tuple[str, bool]]:
    results: list[tuple[str, bool]] = []
    _check(results, "catalog_summary", lambda:
           catalog_summary(legacy_catalog)
           == catalog_summary(builtin_catalog))

    def delivery_info(module, catalog):
        meta = catalog.sysupdate_meta
        return module.build_delivery_info(
            version=meta.version,
            system_update_id=meta.title_id,
            has_exfat=bool(catalog.has_exfat),
            hmac_key=secrets_obj.ns_hmac_key,
            old_system_update_id=module.RETAIL_OLD_SYSUP_ID,
            variation_id=variation_id,
            firmware_group_id=group_id,
            platform=1,
        )

    _check(results, "delivery_info", lambda:
           delivery_info(legacy, legacy_catalog)
           == delivery_info(builtin, builtin_catalog))
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Compare legacy PC_SERVER output with the "
                    "built-in protocol modules (PASS/FAIL only; "
                    "no secret values are printed)")
    parser.add_argument("--pc-server-dir", required=True)
    parser.add_argument("--prod-keys", required=True)
    parser.add_argument("--nx1-fw", required=True)
    parser.add_argument("--nx2-fw-dir", default=None,
                        help="Also compare catalog + delivery_info")
    parser.add_argument("--variation-id", type=int, default=12)
    parser.add_argument("--group-id", type=int, default=8)
    args = parser.parse_args(argv)

    modules = PcServerModules(Path(args.pc_server_dir))
    secrets_obj = modules.extract_secrets(
        Path(args.prod_keys), Path(args.nx1_fw))

    results = compare_ldn(modules.ldn, ldn_protocol, secrets_obj)
    results += compare_lcs(modules.lcs_host, lcs_protocol)

    if args.nx2_fw_dir:
        fw_dir = Path(args.nx2_fw_dir)
        legacy_catalog = modules.pc_server.load_firmware_catalog(
            fw_dir, verify_sha256=True)
        builtin_catalog = delivery_protocol.load_firmware_catalog(
            fw_dir, verify_sha256=True)
        def describe(label, catalog):
            files, metas, total, version, _title, has_exfat = \
                catalog_summary(catalog)
            version_text = (
                "0x%08x" % version if version is not None else None)
            print(f"{label} catalog: files={files} metas={metas} "
                  f"total={total} sysupdate_ver={version_text} "
                  f"has_exfat={has_exfat}")

        describe("legacy ", legacy_catalog)
        describe("builtin", builtin_catalog)
        results += compare_delivery(
            modules.pc_server, delivery_protocol, secrets_obj,
            legacy_catalog, builtin_catalog,
            variation_id=args.variation_id,
            group_id=args.group_id)

    failed = 0
    for name, ok in results:
        print(f"{'PASS' if ok else 'FAIL'}  {name}")
        failed += 0 if ok else 1
    print(f"{len(results) - failed}/{len(results)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
