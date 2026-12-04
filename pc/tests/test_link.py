import struct
import unittest

from PIL import Image

from deck import icons
from deck import protocol as p
from deck.fake import FakeDevice
from deck.link import Link, LinkError, Nack
from deck.transport import pipe


class LinkTest(unittest.TestCase):
    device_class = FakeDevice

    def connected(self):
        pc, dev = pipe()
        device = self.device_class(dev)
        self.addCleanup(device.stop)
        link = Link(pc)
        link.connect()
        return pc, dev, device, link

    def test_connect_reports_device_info(self):
        _, _, device, link = self.connected()
        self.assertEqual((link.info.keys, link.info.knobs, link.info.icon_width), (8, 2, 120))
        self.assertFalse(device.waiting)

    def test_icon_reaches_screen(self):
        _, _, device, link = self.connected()
        link.send_icon(5, icons.to_rgb565(Image.new("RGB", icons.ICON_SIZE, (255, 0, 0))))
        screen = device.render()
        self.assertEqual(screen.getpixel((120 + 60, 120 + 60)), (255, 0, 0))
        self.assertEqual(screen.getpixel((60, 60)), (0, 0, 0))

    def test_events_arrive(self):
        _, _, device, link = self.connected()
        device.key(3, True)
        device.knob_rotate(1, -2)
        device.knob_press(0, True)
        self.assertEqual(link.events.get(timeout=1), ("key", 3, True))
        self.assertEqual(link.events.get(timeout=1), ("knob", 1, p.KNOB_ROTATE, -2))
        self.assertEqual(link.events.get(timeout=1), ("knob", 0, p.KNOB_PRESS, 0))

    def test_lost_response_is_retried_without_running_twice(self):
        _, dev, device, link = self.connected()
        link.send_icon(0, icons.to_rgb565(Image.new("RGB", icons.ICON_SIZE, "white")))
        dropped = []

        def drop_first_ack(data):
            if not dropped:
                dropped.append(data)
                return b""
            return data

        dev.tamper = drop_first_ack
        link.request(p.ICON_BEGIN, struct.pack("<BII", 1, 28800, 0))
        link.request(p.ICON_DATA, struct.pack("<I", 0) + b"\x00" * 100)
        self.assertEqual(len(dropped), 1)

    def test_corrupted_request_is_retried(self):
        pc, _, device, link = self.connected()
        state = {"left": 1}

        def corrupt_once(data):
            if state["left"]:
                state["left"] -= 1
                return data[:-1] + bytes([data[-1] ^ 0xFF])
            return data

        pc.tamper = corrupt_once
        link.set_brightness(40)
        self.assertEqual(device.brightness, 40)

    def test_bad_icon_crc_keeps_screen(self):
        _, _, device, link = self.connected()
        link.request(p.ICON_BEGIN, struct.pack("<BII", 2, 28800, 0xDEADBEEF))
        for offset in range(0, 28800, p.ICON_CHUNK):
            link.request(p.ICON_DATA, struct.pack("<I", offset) + b"\xff" * min(p.ICON_CHUNK, 28800 - offset))
        with self.assertRaises(Nack) as caught:
            link.request(p.ICON_END, bytes([2]))
        self.assertEqual(caught.exception.code, p.ERR_ICON_CRC)
        self.assertEqual(device.render().getpixel((300, 60)), (0, 0, 0))

    def test_nack_codes(self):
        _, _, _, link = self.connected()
        cases = [
            (0x7F, b"", p.ERR_UNKNOWN_CMD),
            (p.SET_BRIGHTNESS, bytes([101]), p.ERR_FORMAT),
            (p.KNOB_VALUE, bytes([2, 50]), p.ERR_RANGE),
            (p.ICON_DATA, struct.pack("<I", 0) + b"\x00", p.ERR_ICON_ORDER),
        ]
        for cmd, payload, code in cases:
            with self.assertRaises(Nack) as caught:
                link.request(cmd, payload)
            self.assertEqual(caught.exception.code, code)

    def test_silent_device_is_reported_lost(self):
        _, dev, _, link = self.connected()
        dev.tamper = lambda data: b""
        with self.assertRaises(LinkError):
            link.request(p.PING)
        self.assertEqual(link.events.get(timeout=1), ("lost", link))

    def test_hello_after_restart_resets_device(self):
        pc, _, device, link = self.connected()
        link.request(p.ICON_BEGIN, struct.pack("<BII", 1, 28800, 0))
        link.close()
        second = Link(pc)
        second.connect()
        with self.assertRaises(Nack) as caught:
            second.request(p.ICON_DATA, struct.pack("<I", 0) + b"\x00")
        self.assertEqual(caught.exception.code, p.ERR_ICON_ORDER)


if __name__ == "__main__":
    unittest.main()
