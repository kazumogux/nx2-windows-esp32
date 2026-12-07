import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from nx2esp import proto


def test_roundtrip_small():
    payload = bytes([0, 1, 0, 2, 0, 0, 3])
    wire = proto.encode(0x04, 7, payload)
    assert wire.endswith(b"\x00")
    assert proto.decode(wire[:-1]) == (0x04, 7, payload)


def test_roundtrip_max_payload():
    payload = b"\xab" * proto.MAX_PAYLOAD
    wire = proto.encode(0x0B, 0, payload)
    assert proto.decode(wire[:-1]) == (0x0B, 0, payload)


def test_roundtrip_empty():
    wire = proto.encode(0x03, 1)
    assert proto.decode(wire[:-1]) == (0x03, 1, b"")


def test_frame_reader_split_and_corrupt():
    reader = proto.FrameReader()
    wire = proto.encode(0x01, 2, b"hello") + b"\xff\xff\x00" + proto.encode(
        0x02, 3, b"world"
    )
    msgs = []
    for i in range(0, len(wire), 3):
        msgs.extend(reader.feed(wire[i : i + 3]))
    assert msgs == [(0x01, 2, b"hello"), (0x02, 3, b"world")]


if __name__ == "__main__":
    test_roundtrip_small()
    test_roundtrip_max_payload()
    test_roundtrip_empty()
    test_frame_reader_split_and_corrupt()
    print("proto ok")
