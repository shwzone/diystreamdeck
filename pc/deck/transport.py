import queue

import serial
from serial.tools import list_ports

ESPRESSIF_VID = 0x303A


class SerialTransport:
    def __init__(self, port: str):
        self._serial = serial.Serial(port, 115200, timeout=0.05, write_timeout=1)

    def read(self) -> bytes:
        return self._serial.read(self._serial.in_waiting or 1)

    def write(self, data: bytes) -> None:
        self._serial.write(data)

    def close(self) -> None:
        self._serial.close()


class PipeEnd:
    def __init__(self):
        self._rx = queue.Queue()
        self.peer = None
        self.tamper = None

    def read(self) -> bytes:
        try:
            return self._rx.get(timeout=0.05)
        except queue.Empty:
            return b""

    def write(self, data: bytes) -> None:
        if self.tamper:
            data = self.tamper(data)
        if data:
            self.peer._rx.put(bytes(data))

    def close(self) -> None:
        pass


def pipe() -> tuple[PipeEnd, PipeEnd]:
    a, b = PipeEnd(), PipeEnd()
    a.peer, b.peer = b, a
    return a, b


def find_port() -> str | None:
    for port in list_ports.comports():
        if port.vid == ESPRESSIF_VID:
            return port.device
    return None
