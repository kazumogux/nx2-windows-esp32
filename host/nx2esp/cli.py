"""Command line entry point.

Default mode is advertise-only (gate 1 display check). Join and
delivery are explicit opt-ins, mirroring the experiment safety
rules in docs/gate1-test.md.
"""

from __future__ import annotations

import argparse
import logging
import sys
import time
from pathlib import Path

from .esp32_client import Esp32Client
from .carriers import CARRIERS, DEFAULT_CARRIER
from .ldn_host import LdnHost, PcServerModules, load_and_validate_catalog, log_catalog_plan

LOG = logging.getLogger("nx2esp")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="NX2 Local Updater Windows + ESP32-S3 host"
    )
    p.add_argument(
        "--port",
        required=False,
        default=None,
        help="ESP32 native USB COM port (e.g. COM10)",
    )
    p.add_argument(
        "--pc-server-dir",
        required=False,
        default=None,
        help="Directory containing the user-supplied PC_SERVER "
        "modules (nx1_keys.py is always needed for live "
        "operation; ldn_nl80211.py / nx2_pc_server.py / "
        "lcs_host.py unless the corresponding --builtin-* flag "
        "is given). "
        "May be omitted only for --delivery-dry-run "
        "--builtin-delivery.",
    )
    p.add_argument(
        "--builtin-ldn",
        action="store_true",
        help="Use the self-written LDN protocol module instead of "
        "PC_SERVER ldn_nl80211.py (opt-in validation; legacy is "
        "the default)",
    )
    p.add_argument(
        "--builtin-delivery",
        action="store_true",
        help="Use the self-written catalog/delivery_info/nim "
        "module instead of PC_SERVER nx2_pc_server.py (opt-in "
        "validation; legacy is the default)",
    )
    p.add_argument(
        "--builtin-lcs",
        action="store_true",
        help="Use the self-written LCS lobby module instead of "
        "PC_SERVER lcs_host.py (opt-in validation; legacy is "
        "the default)",
    )
    p.add_argument(
        "--builtin-protocol",
        action="store_true",
        help="Shorthand for --builtin-ldn --builtin-delivery "
        "--builtin-lcs",
    )
    p.add_argument(
        "--prod-keys",
        required=False,
        default=None,
        help="Path to your Switch 1 prod.keys (local only, never shared)",
    )
    p.add_argument(
        "--nx1-fw",
        required=False,
        default=None,
        help="Path to your Switch 1 firmware dump dir or .zip",
    )
    p.add_argument(
        "--nx2-fw-dir",
        "--fw-dir",
        dest="fw_dir",
        default=None,
        help="Switch 2 23.0.1 firmware directory on this PC "
        "(delivery mode only; never bundled or downloaded)",
    )
    p.add_argument("--channel", type=int, choices=[1, 6, 11], default=1)
    p.add_argument("--nickname", default="PCUpdater")
    p.add_argument(
        "--carrier",
        choices=sorted(CARRIERS),
        default=DEFAULT_CARRIER,
        help="Carrier game preset (default: mk8d). Explicit "
        "--carrier-tid/--carrier-app-version/--carrier-ver override it.",
    )
    p.add_argument(
        "--carrier-tid",
        type=lambda x: int(x, 0),
        default=None,
        help="Carrier title ID override (e.g. 0x0100152000022000)",
    )
    p.add_argument("--carrier-app-version",
                   type=lambda x: int(x, 0), default=None,
                   help="Carrier app version override (e.g. 0x40000)")
    p.add_argument("--carrier-ver", default=None,
                   help="Carrier display version override")
    p.add_argument("--carrier-size", type=lambda x: int(x, 0), default=0)
    p.add_argument("--variation-id", type=int, default=12)
    p.add_argument("--group-id", type=int, default=8)

    mode = p.add_mutually_exclusive_group()
    mode.add_argument(
        "--advertise-only",
        action="store_true",
        help="Gate 1: advertisement display check only (default)",
    )
    mode.add_argument(
        "--enable-join",
        action="store_true",
        help="Gate 2: also accept LDN authentication / IP",
    )
    mode.add_argument(
        "--enable-delivery",
        action="store_true",
        help="Gate 3: also run lcs + nim delivery (requires --fw-dir)",
    )
    p.add_argument(
        "--manual",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Wait for operator Enter before lcs transfer trigger "
        "(default; use --no-manual for auto-start)",
    )
    p.add_argument(
        "--delivery-dry-run",
        action="store_true",
        help="Validate --nx2-fw-dir and print the delivery plan, "
        "then exit without touching the ESP32 or Switch 2",
    )
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="Stop nim after first meta NCA (no flash)",
    )
    p.add_argument("-v", "--verbose", action="store_true")
    args = p.parse_args(argv)
    if args.builtin_protocol:
        args.builtin_ldn = True
        args.builtin_delivery = True
        args.builtin_lcs = True
    if not args.pc_server_dir and not (
            args.delivery_dry_run and args.builtin_delivery):
        p.error("--pc-server-dir is required except for "
                "--delivery-dry-run --builtin-delivery")
    if args.enable_delivery and not args.fw_dir:
        p.error("--enable-delivery requires --nx2-fw-dir")
    if args.delivery_dry_run and not args.fw_dir:
        p.error("--delivery-dry-run requires --nx2-fw-dir")
    preset = CARRIERS[args.carrier]
    if args.carrier_tid is None:
        args.carrier_tid = preset["title_id"]
    if args.carrier_app_version is None:
        args.carrier_app_version = preset["app_version"]
    if args.carrier_ver is None:
        args.carrier_ver = preset["display_version"]
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    modules = PcServerModules(
        Path(args.pc_server_dir) if args.pc_server_dir else None,
        builtin_ldn=args.builtin_ldn,
        builtin_delivery=args.builtin_delivery,
        builtin_lcs=args.builtin_lcs)
    LOG.info(
        "protocol implementation: ldn=%s delivery=%s lcs=%s "
        "(legacy PC_SERVER is the default; builtin is opt-in "
        "validation)",
        "builtin" if args.builtin_ldn else "legacy",
        "builtin" if args.builtin_delivery else "legacy",
        "builtin" if args.builtin_lcs else "legacy")
    catalog = None
    if args.enable_delivery or args.delivery_dry_run:
        # Validate the user-supplied firmware folder up front,
        # before the ESP32/Switch 2 are touched at all.
        catalog, summary = load_and_validate_catalog(
            modules, Path(args.fw_dir))
        log_catalog_plan(summary, Path(args.fw_dir))
        if args.delivery_dry_run:
            LOG.info("delivery dry-run OK: no ESP32 connection, "
                     "no advertisement, nothing sent to Switch 2")
            return 0
    secrets_obj = modules.extract_secrets(
        Path(args.prod_keys), Path(args.nx1_fw)
    )
    client = Esp32Client(args.port)
    host = LdnHost(
        modules,
        client,
        channel=args.channel,
        nickname=args.nickname,
        carrier_tid=args.carrier_tid,
        carrier_ver=args.carrier_ver,
        carrier_app_version=args.carrier_app_version,
        carrier_size=args.carrier_size,
    )
    try:
        host.start_advertising(secrets_obj)
        if args.enable_join or args.enable_delivery:
            host.enable_join()
        if args.enable_join:
            # Gate 2 observation only: JOIN ACK + lobby state,
            # never start/delivery messages.
            host.start_join_observation()
        if args.enable_delivery:
            host.start_delivery(
                secrets_obj,
                Path(args.fw_dir),
                variation_id=args.variation_id,
                group_id=args.group_id,
                manual=args.manual,
                dry_run=args.dry_run,
                catalog=catalog,
            )
        LOG.info("running; Ctrl+C to stop")
        while True:
            # delivery_complete is final completion only; nim
            # transfer completion enters a finalize wait that
            # keeps the group alive (see LdnHost).
            if host.delivery_complete.is_set():
                LOG.info("delivery complete; stopping")
                break
            time.sleep(1)
            if int(time.monotonic()) % 5:
                continue
            stats = client.get_stats()
            LOG.info(
                "advertisements=%d esp32_free_heap=%d ap_running=%s",
                stats["advertisement_count"],
                stats["free_heap"],
                stats["ap_running"],
            )
            if "rx_88b7" in stats:
                LOG.info(
                    "rx 88b7=%d 888e=%d arp=%d ipv4=%d promisc=%d",
                    stats["rx_88b7"],
                    stats["rx_888e"],
                    stats["rx_arp"],
                    stats["rx_ipv4"],
                    stats["promisc_forwarded"],
                )
    except KeyboardInterrupt:
        LOG.info("stopping")
    finally:
        host.stop()
        client.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
