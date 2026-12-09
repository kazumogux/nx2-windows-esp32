"""ESP32 radio backend for LDN hosting.

Radio operations are ESP32 commands.  The OS-independent protocol
helpers (key derivation, advertisement encoding, auth frame codec,
ARP helpers, CCMP unpacking) come from the module selected by
``PcServerModules``: the legacy user-supplied PC_SERVER
``ldn_nl80211`` by default, or the self-written ``ldn_protocol``
with ``--builtin-ldn``.  Both expose the same interface used here.
"""

from __future__ import annotations

import hashlib
import logging
import random
import secrets as _secrets
import socket as _socket
import struct
import threading
import time
from collections.abc import Callable
from types import ModuleType

from . import proto
from .esp32_client import Esp32Client, Esp32Error

LOG = logging.getLogger("radio_backend")

# Promiscuous filter flags (firmware/main/promisc.h)
PROMISC_F_TODS0_DATA = 0x01
PROMISC_F_MGMT = 0x02
PROMISC_F_TODS1_DATA = 0x04

ETH_P_ARP = 0x0806
ETH_P_OUI = 0x88B7


class Esp32RadioBackend:
    """LDN access-point behavior on top of the ESP32 frontend."""

    def __init__(
        self,
        client: Esp32Client,
        ldn: ModuleType,
        channel: int,
        secrets_obj,
        application_data: bytes,
        host_name: str = "LcsHost",
        on_station_authenticated: Callable[[str, bytes, str], None] | None = None,
        on_station_left: Callable[[bytes], None] | None = None,
    ) -> None:
        if channel not in (1, 6, 11):
            raise ValueError(f"ESP32-S3 supports 2.4GHz channels 1/6/11: {channel}")
        self.client = client
        self.ldn = ldn
        self.channel = channel
        self.band = 2
        self.secrets = secrets_obj
        self.kd = ldn.LdnKeyDerivation(secrets_obj)
        self.host_name = host_name
        self.on_station_authenticated = on_station_authenticated
        self.on_station_left = on_station_left

        self.ssid_bytes = _secrets.token_bytes(16)
        self.ssid_hex = self.ssid_bytes.hex()
        self.server_random = _secrets.token_bytes(16)
        self.data_key = self.kd.derive_data_key(
            self.server_random, secrets_obj.lcs_passphrase
        )
        # qlaunch is a system title without an application ticket.
        self.challenge_token = 0
        self.host_device_id = random.randint(1, 0xFFFFFFFFFFFFFFFF)
        self.network_id = random.randint(2, 127)
        self.host_ip = f"169.254.{self.network_id}.1"
        self.advert_nonce = random.randint(0, 0xFFFFFFFF)

        self.application_data = application_data
        self.accept_policy = ldn.ACCEPT_ALL
        self.participants = [ldn.ParticipantInfo() for _ in range(8)]
        self.stations_by_mac: dict[bytes, int] = {}
        self._sta_seen_at: dict[bytes, float] = {}
        self.authed_macs: set[bytes] = set()
        self.ap_mac = b"\x00" * 6
        self._seq_id = 0
        self._lock = threading.Lock()
        self._started = False
        # Gate 1 (advertise-only) must never install keys: pairwise
        # installation is gated on this flag, set only by
        # enable_join() (--enable-join / --enable-delivery).
        self._join_enabled = False
        # Auth-frame dedup across the EVT_ETH_RX and promiscuous
        # paths: (src_mac, body hash) -> monotonic timestamp.
        self._auth_seen: dict[tuple[bytes, bytes], float] = {}
        self._arp_resend_stop = threading.Event()
        self._delivery_mode = False
        self._adv_interval_ms = 100

        client.on(proto.EVT_STA_CONNECTED, self._on_sta_connected)
        client.on(proto.EVT_STA_DISCONNECTED, self._on_sta_disconnected)
        client.on(proto.EVT_ETH_RX, self._on_eth_rx)
        client.on(proto.EVT_RAW_RX, self._on_raw_rx)

    # -- lifecycle ------------------------------------------------------------
    def start(self) -> None:
        info = self.client.hello()
        LOG.info(
            "ESP32 fw=%s ap_mac=%s chip=%s",
            info["fw_version"],
            info["ap_mac"],
            info["chip_model"],
        )
        self.ap_mac = bytes(int(x, 16) for x in info["ap_mac"].split(":"))
        self.participants[0] = self.ldn.ParticipantInfo(
            ip_address=self.host_ip,
            mac_address=self.ap_mac,
            connected=True,
            name=b"LcsHost",
            app_version=1,
            platform=self.ldn.PLATFORM_OUNCE,
        )
        self.client.ap_start(
            self.channel, self.ssid_hex.encode("ascii"), self.host_ip
        )
        self._started = True
        self._send_advertisement()
        LOG.info(
            "LDN AP LIVE (ESP32) ch=%d ssid=%.12s... host_ip=%s",
            self.channel,
            self.ssid_hex,
            self.host_ip,
        )

    def stop(self) -> None:
        self._arp_resend_stop.set()
        if not self._started:
            return
        # Notify authenticated stations before tearing down, mirroring
        # the Linux implementation's disconnect frame.
        for mac in list(self.authed_macs):
            try:
                frame = self._eth_frame(
                    mac,
                    ETH_P_OUI,
                    self.ldn.encode_disconnect_frame(
                        self.ldn.DISCONNECT_NETWORK_DESTROYED
                    ),
                )
                self.client.eth_tx(frame)
            except Exception:
                pass
        for name, fn in (("stop_advertisement",
                          self.client.stop_advertisement),
                         ("ap_stop", self.client.ap_stop)):
            try:
                fn()
            except Exception as exc:
                LOG.warning("%s failed during stop: %s", name, exc)
        self._started = False

    # -- advertisement ----------------------------------------------------------
    def set_application_data(self, data: bytes) -> None:
        with self._lock:
            self.application_data = data
            self.advert_nonce = (self.advert_nonce + 1) & 0xFFFFFFFF
        self._send_advertisement()

    def set_accept_policy(self, policy: int) -> None:
        with self._lock:
            self.accept_policy = policy
            self.advert_nonce = (self.advert_nonce + 1) & 0xFFFFFFFF
        self._send_advertisement()

    def _next_seq_id(self) -> int:
        with self._lock:
            self._seq_id = (self._seq_id + 1) & 0xFFF
            return self._seq_id

    def _build_current_advertisement(self) -> bytes:
        with self._lock:
            num_part = sum(1 for p in self.participants if p.connected)
            nonce4 = struct.pack(">I", self.advert_nonce)
            info = self.ldn.encode_advertisement_info_v1(
                server_random=self.server_random,
                security_mode=self.ldn.SECURITY_MODE_PROD,
                accept_policy=self.accept_policy,
                band=self.band,
                channel=self.channel,
                max_participants=8,
                num_participants=num_part,
                participants=self.participants,
                application_data=self.application_data,
                challenge=self.challenge_token,
            )
            return self.ldn.encode_advertisement_action(
                self.kd,
                local_comm_id=self.ldn.QLAUNCH_LOCAL_COMM_ID,
                scene_id=self.ldn.LCS_SCENE_ID,
                ssid=self.ssid_bytes,
                version=4,
                nonce4=nonce4,
                plaintext_0x500=info,
            )

    def _send_advertisement(self) -> None:
        if not self._started:
            return
        action_body = self._build_current_advertisement()
        frame = self.ldn.build_action_frame(
            self.ap_mac, action_body, self._next_seq_id()
        )
        # The ESP32 repeats this frame every 100 ms autonomously;
        # we only push a new one on state changes. A timeout here
        # (ESP32 busy/unresponsive, e.g. right after a station
        # leaves) must not crash the event/delivery thread: the
        # previous frame keeps repeating on the ESP32, and the
        # next state change pushes a fresh one. Retry once, then
        # log and skip (user report 2026-12-09: command 0x04
        # timed out in _remove_station and killed the app).
        for attempt in (1, 2):
            try:
                self.client.set_advertisement(
                    frame, interval_ms=self._adv_interval_ms)
                return
            except (Esp32Error, OSError) as exc:
                LOG.warning(
                    "set_advertisement failed (attempt %d/2): %s",
                    attempt, exc)

    # -- join enablement (gate 2) ---------------------------------------------
    @property
    def join_enabled(self) -> bool:
        return self._join_enabled

    def enable_join(self) -> None:
        """Install the session data key and start frame capture.

        Not called in advertise-only (gate 1) mode. Capture covers
        ToDS=0 ARP broadcasts and the ToDS=1 0x88B7 fallback in
        case the driver drops auth frames from a station it does
        not yet consider authorized.
        """
        self._join_enabled = True
        self.client.set_data_key(self.data_key)
        self.client.set_promiscuous(
            True, PROMISC_F_TODS0_DATA | PROMISC_F_TODS1_DATA | PROMISC_F_MGMT
        )
        LOG.info("join enabled: data key installed, promiscuous capture on")

    def set_delivery_mode(self, on: bool) -> None:
        """Bulk-transfer mode: promiscuous OFF, advertisement slow.

        Promiscuous capture runs a callback (plus USB forwarding of
        every small ToDS data frame and rate-limited data logging)
        in the Wi-Fi RX path for the whole transfer; it is only
        needed until LDN auth/JOIN completes. The 0x500-byte
        advertisement action frame every 100 ms also eats airtime.
        Restore join capture when the station leaves so a retry
        can re-authenticate.
        """
        if on == self._delivery_mode or not self._join_enabled:
            return
        self._delivery_mode = on
        try:
            if on:
                # Keep a slow ARP resend running: lwIP/peer ARP
                # entries age out during a long transfer and a
                # stale entry stalls TCP with no error. The loop
                # checks _delivery_mode for its interval.
                self.client.set_promiscuous(False, 0)
                self._adv_interval_ms = 1000
                LOG.info("delivery mode: promiscuous off, "
                         "advertisement 1000ms")
            else:
                self._adv_interval_ms = 100
                self.client.set_promiscuous(
                    True, PROMISC_F_TODS0_DATA | PROMISC_F_TODS1_DATA
                    | PROMISC_F_MGMT)
                LOG.info("delivery mode off: join capture restored")
            self._send_advertisement()
        except Exception:
            LOG.exception("set_delivery_mode(%s) failed", on)

    # -- ESP32 events -------------------------------------------------------------
    def _on_sta_connected(self, payload: bytes) -> None:
        mac, aid = payload[:6], payload[6]
        with self._lock:
            dup = self.stations_by_mac.get(mac) == aid
            self.stations_by_mac[mac] = aid
            recent = time.monotonic() - self._sta_seen_at.get(mac, 0) < 30
            self._sta_seen_at[mac] = time.monotonic()
        if dup and recent:
            LOG.info("station associated dup suppressed mac=%s aid=%d",
                     mac.hex(":"), aid)
            return
        LOG.info("station associated mac=%s aid=%d", mac.hex(":"), aid)
        if not self._join_enabled:
            LOG.warning(
                "station associated in advertise-only mode (gate 1)"
            )
            return
        # Firmware is authoritative for the pairwise static key +
        # authorize: it queues them at assoc-req seen. The host
        # deliberately sends NO CMD_INSTALL_PAIRWISE_KEY here --
        # doing so from the event path self-deadlocked the RX
        # thread for the full 5 s timeout (2026-12-06 20:27 JST).
        LOG.info("pairwise key: firmware queues at assoc-req seen")

    def _on_sta_disconnected(self, payload: bytes) -> None:
        mac = payload[:6]
        self._remove_station(mac)

    def _on_eth_rx(self, payload: bytes) -> None:
        """Ethernet frame intercepted by the ESP32 (0x88B7 auth etc.)."""
        if len(payload) < 14:
            return
        dst, src = payload[:6], payload[6:12]
        (eth_proto,) = struct.unpack(">H", payload[12:14])
        body = payload[14:]
        if eth_proto == ETH_P_OUI and self._join_enabled:
            self._handle_auth_frame(src, body)
        elif eth_proto == ETH_P_ARP:
            self._handle_arp(src, body)

    def _on_raw_rx(self, payload: bytes) -> None:
        """Promiscuous capture: encrypted frame the data path may drop.

        Covers ToDS=0 ARP broadcasts and, as a fallback, ToDS=1
        0x88B7 auth frames if the driver drops them before the
        internal RX callback. ESP32 sig_len may include the 4-byte
        FCS, so decryption is tried with and without it.
        """
        if len(payload) < 2 or not self._join_enabled:
            return
        frame = payload[2:]
        parsed = self.ldn.unpack_ccmp_data_frame(frame, self.data_key)
        if parsed is None and len(frame) > 4:
            parsed = self.ldn.unpack_ccmp_data_frame(
                frame[:-4], self.data_key
            )
        if parsed is None:
            return
        _a1, a2, _a3, _tods, _fromds, eth_proto, body = parsed
        if eth_proto == ETH_P_OUI:
            LOG.info("0x88B7 via promiscuous fallback from %s", a2.hex(":"))
            self._handle_auth_frame(a2, body)
        elif eth_proto == ETH_P_ARP and a2 in self.authed_macs:
            self._handle_arp(a2, body)

    # -- LDN authentication (observed protocol behavior) --------------------
    def _handle_auth_frame(self, src_mac: bytes, data: bytes) -> None:
        ldn = self.ldn
        if len(data) < 6 or data[:3] != b"\x00\x22\xaa":
            return
        if data[3:6] == b"\x01\x03\x00":
            LOG.info("LDN disconnect frame from %s", src_mac.hex(":"))
            self._remove_station(src_mac)
            return
        if data[3:5] != b"\x01\x02":
            return

        # Dedup: the same auth frame can arrive via both the
        # driver RX intercept and promiscuous capture. A genuine
        # retry (response lost) repeats after seconds, so only
        # suppress duplicates inside a short window.
        now = time.monotonic()
        dedup_key = (src_mac, hashlib.sha256(data).digest())
        with self._lock:
            last = self._auth_seen.get(dedup_key)
            self._auth_seen[dedup_key] = now
            # Prune old entries opportunistically.
            if len(self._auth_seen) > 64:
                self._auth_seen = {
                    k: v for k, v in self._auth_seen.items()
                    if now - v < 60
                }
        if last is not None and now - last < 3.0:
            LOG.debug("duplicate auth frame from %s suppressed",
                      src_mac.hex(":"))
            return

        try:
            req = ldn.decode_auth_frame(data)
        except Exception:
            LOG.warning("unparsable LDN auth frame from %s (%d bytes)",
                        src_mac.hex(":"), len(data))
            return
        if req.is_response:
            return
        LOG.info(
            "LDN AuthRequest from %s ver=%d user=%r plat=%d",
            src_mac.hex(":"),
            req.version,
            req.username,
            req.platform,
        )

        status = ldn.AUTH_SUCCESS
        chal_resp = b""
        if req.version not in (2, 3, 4):
            status = ldn.AUTH_INVALID_VERSION
        elif (
            req.local_comm_id != ldn.QLAUNCH_LOCAL_COMM_ID
            or req.scene_id != ldn.LCS_SCENE_ID
            or req.ssid != self.ssid_bytes
            or req.server_random != self.server_random
        ):
            status = ldn.AUTH_MALFORMED_REQUEST
        elif req.version >= 3 and (self.challenge_token != 0 or req.challenge):
            # qlaunch sends an empty challenge with token 0; anything
            # else goes through full challenge validation.
            if not req.challenge:
                status = ldn.AUTH_CHALLENGE_FAILURE
            else:
                try:
                    creq = ldn.decode_challenge_request(
                        req.challenge, self.kd.challenge_key
                    )
                    if creq.token != self.challenge_token:
                        status = ldn.AUTH_CHALLENGE_FAILURE
                    else:
                        chal_resp = ldn.encode_challenge_response(
                            self.kd.challenge_key,
                            nonce=creq.nonce,
                            device_id_client=creq.device_id,
                            device_id_host=self.host_device_id,
                            unk_client=creq.unk,
                        )
                except Exception:
                    status = ldn.AUTH_CHALLENGE_FAILURE

        resp = ldn.encode_auth_response(
            version=req.version,
            status_code=status,
            local_comm_id=ldn.QLAUNCH_LOCAL_COMM_ID,
            scene_id=ldn.LCS_SCENE_ID,
            ssid=self.ssid_bytes,
            server_random=self.server_random,
            client_random=req.client_random,
            platform=ldn.PLATFORM_OUNCE,
            challenge_resp=chal_resp,
        )
        # Send the AuthResponse immediately. No pairwise command
        # before it: firmware already installed key+authorize on
        # assoc-req seen, and a blocking command here delayed the
        # response by the 5 s ACK timeout (2211-0256,
        # 2026-12-06 20:27 JST). Resend once after 300 ms in case
        # the first frame is dropped by the driver.
        frame = self._eth_frame(src_mac, ETH_P_OUI, resp)
        LOG.info("LDN AuthResponse -> %s status=%d len=%d eth_tx...",
                 src_mac.hex(":"), status, len(frame))
        try:
            self.client.eth_tx(frame)
            LOG.info("LDN AuthResponse eth_tx ACK ok")
        except Exception as exc:
            LOG.warning("LDN AuthResponse eth_tx failed: %s", exc)
        def _resend() -> None:
            time.sleep(0.3)
            try:
                self.client.eth_tx(frame)
                LOG.info("LDN AuthResponse resend eth_tx ACK ok")
            except Exception as exc:
                LOG.warning("LDN AuthResponse resend failed: %s", exc)
        threading.Thread(target=_resend, name="auth-resp-resend",
                         daemon=True).start()
        if status != ldn.AUTH_SUCCESS:
            LOG.warning("rejected LDN station %s status=%d",
                        src_mac.hex(":"), status)
            return

        aid = self.stations_by_mac.get(src_mac)
        if aid is None:
            return
        peer_ip = f"169.254.{self.network_id}.{aid + 1}"
        try:
            self.client.set_peer(peer_ip, src_mac)
        except Exception as exc:
            LOG.warning("set_peer failed: %s", exc)
            return
        with self._lock:
            self.authed_macs.add(src_mac)
            self.participants[aid] = ldn.ParticipantInfo(
                ip_address=peer_ip,
                mac_address=src_mac,
                connected=True,
                name=req.username[:32],
                app_version=req.app_version,
                platform=req.platform,
            )
            self.advert_nonce = (self.advert_nonce + 1) & 0xFFFFFFFF
        self._send_advertisement()
        # Proactive ARP reply so the peer can reach host_ip without
        # relying on its ToDS=0 ARP broadcast being answered.
        # Resend a few times: the first replies may race the
        # peer's IP stack coming up after authentication.
        arp_reply = ldn.build_arp_reply_eth(
            self.ap_mac, self.host_ip, src_mac, peer_ip
        )
        try:
            self.client.eth_tx(arp_reply)
        except Exception as exc:
            LOG.warning("proactive ARP eth_tx failed: %s", exc)
        self._arp_resend_stop.clear()
        threading.Thread(
            target=self._arp_resend_loop,
            args=(arp_reply,),
            name="arp-resend",
            daemon=True,
        ).start()
        LOG.info("LDN station authorized %s -> %s", src_mac.hex(":"), peer_ip)
        if self.on_station_authenticated is not None:
            self.on_station_authenticated(
                peer_ip, src_mac, req.username.decode("utf-8", errors="replace")
            )

    def _arp_resend_loop(self, arp_reply: bytes) -> None:
        # Fast resends right after auth, then slow refresh for
        # the whole session (ARP entries age out mid-transfer).
        for i in range(100000):
            interval = 1.0 if i < 5 else 10.0
            if self._arp_resend_stop.wait(interval):
                return
            try:
                self.client.eth_tx(arp_reply)
            except Exception as exc:
                LOG.debug("ARP resend failed: %s", exc)
                return

    def _handle_arp(self, src_mac: bytes, payload: bytes) -> None:
        req = self.ldn.parse_arp_request(payload)
        if req is None:
            return
        sha, spa, tpa = req
        if tpa == self.host_ip:
            reply = self.ldn.build_arp_reply_eth(
                self.ap_mac, self.host_ip, sha, spa
            )
            try:
                self.client.eth_tx(reply)
            except Exception as exc:
                LOG.warning("ARP reply eth_tx failed: %s", exc)
                return
            LOG.info("[ARP-PROXY] %s is-at %s -> %s",
                     tpa, self.ap_mac.hex(":"), spa)

    def _remove_station(self, mac: bytes) -> None:
        if self._delivery_mode:
            self.set_delivery_mode(False)
        # Stop proactive ARP resends to a departed station
        # (eth_tx NOT_ASSOC spam after dissolve).
        self._arp_resend_stop.set()
        with self._lock:
            aid = self.stations_by_mac.pop(mac, None)
            if aid is not None and aid < len(self.participants):
                self.participants[aid] = self.ldn.ParticipantInfo()
            self.authed_macs.discard(mac)
            self.advert_nonce = (self.advert_nonce + 1) & 0xFFFFFFFF
        if aid is None:
            return
        self._send_advertisement()
        LOG.info("station removed mac=%s slot=%d", mac.hex(":"), aid)
        if self.on_station_left is not None:
            self.on_station_left(mac)

    def _eth_frame(self, dst: bytes, eth_proto: int, body: bytes) -> bytes:
        return dst + self.ap_mac + struct.pack(">H", eth_proto) + body
