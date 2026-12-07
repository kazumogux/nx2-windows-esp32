import hashlib
import hmac
import os
import struct
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from nx2esp import ldn_protocol as lp


def fake_secrets(**overrides):
    values = {
        "master_key_00": bytes(range(16)),
        "aes_kek_generation_source": bytes(range(16, 32)),
        "aes_key_generation_source": bytes(range(32, 48)),
        "ldn_advertise_source": bytes(range(48, 64)),
        "ldn_data_source": bytes(range(64, 80)),
        "ldn_challenge_key": bytes(range(80, 112)),
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def test_aes128_fips197_vector():
    key = bytes.fromhex("000102030405060708090a0b0c0d0e0f")
    plaintext = bytes.fromhex("00112233445566778899aabbccddeeff")
    ciphertext = bytes.fromhex("69c4e0d86a7b0430d8cdb78070b4c55a")
    assert lp.aes128_encrypt_block(key, plaintext) == ciphertext
    assert lp.aes128_decrypt_block(key, ciphertext) == plaintext


def test_key_derivation_deterministic_and_sensitive():
    kd = lp.LdnKeyDerivation(fake_secrets())
    session_info = bytes(range(32))
    advertise_key = kd.derive_advertise_key(session_info)
    assert len(advertise_key) == 16
    assert advertise_key == kd.derive_advertise_key(session_info)
    assert advertise_key != kd.derive_advertise_key(bytes(reversed(range(32))))

    server_random = bytes(range(16))
    data_key = kd.derive_data_key(server_random, b"passphrase-12345")
    assert len(data_key) == 16
    assert data_key == kd.derive_data_key(server_random, b"passphrase-12345")
    assert data_key != kd.derive_data_key(server_random, b"passphrase-54321")
    assert data_key != advertise_key
    assert kd.challenge_key == bytes(range(80, 112))

    try:
        lp.LdnKeyDerivation(fake_secrets(master_key_00=b"short"))
    except ValueError:
        pass
    else:
        raise AssertionError("short secret field must be rejected")


def test_participant_and_advertisement_info_layout():
    participant = lp.ParticipantInfo(
        ip_address="169.254.1.1",
        mac_address=bytes.fromhex("001122334455"),
        connected=True,
        name=b"LcsHost",
        app_version=1,
        platform=lp.PLATFORM_OUNCE,
    )
    entry = participant.encode()
    assert len(entry) == 56
    assert entry[0:4] == bytes((169, 254, 1, 1))
    assert entry[4:10] == bytes.fromhex("001122334455")
    assert entry[10] == 1
    assert entry[11] == lp.PLATFORM_OUNCE
    assert entry[12:19] == b"LcsHost"
    assert struct.unpack(">H", entry[44:46])[0] == 1

    info = lp.encode_advertisement_info_v1(
        server_random=bytes(range(16)),
        security_mode=lp.SECURITY_MODE_PROD,
        accept_policy=lp.ACCEPT_ALL,
        band=1,
        channel=6,
        max_participants=8,
        num_participants=1,
        participants=[participant],
        application_data=b"app-data",
        challenge=0,
    )
    assert len(info) == 0x500
    assert info[0:16] == bytes(range(16))
    assert struct.unpack(">H", info[0x10:0x12])[0] == 1
    assert info[0x12] == lp.ACCEPT_ALL
    assert struct.unpack(">H", info[0x14:0x16])[0] == (1 << 10) | 6
    assert info[0x16] == 8
    assert info[0x17] == 1
    assert info[0x18:0x18 + 56] == entry
    assert struct.unpack(">H", info[0x1DA:0x1DC])[0] == len(b"app-data")
    assert info[0x1DC:0x1DC + 8] == b"app-data"
    assert struct.unpack(">Q", info[0x4F8:0x500])[0] == 0


def test_advertisement_action_roundtrip_and_tamper():
    kd = lp.LdnKeyDerivation(fake_secrets())
    plaintext = bytes((i * 7) & 0xFF for i in range(0x500))
    ssid = b"0123456789abcdef"
    action = lp.encode_advertisement_action(
        kd,
        local_comm_id=lp.QLAUNCH_LOCAL_COMM_ID,
        scene_id=lp.LCS_SCENE_ID,
        ssid=ssid,
        version=4,
        nonce4=b"\x01\x02\x03\x04",
        plaintext_0x500=plaintext,
    )
    decoded = lp.decode_advertisement_action(kd, action)
    assert decoded["local_comm_id"] == lp.QLAUNCH_LOCAL_COMM_ID
    assert decoded["scene_id"] == lp.LCS_SCENE_ID
    assert decoded["ssid"] == ssid
    assert decoded["version"] == 4
    assert decoded["nonce4"] == b"\x01\x02\x03\x04"
    assert decoded["plaintext"] == plaintext

    tampered = bytearray(action)
    tampered[-1] ^= 1
    try:
        lp.decode_advertisement_action(kd, bytes(tampered))
    except ValueError:
        pass
    else:
        raise AssertionError("tampered advertisement must be rejected")

    frame = lp.build_action_frame(bytes.fromhex("001122334455"), action, 0x123)
    assert frame[0:2] == b"\xd0\x00"
    assert frame[4:10] == b"\xff" * 6
    assert frame[10:16] == bytes.fromhex("001122334455")
    assert frame[16:22] == bytes.fromhex("001122334455")
    assert struct.unpack("<H", frame[22:24])[0] == 0x123 << 4
    assert frame[24:] == action


def build_auth_request():
    payload = bytearray(0x64)
    payload[0:8] = b"kazuma\x00\x00"
    struct.pack_into(">H", payload, 0x20, 0x1234)
    payload[0x22] = lp.PLATFORM_OUNCE
    header = bytearray(0x48)
    header[0] = 4
    header[1] = len(payload) & 0xFF
    header[4] = (len(payload) >> 8) & 0xFF
    session_info = (
        struct.pack("<Q", lp.QLAUNCH_LOCAL_COMM_ID)
        + b"\x00\x00"
        + struct.pack("<H", lp.LCS_SCENE_ID)
        + b"\x00" * 4
        + b"0123456789abcdef"
    )
    header[0x08:0x28] = session_info
    header[0x28:0x38] = bytes(range(16))
    header[0x38:0x48] = bytes(range(16, 32))
    return b"\x00\x22\xaa\x01\x02\x00" + bytes(header) + bytes(payload)


def test_auth_decode_and_response():
    request = lp.decode_auth_frame(build_auth_request())
    assert not request.is_response
    assert request.version == 4
    assert request.username == b"kazuma"
    assert request.app_version == 0x1234
    assert request.platform == lp.PLATFORM_OUNCE
    assert request.local_comm_id == lp.QLAUNCH_LOCAL_COMM_ID
    assert request.scene_id == lp.LCS_SCENE_ID
    assert request.ssid == b"0123456789abcdef"
    assert request.server_random == bytes(range(16))
    assert request.client_random == bytes(range(16, 32))
    assert request.challenge == b""

    response = lp.encode_auth_response(
        version=4,
        status_code=lp.AUTH_SUCCESS,
        local_comm_id=lp.QLAUNCH_LOCAL_COMM_ID,
        scene_id=lp.LCS_SCENE_ID,
        ssid=b"0123456789abcdef",
        server_random=bytes(range(16)),
        client_random=bytes(range(16, 32)),
        platform=lp.PLATFORM_OUNCE,
    )
    decoded = lp.decode_auth_frame(response)
    assert decoded.is_response
    assert decoded.status_code == lp.AUTH_SUCCESS
    assert decoded.platform == lp.PLATFORM_OUNCE
    assert len(decoded.payload) == 0x84

    error = lp.encode_auth_response(
        version=4,
        status_code=lp.AUTH_INVALID_VERSION,
        local_comm_id=lp.QLAUNCH_LOCAL_COMM_ID,
        scene_id=lp.LCS_SCENE_ID,
        ssid=b"0123456789abcdef",
        server_random=bytes(range(16)),
        client_random=bytes(range(16, 32)),
        platform=lp.PLATFORM_OUNCE,
    )
    decoded_error = lp.decode_auth_frame(error)
    assert decoded_error.status_code == lp.AUTH_INVALID_VERSION
    assert decoded_error.payload == b""


def test_challenge_roundtrip():
    key = bytes(range(32))
    challenge = bytearray(0x300)
    struct.pack_into(">Q", challenge, 0x38, 0)  # qlaunch token
    struct.pack_into(">Q", challenge, 0x40, 0x1122334455667788)
    struct.pack_into(">Q", challenge, 0x48, 0x99AABBCCDDEEFF00)
    challenge[0x50:0x60] = bytes(range(16))
    challenge[0x04:0x24] = hmac.new(
        key, bytes(challenge[0x30:]), hashlib.sha256).digest()

    request = lp.decode_challenge_request(bytes(challenge), key)
    assert request.token == 0
    assert request.nonce == 0x1122334455667788
    assert request.device_id == 0x99AABBCCDDEEFF00
    assert request.unk == bytes(range(16))

    response = lp.encode_challenge_response(
        key,
        nonce=request.nonce,
        device_id_client=request.device_id,
        device_id_host=0x0102030405060708,
        unk_client=request.unk,
    )
    assert len(response) == 0x100
    assert struct.unpack(">Q", response[0x38:0x40])[0] == request.nonce
    assert struct.unpack(">Q", response[0x40:0x48])[0] == request.device_id
    assert struct.unpack(">Q", response[0x48:0x50])[0] == 0x0102030405060708
    assert response[0x50:0x60] == request.unk
    expected = hmac.new(key, response[0x30:], hashlib.sha256).digest()
    assert response[0x04:0x24] == expected

    bad = bytearray(challenge)
    bad[0x60] ^= 1
    try:
        lp.decode_challenge_request(bytes(bad), key)
    except ValueError:
        pass
    else:
        raise AssertionError("bad challenge HMAC must be rejected")


def test_disconnect_and_arp_helpers():
    frame = lp.encode_disconnect_frame(lp.DISCONNECT_NETWORK_DESTROYED)
    assert frame[:6] == b"\x00\x22\xaa\x01\x03\x00"
    assert frame[6] == lp.DISCONNECT_NETWORK_DESTROYED
    assert len(frame) == 38

    sender_mac = bytes.fromhex("66778899aabb")
    arp_request = (
        struct.pack(">HHBBH", 1, 0x0800, 6, 4, 1)
        + sender_mac
        + bytes((169, 254, 1, 2))
        + b"\x00" * 6
        + bytes((169, 254, 1, 1))
    )
    assert lp.parse_arp_request(arp_request) == (
        sender_mac, "169.254.1.2", "169.254.1.1")
    assert lp.parse_arp_request(b"short") is None

    ap_mac = bytes.fromhex("001122334455")
    reply = lp.build_arp_reply_eth(
        ap_mac, "169.254.1.1", sender_mac, "169.254.1.2")
    assert reply[0:6] == sender_mac
    assert reply[6:12] == ap_mac
    assert struct.unpack(">H", reply[12:14])[0] == 0x0806
    assert struct.unpack(">H", reply[20:22])[0] == 2
    assert reply[22:28] == ap_mac
    assert reply[28:32] == bytes((169, 254, 1, 1))
    assert reply[38:42] == bytes((169, 254, 1, 2))


def test_ccmp_roundtrip_and_tamper():
    key = bytes(range(16))
    addr1 = bytes.fromhex("001122334455")
    addr2 = bytes.fromhex("66778899aabb")
    addr3 = addr1
    frame = lp.pack_ccmp_data_frame(
        addr1=addr1,
        addr2=addr2,
        addr3=addr3,
        ethertype=0x0800,
        body=b"hello ccmp",
        data_key=key,
        packet_number=0x010203040506,
        to_ds=True,
        from_ds=False,
        sequence=0x321,
    )
    unpacked = lp.unpack_ccmp_data_frame(frame, key)
    assert unpacked == (
        addr1, addr2, addr3, True, False, 0x0800, b"hello ccmp")

    tampered = bytearray(frame)
    tampered[-9] ^= 1
    assert lp.unpack_ccmp_data_frame(bytes(tampered), key) is None
    assert lp.unpack_ccmp_data_frame(frame, bytes(reversed(range(16)))) is None


if __name__ == "__main__":
    test_aes128_fips197_vector()
    test_key_derivation_deterministic_and_sensitive()
    test_participant_and_advertisement_info_layout()
    test_advertisement_action_roundtrip_and_tamper()
    test_auth_decode_and_response()
    test_challenge_roundtrip()
    test_disconnect_and_arp_helpers()
    test_ccmp_roundtrip_and_tamper()
    print("builtin ldn ok")
