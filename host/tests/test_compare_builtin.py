import os
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from nx2esp import compare_builtin, delivery_protocol, ldn_protocol


def fake_secrets():
    return SimpleNamespace(
        master_key_00=bytes(range(16)),
        aes_kek_generation_source=bytes(range(16, 32)),
        aes_key_generation_source=bytes(range(32, 48)),
        ldn_advertise_source=bytes(range(48, 64)),
        ldn_data_source=bytes(range(64, 80)),
        ldn_challenge_key=bytes(range(80, 112)),
        lcs_passphrase=b"passphrase-12345",
        ns_hmac_key=bytes(range(32)),
    )


def fake_catalog():
    meta = SimpleNamespace(version=0x000B0000,
                           title_id=0x0400000000000816)
    entry = SimpleNamespace(size=1234)
    return SimpleNamespace(
        files_by_id={b"\x00" * 16: entry},
        metas_by_key={(1, 2, 3, 4): meta},
        sysupdate_meta=meta,
        has_exfat=True,
    )


def test_compare_same_implementation_passes():
    secrets_obj = fake_secrets()
    ldn_results = compare_builtin.compare_ldn(
        ldn_protocol, ldn_protocol, secrets_obj)
    assert ldn_results
    assert all(ok for _name, ok in ldn_results), ldn_results

    catalog = fake_catalog()
    delivery_results = compare_builtin.compare_delivery(
        delivery_protocol, delivery_protocol, secrets_obj,
        catalog, catalog)
    assert delivery_results
    assert all(ok for _name, ok in delivery_results), delivery_results


def test_compare_detects_mismatch_without_values():
    secrets_obj = fake_secrets()

    class WrongKeyDerivation(ldn_protocol.LdnKeyDerivation):
        def derive_data_key(self, server_random, passphrase):
            return bytes(16)

    wrong = SimpleNamespace(
        **{name: getattr(ldn_protocol, name)
           for name in dir(ldn_protocol) if not name.startswith("__")})
    wrong.LdnKeyDerivation = WrongKeyDerivation
    results = dict(compare_builtin.compare_ldn(
        wrong, ldn_protocol, secrets_obj))
    assert results["derive_data_key"] is False
    assert results["derive_advertise_key"] is True


if __name__ == "__main__":
    test_compare_same_implementation_passes()
    test_compare_detects_mismatch_without_values()
    print("compare builtin ok")
