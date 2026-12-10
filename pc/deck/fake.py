import os
import struct
import subprocess
import threading
import time
import zlib
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance

from . import icons
from . import protocol as p

KEYS = 8
KNOBS = 2
SCREEN = (480, 320)
CELL = 120
STRIP_TOP = 240
IDLE_TIMEOUT = 3.0
FIRMWARE = (0, 1, 0)
HOST_START_TIMEOUT = 20.0
HOST_RECORD_MAX = 1024
HOST_FIRST_RECORD = ("W", b"\x01")


class DeviceView:
    def __init__(self):
        self._lock = threading.Lock()
        self.waiting = True
        self.dirty = True
        self._clear_screen()

    def _clear_screen(self) -> None:
        self._screen = Image.new("RGB", SCREEN, "black")
        self.knob_values = [None] * KNOBS
        self.brightness = 100

    def _draw_icon(self, key: int, rgb565: bytes) -> None:
        self._screen.paste(icons.from_rgb565(rgb565), (key % 4 * CELL, key // 4 * CELL))

    def _event(self, cmd: int, payload: bytes) -> None:
        raise NotImplementedError

    def key(self, key: int, down: bool) -> None:
        self._event(p.KEY_EVENT, bytes([key, int(down)]))

    def knob_rotate(self, knob: int, delta: int) -> None:
        self._event(p.KNOB_EVENT, struct.pack("<BBb", knob, p.KNOB_ROTATE, delta))

    def knob_press(self, knob: int, down: bool) -> None:
        self._event(p.KNOB_EVENT, bytes([knob, p.KNOB_PRESS if down else p.KNOB_RELEASE, 0]))

    def render(self) -> Image.Image:
        with self._lock:
            self.dirty = False
            if self.waiting:
                image = Image.new("RGB", SCREEN, "black")
                ImageDraw.Draw(image).text((240, 160), "PC 연결 대기", font=icons.font(24), fill="#888888", anchor="mm")
                return image
            image = self._screen.copy()
            draw = ImageDraw.Draw(image)
            for knob, value in enumerate(self.knob_values):
                if value is None:
                    continue
                top = STRIP_TOP + 8 + knob * 36
                draw.rectangle((16, top + 6, 376, top + 22), fill="#2a2a2a")
                draw.rectangle((16, top + 6, 16 + 360 * value // 100, top + 22), fill="#4aa3ff")
                draw.text((464, top + 14), str(value), font=icons.font(22), fill="white", anchor="rm")
            return ImageEnhance.Brightness(image).enhance(self.brightness / 100)


class FakeDevice(DeviceView):
    def __init__(self, transport):
        super().__init__()
        self._transport = transport
        self._parser = p.Parser()
        self._seq = 0
        self._running = True
        self._last_rx = time.monotonic()
        self._transfer = None
        self._last = None
        threading.Thread(target=self._loop, daemon=True).start()

    def _reset(self) -> None:
        self._clear_screen()
        self._transfer = None
        self._last = None

    def stop(self) -> None:
        self._running = False

    def _event(self, cmd: int, payload: bytes) -> None:
        with self._lock:
            self._seq = (self._seq + 1) & 0xFF
            seq = self._seq
        self._transport.write(p.encode(cmd, seq, payload))

    def _loop(self) -> None:
        while self._running:
            for packet in self._parser.feed(self._transport.read()):
                with self._lock:
                    self._last_rx = time.monotonic()
                    self.waiting = False
                    self.dirty = True
                    self._handle(packet)
            if not self.waiting and time.monotonic() - self._last_rx > IDLE_TIMEOUT:
                with self._lock:
                    self.waiting = True
                    self.dirty = True

    def _reply(self, packet: p.Packet, cmd: int = p.ACK, payload: bytes = b"") -> None:
        frame = p.encode(cmd, packet.seq, payload)
        self._last = (packet.cmd, packet.seq, frame)
        self._transport.write(frame)

    def _nack(self, packet: p.Packet, code: int) -> None:
        self._reply(packet, p.NACK, bytes([code]))

    def _handle(self, packet: p.Packet) -> None:
        cmd, data = packet.cmd, packet.payload
        if cmd == p.HELLO:
            self._reset()
            info = struct.pack("<BBBBBBHH", p.PROTOCOL_VERSION, *FIRMWARE, KEYS, KNOBS, *icons.ICON_SIZE)
            return self._reply(packet, p.INFO, info)
        if self._last and self._last[:2] == (cmd, packet.seq):
            return self._transport.write(self._last[2])
        if cmd == p.PING:
            return self._reply(packet)
        if cmd == p.ICON_BEGIN:
            if len(data) != 9:
                return self._nack(packet, p.ERR_FORMAT)
            key, total, crc = struct.unpack("<BII", data)
            if key >= KEYS:
                return self._nack(packet, p.ERR_RANGE)
            if total != icons.ICON_SIZE[0] * icons.ICON_SIZE[1] * 2:
                return self._nack(packet, p.ERR_FORMAT)
            self._transfer = (key, total, crc, bytearray())
            return self._reply(packet)
        if cmd == p.ICON_DATA:
            if len(data) < 5:
                return self._nack(packet, p.ERR_FORMAT)
            offset = struct.unpack_from("<I", data)[0]
            if not self._transfer or offset != len(self._transfer[3]) or offset + len(data) - 4 > self._transfer[1]:
                return self._nack(packet, p.ERR_ICON_ORDER)
            self._transfer[3].extend(data[4:])
            return self._reply(packet)
        if cmd == p.ICON_END:
            if len(data) != 1:
                return self._nack(packet, p.ERR_FORMAT)
            if not self._transfer or self._transfer[0] != data[0]:
                return self._nack(packet, p.ERR_ICON_ORDER)
            key, total, crc, buffer = self._transfer
            self._transfer = None
            if len(buffer) != total or zlib.crc32(buffer) != crc:
                return self._nack(packet, p.ERR_ICON_CRC)
            self._draw_icon(key, bytes(buffer))
            return self._reply(packet)
        if cmd == p.KNOB_VALUE:
            if len(data) != 2 or (data[1] > 100 and data[1] != p.KNOB_HIDE):
                return self._nack(packet, p.ERR_FORMAT)
            if data[0] >= KNOBS:
                return self._nack(packet, p.ERR_RANGE)
            self.knob_values[data[0]] = None if data[1] == p.KNOB_HIDE else data[1]
            return self._reply(packet)
        if cmd == p.SET_BRIGHTNESS:
            if len(data) != 1 or data[0] > 100:
                return self._nack(packet, p.ERR_FORMAT)
            self.brightness = data[0]
            return self._reply(packet)
        self._nack(packet, p.ERR_UNKNOWN_CMD)


def host_command() -> list[str]:
    binary = Path(__file__).resolve().parents[2] / "firmware" / "build" / "deck_host"
    if os.name != "nt":
        return [str(binary)]
    return ["wsl.exe", "-e", f"/mnt/{binary.drive[0].lower()}{binary.as_posix()[2:]}"]


class CDevice(DeviceView):
    def __init__(self, transport, command=None):
        super().__init__()
        self._transport = transport
        self._tx_lock = threading.Lock()
        self._running = True
        self._started = threading.Event()
        self._healthy = False
        self._proc = subprocess.Popen(
            command or host_command(),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        threading.Thread(target=self._pump_out, daemon=True).start()
        if not self._started.wait(HOST_START_TIMEOUT) or not self._healthy:
            self._proc.kill()
            self._close_stdin()
            raise RuntimeError("C 기기를 시작하지 못했다. firmware 폴더에서 make를 먼저 돌린다")
        threading.Thread(target=self._pump_in, daemon=True).start()

    def stop(self) -> None:
        self._running = False
        self._close_stdin()
        try:
            self._proc.wait(5)
        except subprocess.TimeoutExpired:
            self._proc.kill()

    def _close_stdin(self) -> None:
        with self._tx_lock:
            try:
                self._proc.stdin.close()
            except OSError:
                pass

    def _record(self) -> tuple[str, bytes] | None:
        header = self._proc.stdout.read(3)
        if len(header) < 3:
            return None
        return chr(header[0]), self._proc.stdout.read(header[1] | header[2] << 8)

    def _send(self, kind: bytes, body: bytes) -> None:
        with self._tx_lock:
            try:
                self._proc.stdin.write(kind + struct.pack("<H", len(body)) + body)
                self._proc.stdin.flush()
            except (OSError, ValueError):
                self._running = False

    def _event(self, cmd: int, payload: bytes) -> None:
        self._send(b"K" if cmd == p.KEY_EVENT else b"N", payload)

    def _pump_in(self) -> None:
        while self._running:
            data = self._transport.read()
            for start in range(0, len(data), HOST_RECORD_MAX):
                self._send(b"D", data[start : start + HOST_RECORD_MAX])

    def _pump_out(self) -> None:
        record = self._record()
        self._healthy = record == HOST_FIRST_RECORD
        self._started.set()
        while self._healthy and record:
            self._apply(*record)
            record = self._record()
        self._proc.stdout.close()
        self._proc.wait()

    def _apply(self, kind: str, body: bytes) -> None:
        if kind == "D":
            self._transport.write(body)
            return
        with self._lock:
            self.dirty = True
            if kind == "I":
                self._draw_icon(body[0], body[1:])
            elif kind == "V":
                self.knob_values[body[0]] = None if body[1] == p.KNOB_HIDE else body[1]
            elif kind == "B":
                self.brightness = body[0]
            elif kind == "W":
                self.waiting = bool(body[0])
            elif kind == "Z":
                self._clear_screen()
