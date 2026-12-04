import queue
import struct
import threading
import time
import zlib
from dataclasses import dataclass

from . import protocol as p

RESPONSE_TIMEOUT = 0.2
ATTEMPTS = 3
PING_INTERVAL = 1.0


class LinkError(Exception):
    pass


class Nack(LinkError):
    def __init__(self, code: int):
        super().__init__(f"NACK 0x{code:02X}")
        self.code = code


@dataclass(frozen=True)
class DeviceInfo:
    protocol: int
    firmware: tuple[int, int, int]
    keys: int
    knobs: int
    icon_width: int
    icon_height: int


class Link:
    def __init__(self, transport, events=None):
        self._transport = transport
        self._parser = p.Parser()
        self._responses = queue.Queue()
        self._lock = threading.Lock()
        self._seq = 0
        self._last_request = time.monotonic()
        self._closed = False
        self.events = events or queue.Queue()
        self.info = None
        threading.Thread(target=self._read_loop, daemon=True).start()

    def connect(self) -> DeviceInfo:
        payload = self.request(p.HELLO, expect=p.INFO).payload
        if len(payload) != 10:
            raise LinkError("INFO 형식 오류")
        version, a, b, c, keys, knobs, width, height = struct.unpack("<BBBBBBHH", payload)
        if version != p.PROTOCOL_VERSION:
            raise LinkError(f"프로토콜 버전이 다릅니다 (기기 {version}, PC {p.PROTOCOL_VERSION})")
        self.info = DeviceInfo(version, (a, b, c), keys, knobs, width, height)
        threading.Thread(target=self._ping_loop, daemon=True).start()
        return self.info

    def request(self, cmd: int, payload: bytes = b"", expect: int = p.ACK) -> p.Packet:
        with self._lock:
            if self._closed:
                raise LinkError("연결이 끊겼습니다")
            self._seq = (self._seq + 1) & 0xFF
            frame = p.encode(cmd, self._seq, payload)
            while not self._responses.empty():
                self._responses.get_nowait()
            for _ in range(ATTEMPTS):
                self._last_request = time.monotonic()
                try:
                    self._transport.write(frame)
                except Exception as error:
                    self._lose()
                    raise LinkError(str(error)) from error
                deadline = time.monotonic() + RESPONSE_TIMEOUT
                while (left := deadline - time.monotonic()) > 0:
                    try:
                        packet = self._responses.get(timeout=left)
                    except queue.Empty:
                        break
                    if packet.seq != self._seq:
                        continue
                    if packet.cmd == p.NACK:
                        raise Nack(packet.payload[0] if packet.payload else 0)
                    if packet.cmd == expect:
                        return packet
            self._lose()
            raise LinkError("응답이 없습니다")

    def send_icon(self, key: int, data: bytes) -> None:
        self.request(p.ICON_BEGIN, struct.pack("<BII", key, len(data), zlib.crc32(data)))
        for offset in range(0, len(data), p.ICON_CHUNK):
            self.request(p.ICON_DATA, struct.pack("<I", offset) + data[offset : offset + p.ICON_CHUNK])
        self.request(p.ICON_END, bytes([key]))

    def set_knob_value(self, knob: int, value: int | None) -> None:
        self.request(p.KNOB_VALUE, bytes([knob, p.KNOB_HIDE if value is None else max(0, min(100, value))]))

    def set_brightness(self, value: int) -> None:
        self.request(p.SET_BRIGHTNESS, bytes([max(0, min(100, value))]))

    def close(self) -> None:
        self._closed = True
        self._transport.close()

    def _lose(self) -> None:
        if not self._closed:
            self._closed = True
            self.events.put(("lost", self))

    def _read_loop(self) -> None:
        while not self._closed:
            try:
                data = self._transport.read()
            except Exception:
                self._lose()
                return
            for packet in self._parser.feed(data):
                if packet.cmd == p.KEY_EVENT and len(packet.payload) == 2:
                    self.events.put(("key", packet.payload[0], bool(packet.payload[1])))
                elif packet.cmd == p.KNOB_EVENT and len(packet.payload) == 3:
                    knob, kind, delta = struct.unpack("<BBb", packet.payload)
                    self.events.put(("knob", knob, kind, delta))
                else:
                    self._responses.put(packet)

    def _ping_loop(self) -> None:
        while not self._closed:
            time.sleep(0.1)
            if time.monotonic() - self._last_request >= PING_INTERVAL:
                try:
                    self.request(p.PING)
                except LinkError:
                    return
