import ctypes
import os
import queue
import re
import shlex
import subprocess
import threading
import traceback

from pynput.keyboard import Controller as Keyboard
from pynput.keyboard import Key, KeyCode
from pynput.mouse import Controller as Mouse

_keyboard = Keyboard()
_mouse = Mouse()
_user32 = ctypes.WinDLL("user32")

MODIFIERS = {"ctrl": Key.ctrl, "shift": Key.shift, "alt": Key.alt, "win": Key.cmd}
NAMED = {
    "enter": Key.enter, "esc": Key.esc, "tab": Key.tab, "space": Key.space, "backspace": Key.backspace,
    "delete": Key.delete, "insert": Key.insert, "home": Key.home, "end": Key.end,
    "pageup": Key.page_up, "pagedown": Key.page_down,
    "up": Key.up, "down": Key.down, "left": Key.left, "right": Key.right, "printscreen": Key.print_screen,
    **{f"f{n}": getattr(Key, f"f{n}") for n in range(1, 21)},
}
MEDIA = {
    "play_pause": Key.media_play_pause, "next": Key.media_next, "prev": Key.media_previous,
    "mute": Key.media_volume_mute, "vol_up": Key.media_volume_up, "vol_down": Key.media_volume_down,
}


def parse_hotkey(text: str) -> list:
    keys = []
    for token in text.lower().replace(" ", "").split("+"):
        if token in MODIFIERS:
            keys.append(MODIFIERS[token])
        elif token in NAMED:
            keys.append(NAMED[token])
        elif len(token) == 1:
            vk = _user32.VkKeyScanW(ord(token)) & 0xFF
            if vk == 0xFF:
                raise ValueError(f"누를 수 없는 키: {token}")
            keys.append(KeyCode.from_vk(vk))
        else:
            raise ValueError(f"모르는 키: {token}")
    return keys


def hotkey(text: str) -> None:
    keys = parse_hotkey(text)
    for key in keys:
        _keyboard.press(key)
    for key in reversed(keys):
        _keyboard.release(key)


def parse_macro(text: str) -> list[dict]:
    steps = []
    for line in text.splitlines():
        kind, _, rest = line.strip().partition(" ")
        if not kind:
            continue
        if kind == "delay":
            steps.append({"delay": int(rest)})
        elif kind in ("keys", "text"):
            steps.append({kind: rest})
        else:
            raise ValueError(f"모르는 매크로 줄: {line}")
    return steps


def format_macro(steps: list[dict]) -> str:
    return "\n".join(f"{kind} {value}" for step in steps for kind, value in step.items())


class MacroRunner:
    def __init__(self):
        self._queue = queue.Queue()
        self._stopped = threading.Event()
        threading.Thread(target=self._loop, daemon=True).start()

    def submit(self, steps: list[dict]) -> None:
        self._queue.put(steps)

    def stop(self) -> None:
        self._stopped.set()
        self._queue.put(None)

    def _loop(self) -> None:
        while (steps := self._queue.get()) is not None:
            try:
                self._play(steps)
            except Exception:
                traceback.print_exc()

    def _play(self, steps: list[dict]) -> None:
        for step in steps:
            if self._stopped.is_set():
                return
            if "delay" in step:
                self._stopped.wait(step["delay"] / 1000)
            elif "keys" in step:
                hotkey(step["keys"])
            elif "text" in step:
                _keyboard.type(step["text"])


def run(action: dict | None, app) -> None:
    if not action:
        return
    kind = action.get("type")
    if kind == "launch":
        subprocess.Popen([action["path"], *shlex.split(action.get("args") or "", posix=False)])
    elif kind == "open":
        target = action["target"].strip()
        if not os.path.exists(target) and re.fullmatch(r"[\w-]+(\.[\w-]+)+(/\S*)?", target):
            target = "https://" + target
        os.startfile(target)
    elif kind == "hotkey":
        hotkey(action["keys"])
    elif kind == "text":
        _keyboard.type(action["text"])
    elif kind == "macro":
        app.macros.submit(action["steps"])
    elif kind == "media":
        if action["key"] == "lock":
            _user32.LockWorkStation()
        else:
            _keyboard.tap(MEDIA[action["key"]])
    elif kind == "command":
        subprocess.Popen(action["command"], shell=True)
    elif kind == "device":
        app.device_op(action["op"], action.get("value"))
    else:
        raise ValueError(f"모르는 동작: {kind}")


def _endpoint(kind: str):
    from pycaw.pycaw import AudioUtilities

    device = AudioUtilities.GetMicrophone() if kind == "mic_volume" else AudioUtilities.GetSpeakers()
    return device.EndpointVolume


def _sessions(process: str):
    from pycaw.pycaw import AudioUtilities

    name = (process or "").lower()
    return [s.SimpleAudioVolume for s in AudioUtilities.GetAllSessions() if s.Process and s.Process.name().lower() == name]


def _nudge(current: float, delta: int, step: int) -> float:
    return max(0.0, min(1.0, round(current * 100 + delta * step) / 100))


def knob_value(knob: dict) -> int | None:
    preset = knob.get("preset")
    if preset in ("system_volume", "mic_volume"):
        return round(_endpoint(preset).GetMasterVolumeLevelScalar() * 100)
    if preset == "app_volume":
        sessions = _sessions(knob.get("process"))
        return round(sessions[0].GetMasterVolume() * 100) if sessions else None
    return None


def knob_turn(knob: dict, delta: int, app) -> None:
    preset = knob.get("preset")
    step = int(knob.get("step", 2))
    if preset in ("system_volume", "mic_volume"):
        endpoint = _endpoint(preset)
        endpoint.SetMasterVolumeLevelScalar(_nudge(endpoint.GetMasterVolumeLevelScalar(), delta, step), None)
    elif preset == "app_volume":
        for session in _sessions(knob.get("process")):
            session.SetMasterVolume(_nudge(session.GetMasterVolume(), delta, step), None)
    elif preset == "scroll":
        _mouse.scroll(0, delta)
    elif preset == "zoom":
        with _keyboard.pressed(Key.ctrl):
            _mouse.scroll(0, delta)
    elif preset == "media":
        for _ in range(abs(delta)):
            _keyboard.tap(MEDIA["next" if delta > 0 else "prev"])
    elif preset == "profile":
        app.device_op("profile_next" if delta > 0 else "profile_prev")
    elif preset == "custom":
        for _ in range(abs(delta)):
            run(knob.get("cw" if delta > 0 else "ccw"), app)


def knob_press(knob: dict, app) -> None:
    preset = knob.get("preset")
    if preset in ("system_volume", "mic_volume"):
        endpoint = _endpoint(preset)
        endpoint.SetMute(not endpoint.GetMute(), None)
    elif preset == "app_volume":
        for session in _sessions(knob.get("process")):
            session.SetMute(not session.GetMute(), None)
    elif preset == "zoom":
        hotkey("ctrl+0")
    elif preset == "media":
        _keyboard.tap(MEDIA["play_pause"])
    elif preset == "profile":
        app.device_op("profile_set", 0)
    elif preset == "custom":
        run(knob.get("press"), app)
