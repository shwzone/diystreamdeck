import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from pynput.keyboard import Key

from deck import actions, config
from deck.app import App
from deck.fake import FakeDevice
from deck.transport import pipe


def wait_for(condition, timeout=5.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.02)
    return False


class AppTest(unittest.TestCase):
    device_class = FakeDevice

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = Path(self.dir.name) / "config.json"
        first = config.new_profile("하나")
        first["keys"][0] = {"icon": None, "label": "다음", "action": {"type": "device", "op": "profile_next"}}
        first["keys"][1] = {"icon": None, "label": "어둡게", "action": {"type": "device", "op": "brightness_down"}}
        first["knobs"] = [
            {"preset": "custom", "cw": {"type": "device", "op": "brightness_up"}, "ccw": {"type": "device", "op": "brightness_down"}},
            {"preset": "profile"},
        ]
        second = config.new_profile("둘")
        second["knobs"] = [{"preset": "none"}, {"preset": "profile"}]
        self.path.write_text(json.dumps({"brightness": 50, "profiles": [first, second]}), encoding="utf-8")
        pc, dev = pipe()
        self.device = self.device_class(dev)
        self.app = App(self.path, open_transport=lambda: pc)
        self.app.start()
        self.assertTrue(wait_for(lambda: self.app.status.startswith("연결됨")))

    def tearDown(self):
        self.app.stop()
        self.device.stop()
        self.dir.cleanup()

    def lit(self, key):
        return self.device.render().getpixel((key % 4 * 120 + 10, key // 4 * 120 + 30)) != (0, 0, 0)

    def test_connect_pushes_profile(self):
        self.assertTrue(self.lit(0))
        self.assertFalse(self.lit(7))
        self.assertEqual(self.device.brightness, 50)

    def test_key_switches_profile_and_redraws(self):
        self.device.key(0, True)
        self.assertTrue(wait_for(lambda: self.app.cfg["current"] == 1 and not self.lit(0)))
        self.assertEqual(config.load(self.path)["current"], 1)

    def test_key_release_does_nothing(self):
        self.device.key(0, False)
        time.sleep(0.3)
        self.assertEqual(self.app.cfg["current"], 0)

    def test_knob_runs_custom_and_profile_presets(self):
        self.device.knob_rotate(0, 2)
        self.assertTrue(wait_for(lambda: self.device.brightness == 70))
        self.device.knob_rotate(1, -1)
        self.assertTrue(wait_for(lambda: self.app.cfg["current"] == 1))
        self.device.knob_press(1, True)
        self.assertTrue(wait_for(lambda: self.app.cfg["current"] == 0))

    def test_keys_work_while_macro_waits(self):
        with mock.patch.object(actions, "hotkey") as pressed:
            self.app.inbox.put(("run", {"type": "macro", "steps": [{"delay": 3000}, {"keys": "ctrl+a"}]}))
            self.device.key(0, True)
            self.assertTrue(wait_for(lambda: self.app.cfg["current"] == 1, timeout=1.5))
            pressed.assert_not_called()

    def test_macros_run_one_after_another(self):
        with mock.patch.object(actions, "hotkey") as pressed:
            first = {"type": "macro", "steps": [{"keys": "a"}, {"delay": 150}, {"keys": "b"}]}
            second = {"type": "macro", "steps": [{"keys": "c"}]}
            self.app.inbox.put(("run", first))
            self.app.inbox.put(("run", second))
            self.assertTrue(wait_for(lambda: pressed.call_count == 3))
            self.assertEqual([call.args[0] for call in pressed.call_args_list], ["a", "b", "c"])

    def test_broken_macro_step_does_not_stop_later_macros(self):
        with mock.patch.object(actions, "hotkey", side_effect=[ValueError("모르는 키"), None]) as pressed:
            with mock.patch.object(actions.traceback, "print_exc"):
                self.app.inbox.put(("run", {"type": "macro", "steps": [{"keys": "nope"}]}))
                self.app.inbox.put(("run", {"type": "macro", "steps": [{"keys": "a"}]}))
                self.assertTrue(wait_for(lambda: pressed.call_count == 2))

    def test_stop_cancels_waiting_macro(self):
        with mock.patch.object(actions, "hotkey") as pressed:
            self.app.inbox.put(("run", {"type": "macro", "steps": [{"delay": 300}, {"keys": "a"}]}))
            time.sleep(0.1)
            self.app.macros.stop()
            time.sleep(0.5)
            pressed.assert_not_called()

    def test_reconnects_after_device_goes_silent(self):
        device_end = self.device._transport
        device_end.tamper = lambda data: b""
        self.assertTrue(wait_for(lambda: not self.app.status.startswith("연결됨"), timeout=8))
        device_end.tamper = None
        self.assertTrue(wait_for(lambda: self.app.status.startswith("연결됨") and self.lit(0), timeout=8))


class ActionParsingTest(unittest.TestCase):
    def test_hotkey(self):
        keys = actions.parse_hotkey("Ctrl + Shift+s")
        self.assertEqual(keys[:2], [Key.ctrl, Key.shift])
        self.assertEqual(keys[2].vk, 0x53)
        self.assertEqual(actions.parse_hotkey("win+f5"), [Key.cmd, Key.f5])
        with self.assertRaises(ValueError):
            actions.parse_hotkey("ctrl+nope")

    def test_macro_roundtrip(self):
        text = "keys ctrl+c\ndelay 200\ntext 안녕 하세요"
        steps = actions.parse_macro(text)
        self.assertEqual(steps, [{"keys": "ctrl+c"}, {"delay": 200}, {"text": "안녕 하세요"}])
        self.assertEqual(actions.format_macro(steps), text)

    def test_config_normalize_pads(self):
        cfg = config.normalize({"profiles": [{"name": "a", "keys": [{"label": "x"}]}], "current": 9})
        self.assertEqual(len(cfg["profiles"][0]["keys"]), 8)
        self.assertEqual(len(cfg["profiles"][0]["knobs"]), 2)
        self.assertEqual(cfg["current"], 0)


if __name__ == "__main__":
    unittest.main()
