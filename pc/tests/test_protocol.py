import unittest

from deck import protocol as p


class ProtocolTest(unittest.TestCase):
    def test_crc_check_value(self):
        self.assertEqual(p.crc16(b"123456789"), 0x29B1)

    def test_documented_examples(self):
        self.assertEqual(p.encode(p.KEY_EVENT, 7, bytes([3, 1])).hex(" "), "aa 02 00 90 07 03 01 2d 83")
        self.assertEqual(p.encode(p.HELLO, 1).hex(" "), "aa 00 00 01 01 d0 a7")
        self.assertEqual(p.encode(p.SET_BRIGHTNESS, 5, bytes([80])).hex(" "), "aa 01 00 21 05 50 ab af")
        self.assertEqual(p.encode(p.KNOB_EVENT, 8, bytes([0, 0, 0xFE])).hex(" "), "aa 03 00 91 08 00 00 fe 85 2e")

    def test_roundtrip_split_across_feeds(self):
        raw = p.encode(p.ICON_DATA, 9, bytes(range(256)) * 3)
        parser = p.Parser()
        got = []
        for i in range(0, len(raw), 7):
            got += parser.feed(raw[i : i + 7])
        self.assertEqual(got, [p.Packet(p.ICON_DATA, 9, bytes(range(256)) * 3)])

    def test_resync_after_garbage_and_bad_crc(self):
        good = p.encode(p.PING, 2)
        bad = bytearray(p.encode(p.SET_BRIGHTNESS, 3, bytes([10])))
        bad[-1] ^= 0xFF
        stream = b"\x00\xaa\xff\xff\x13" + bytes(bad) + good + good
        self.assertEqual(p.Parser().feed(stream), [p.Packet(p.PING, 2), p.Packet(p.PING, 2)])

    def test_payload_containing_sof(self):
        raw = p.encode(p.ICON_DATA, 1, b"\xaa" * 20)
        self.assertEqual(p.Parser().feed(raw), [p.Packet(p.ICON_DATA, 1, b"\xaa" * 20)])

    def test_partial_packet_dropped_after_gap(self):
        now = [0.0]
        parser = p.Parser(clock=lambda: now[0])
        raw = p.encode(p.PING, 4)
        self.assertEqual(parser.feed(raw[:3]), [])
        now[0] = 0.5
        self.assertEqual(parser.feed(raw), [p.Packet(p.PING, 4)])


if __name__ == "__main__":
    unittest.main()
