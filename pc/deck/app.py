import json
import queue
import threading
import traceback
from pathlib import Path

from . import actions, config, icons
from . import protocol as p
from .link import Link, LinkError
from .transport import SerialTransport, find_port

RETRY_INTERVAL = 1.0


class App:
    def __init__(self, path, open_transport=None):
        self.path = path
        self.cfg = config.load(path)
        config.backup(path)
        self.icon_dir = path.parent / "icons"
        for profile in self.cfg["profiles"]:
            for key in profile["keys"]:
                if key["icon"] and Path(key["icon"]).parent == self.icon_dir:
                    key["icon"] = Path(key["icon"]).name
        self.inbox = queue.Queue()
        self.macros = actions.MacroRunner()
        self.status = "연결 대기"
        self.info = None
        self.knob_values = [None] * config.KNOBS
        self.on_status = lambda: None
        self.on_knobs = lambda: None
        self.on_config = lambda: None
        self._open_transport = open_transport or self._open_serial
        self._link = None
        self._sent = {}
        self._rendered = {}
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._running = False
        self.inbox.put(("stop",))
        self.macros.stop()

    @property
    def online(self) -> bool:
        return self._link is not None

    @property
    def profile(self) -> dict:
        return self.cfg["profiles"][self.cfg["current"]]

    def save(self) -> None:
        config.save(self.path, self.cfg)
        self.inbox.put(("reload",))

    def reconnect(self) -> None:
        self.inbox.put(("reconnect",))

    def device_op(self, op: str, value=None) -> None:
        count = len(self.cfg["profiles"])
        if op == "profile_next":
            self.cfg["current"] = (self.cfg["current"] + 1) % count
        elif op == "profile_prev":
            self.cfg["current"] = (self.cfg["current"] - 1) % count
        elif op == "profile_set":
            self.cfg["current"] = max(0, min(count - 1, int(value or 0)))
        elif op in ("brightness_up", "brightness_down"):
            step = 10 if op == "brightness_up" else -10
            self.cfg["brightness"] = max(0, min(100, self.cfg["brightness"] + step))
        else:
            raise ValueError(f"모르는 기기 동작: {op}")
        self.save()
        self.on_config()

    def _open_serial(self):
        port = self.cfg.get("port") or find_port()
        return SerialTransport(port) if port else None

    def _set_status(self, text: str) -> None:
        if text != self.status:
            self.status = text
            self.on_status()

    def _loop(self) -> None:
        import comtypes

        comtypes.CoInitialize()
        while self._running:
            if self._link is None:
                self._connect()
            try:
                event = self.inbox.get(timeout=RETRY_INTERVAL)
            except queue.Empty:
                continue
            try:
                self._handle(event)
            except LinkError:
                self._drop()
            except Exception:
                traceback.print_exc()

    def _connect(self) -> None:
        link = None
        try:
            transport = self._open_transport()
            if transport is None:
                return self._set_status("기기를 찾지 못했습니다")
            link = Link(transport, self.inbox)
            self.info = link.connect()
            self._link = link
            self._sent = {}
            self._push()
            self._set_status("연결됨")
        except (LinkError, OSError) as error:
            if link:
                link.close()
            self._link = None
            self._set_status(f"연결 실패: {error}")

    def _drop(self) -> None:
        if self._link:
            self._link.close()
            self._link = None
        self._set_status("연결 대기")

    def _push(self) -> None:
        if self._sent.get("brightness") != self.cfg["brightness"]:
            self._link.set_brightness(self.cfg["brightness"])
            self._sent["brightness"] = self.cfg["brightness"]
        for index, key in enumerate(self.profile["keys"]):
            signature = json.dumps([key.get("icon"), key.get("label"), key.get("action")], sort_keys=True)
            data = self._rendered.get(signature)
            if data is None:
                if len(self._rendered) > 64:
                    self._rendered.clear()
                data = self._rendered[signature] = icons.to_rgb565(icons.render(key, self.icon_dir))
            if self._sent.get(index) != data:
                self._link.send_icon(index, data)
                self._sent[index] = data
        for index in range(len(self.profile["knobs"])):
            self._push_knob(index)

    def _push_knob(self, index: int) -> None:
        try:
            value = actions.knob_value(self.profile["knobs"][index])
        except Exception:
            traceback.print_exc()
            value = None
        self._link.set_knob_value(index, value)
        if self.knob_values[index] != value:
            self.knob_values[index] = value
            self.on_knobs()

    def _handle(self, event: tuple) -> None:
        kind = event[0]
        if kind == "lost":
            if event[1] is self._link:
                self._drop()
        elif kind == "reconnect":
            self._drop()
        elif kind == "run":
            actions.run(event[1], self)
        elif kind == "reload":
            if self._link:
                self._push()
        elif kind == "key" and self._link:
            _, key, down = event
            if down and key < len(self.profile["keys"]):
                actions.run(self.profile["keys"][key].get("action"), self)
        elif kind == "knob" and self._link:
            _, index, what, delta = event
            if index >= len(self.profile["knobs"]):
                return
            knob = self.profile["knobs"][index]
            if what == p.KNOB_ROTATE:
                actions.knob_turn(knob, delta, self)
            elif what == p.KNOB_PRESS:
                actions.knob_press(knob, self)
            else:
                return
            self._push_knob(index)
