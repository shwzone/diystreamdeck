import struct
import time
from dataclasses import dataclass

SOF = 0xAA
MAX_PAYLOAD = 1024
ICON_CHUNK = 1016
PROTOCOL_VERSION = 0
RX_GAP = 0.1

HELLO = 0x01
PING = 0x02
ICON_BEGIN = 0x10
ICON_DATA = 0x11
ICON_END = 0x12
KNOB_VALUE = 0x20
SET_BRIGHTNESS = 0x21
INFO = 0x81
KEY_EVENT = 0x90
KNOB_EVENT = 0x91
ACK = 0xF0
NACK = 0xF1

ERR_UNKNOWN_CMD = 0x01
ERR_FORMAT = 0x02
ERR_RANGE = 0x03
ERR_ICON_ORDER = 0x04
ERR_ICON_CRC = 0x05

KNOB_ROTATE = 0
KNOB_PRESS = 1
KNOB_RELEASE = 2
KNOB_HIDE = 255


@dataclass(frozen=True)
class Packet:
    cmd: int
    seq: int
    payload: bytes = b""


def crc16(data: bytes) -> int:
    crc = 0xFFFF
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021 if crc & 0x8000 else crc << 1) & 0xFFFF
    return crc


def encode(cmd: int, seq: int, payload: bytes = b"") -> bytes:
    if len(payload) > MAX_PAYLOAD:
        raise ValueError("payload too long")
    body = struct.pack("<HBB", len(payload), cmd, seq & 0xFF) + payload
    return bytes([SOF]) + body + struct.pack("<H", crc16(body))


class Parser:
    def __init__(self, clock=time.monotonic):
        self._buf = bytearray()
        self._clock = clock
        self._last = 0.0

    def feed(self, data: bytes) -> list[Packet]:
        now = self._clock()
        if self._buf and now - self._last > RX_GAP:
            self._buf.clear()
        self._last = now
        self._buf += data
        packets = []
        while True:
            start = self._buf.find(SOF)
            if start < 0:
                self._buf.clear()
                break
            del self._buf[:start]
            if len(self._buf) < 3:
                break
            length = self._buf[1] | self._buf[2] << 8
            if length > MAX_PAYLOAD:
                del self._buf[0]
                continue
            total = length + 7
            if len(self._buf) < total:
                break
            body = bytes(self._buf[1 : total - 2])
            if crc16(body) != self._buf[total - 2] | self._buf[total - 1] << 8:
                del self._buf[0]
                continue
            packets.append(Packet(body[2], body[3], body[4:]))
            del self._buf[:total]
        return packets
