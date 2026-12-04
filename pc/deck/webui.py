import base64
import ctypes
from ctypes import wintypes
import hashlib
import io
import json
import os
import threading
import time
import zipfile
from pathlib import Path

import pystray
import webview
from PIL import Image, ImageDraw
from serial.tools import list_ports
from webview.dom import DOMEventHandler

from . import config, icons

WEB = Path(__file__).parent / "web"
VERSION = "0.1.0"
IMAGE_TYPES = ("이미지 (*.png;*.jpg;*.jpeg;*.bmp;*.gif;*.ico;*.webp)", "모든 파일 (*.*)")
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".bmp", ".gif", ".ico", ".webp"}
UNLOAD_AFTER = 300


def png_url(data: bytes) -> str:
    return "data:image/png;base64," + base64.b64encode(data).decode()


class Library:
    def __init__(self, folder: Path):
        self.folder = folder

    def items(self) -> list[dict]:
        try:
            entries = [(entry.stat(), entry.name) for entry in os.scandir(self.folder) if entry.name.endswith(".png")]
        except FileNotFoundError:
            return []
        return [{"id": name, "name": name[:-4].rsplit("-", 1)[0], "bytes": stat.st_size} for stat, name in sorted(entries, key=lambda item: item[0].st_mtime)]

    def add(self, image: Image.Image, name: str) -> dict:
        image = image.convert("RGBA")
        image.thumbnail(icons.ICON_SIZE, Image.LANCZOS)
        buffer = io.BytesIO()
        image.save(buffer, "PNG", optimize=True)
        data = buffer.getvalue()
        digest = hashlib.sha1(data).hexdigest()[:10]
        self.folder.mkdir(parents=True, exist_ok=True)
        existing = next(self.folder.glob(f"*-{digest}.png"), None)
        if existing:
            return self._item(existing)
        safe = "".join(c for c in name if c not in '\\/:*?"<>|').strip() or "icon"
        path = self.folder / f"{safe}-{digest}.png"
        path.write_bytes(data)
        return self._item(path)

    def add_file(self, source: Path) -> dict | None:
        try:
            with Image.open(source) as image:
                return self.add(image, source.stem)
        except OSError:
            return None

    def remove(self, name: str) -> None:
        target = self.folder / Path(name).name
        if target.is_file():
            target.unlink()

    def _item(self, path: Path) -> dict:
        return {"id": path.name, "name": path.stem.rsplit("-", 1)[0], "bytes": path.stat().st_size}

    def thumbs(self, names: list[str]) -> dict[str, str]:
        found = {}
        for name in names:
            try:
                found[name] = png_url((self.folder / Path(name).name).read_bytes())
            except OSError:
                continue
        return found


class Api:
    def __init__(self, app, fake=None):
        self._app = app
        self._fake = fake
        self._window = None
        self._library = Library(app.icon_dir)

    def get_state(self) -> dict:
        app = self._app
        info = app.info
        return {
            "brightness": app.cfg["brightness"],
            "current": app.cfg["current"],
            "profiles": app.cfg["profiles"],
            "status": app.status,
            "online": app.online,
            "knob_values": app.knob_values,
            "fake": self._fake is not None,
            "icons": self._library.items(),
            "backups": self.list_backups(),
            "device": {
                "port": app.cfg.get("port"),
                "info": info and {
                    "firmware": "%d.%d.%d" % info.firmware,
                    "protocol": info.protocol,
                    "keys": info.keys,
                    "knobs": info.knobs,
                    "icon": f"{info.icon_width} × {info.icon_height}",
                },
            },
            "app": {"config_path": str(app.path), "version": VERSION},
        }

    def save(self, data: dict) -> None:
        app = self._app
        app.cfg = config.normalize({**app.cfg, **data})
        app.save()

    def render_key(self, key: dict) -> str:
        buffer = io.BytesIO()
        icons.render(key, self._app.icon_dir).save(buffer, "PNG")
        return png_url(buffer.getvalue())

    def list_ports(self) -> list[str]:
        return [port.device for port in list_ports.comports()]

    def icon_thumbs(self, names: list[str]) -> dict[str, str]:
        return self._library.thumbs(names)

    def add_icons(self) -> list[dict]:
        chosen = self._window.create_file_dialog(webview.FileDialog.OPEN, allow_multiple=True, file_types=IMAGE_TYPES)
        for source in chosen or ():
            self._library.add_file(Path(source))
        return self._library.items()

    def remove_icons(self, names: list[str]) -> list[dict]:
        for name in names:
            self._library.remove(name)
        return self._library.items()

    def describe_file(self, path: str) -> dict:
        source = Path(path)
        if source.suffix.lower() in IMAGE_SUFFIXES:
            return {"kind": "image", "name": source.stem, "icon": self._library.add_file(source)}
        return {"kind": "launch" if source.suffix.lower() == ".exe" else "open", "name": source.stem, "icon": None}

    def pick_file(self, kind: str) -> str | None:
        chosen = self._window.create_file_dialog(webview.FileDialog.OPEN)
        return chosen[0] if chosen else None

    def run_action(self, action: dict) -> None:
        self._app.inbox.put(("run", action))

    def set_port(self, port: str | None) -> None:
        self._app.cfg["port"] = port
        self._app.save()
        self._app.reconnect()

    def reconnect(self) -> None:
        self._app.reconnect()

    def open_config_dir(self) -> None:
        self._app.path.parent.mkdir(parents=True, exist_ok=True)
        os.startfile(self._app.path.parent)

    def list_backups(self) -> list[dict]:
        found = []
        for path in config.backups(self._app.path):
            stamp = time.strptime(path.stem.removeprefix("config-"), "%Y%m%d-%H%M%S")
            found.append({"id": path.name, "time": time.strftime("%Y-%m-%d %H:%M", stamp)})
        return found

    def restore_backup(self, name: str) -> bool:
        source = self._app.path.parent / "backups" / Path(name).name
        try:
            restored = config.read(source)
        except (OSError, ValueError, TypeError, AttributeError, KeyError):
            return False
        config.backup(self._app.path)
        self._app.cfg = restored
        self._app.save()
        return True

    def export_config(self) -> None:
        chosen = self._window.create_file_dialog(webview.FileDialog.SAVE, save_filename="diystreamdeck.zip", file_types=("설정 묶음 (*.zip)",))
        if chosen:
            self.export_file(Path(chosen if isinstance(chosen, str) else chosen[0]))

    def export_file(self, target: Path) -> None:
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as bundle:
            bundle.writestr("config.json", json.dumps(self._app.cfg, ensure_ascii=False, indent=2))
            if self._app.icon_dir.is_dir():
                for icon in self._app.icon_dir.glob("*.png"):
                    bundle.write(icon, f"icons/{icon.name}")

    def import_config(self) -> bool:
        chosen = self._window.create_file_dialog(webview.FileDialog.OPEN, file_types=("설정 묶음 (*.zip;*.json)",))
        if not chosen:
            return False
        return self.import_file(Path(chosen[0]))

    def import_file(self, source: Path) -> bool:
        try:
            if source.suffix.lower() == ".zip":
                with zipfile.ZipFile(source) as bundle:
                    restored = config.normalize(json.loads(bundle.read("config.json").decode("utf-8")))
                    self._app.icon_dir.mkdir(parents=True, exist_ok=True)
                    for name in bundle.namelist():
                        if name.startswith("icons/") and name.lower().endswith(".png"):
                            (self._app.icon_dir / Path(name).name).write_bytes(bundle.read(name))
            else:
                restored = config.read(source)
        except (OSError, ValueError, TypeError, AttributeError, KeyError, zipfile.BadZipFile):
            return False
        config.backup(self._app.path)
        self._app.cfg = restored
        self._app.save()
        return True

    def fake_key(self, index: int) -> None:
        if self._fake:
            self._fake.key(index, True)
            self._fake.key(index, False)

    def fake_knob(self, index: int, delta: int) -> None:
        if not self._fake:
            return
        if delta:
            self._fake.knob_rotate(index, delta)
        else:
            self._fake.knob_press(index, True)
            self._fake.knob_press(index, False)


def work_area() -> tuple[int, int, int, int]:
    screen = webview.screens[0]
    rect = wintypes.RECT()
    user32 = ctypes.windll.user32
    if not user32.SystemParametersInfoW(0x30, 0, ctypes.byref(rect), 0):
        return 0, 0, screen.width, screen.height
    scale = screen.height / (user32.GetSystemMetrics(1) or screen.height)
    return int(rect.left * scale), int(rect.top * scale), int(rect.right * scale), int(rect.bottom * scale)


def tray_image() -> Image.Image:
    image = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((2, 10, 61, 53), radius=10, fill="#151920")
    for index in range(8):
        x, y = 9 + index % 4 * 12, 20 + index // 4 * 13
        draw.rounded_rectangle((x, y, x + 9, y + 9), radius=2, fill="#4aa3ff")
    return image


def run(app, fake=None, hidden=False) -> None:
    mutex = ctypes.windll.kernel32.CreateMutexW(None, False, "diystreamdeck-single-instance")
    if ctypes.windll.kernel32.GetLastError() == 183:
        ctypes.windll.user32.MessageBoxW(None, "DIY 스트림덱이 이미 실행 중입니다.\n트레이 아이콘을 눌러 여세요.", "DIY 스트림덱", 0x40)
        return
    api = Api(app, fake)
    wake = threading.Event()
    state = {"quit": False, "unload": False, "timer": None}

    def call(script: str) -> None:
        window = api._window
        if window is None:
            return
        try:
            window.evaluate_js(script)
        except Exception:
            pass

    def open_requested() -> None:
        window = api._window
        if window is None:
            wake.set()
            return
        if state["timer"]:
            state["timer"].cancel()
            state["timer"] = None
        window.show()
        window.restore()

    def quit_requested() -> None:
        state["quit"] = True
        window = api._window
        if window is not None:
            window.destroy()
        wake.set()

    def show_window() -> None:
        left, top, right, bottom = work_area()
        width = min(1180, right - left - 40)
        height = min(760, bottom - top - 40)
        window = webview.create_window(
            "DIY 스트림덱",
            str(WEB / "index.html"),
            js_api=api,
            width=width,
            height=height,
            x=left + (right - left - width) // 2,
            y=top + (bottom - top - height) // 2,
            min_size=(640, 420),
            background_color="#0d0f13",
        )

        def on_drop(event: dict) -> None:
            files = event.get("dataTransfer", {}).get("files", [])
            paths = [file["pywebviewFullPath"] for file in files if file.get("pywebviewFullPath")]
            if paths:
                call(f"window.deck?.dropFiles({json.dumps(paths)})")

        def on_loaded() -> None:
            window.dom.document.events.drop += DOMEventHandler(on_drop, True, False)

        def unload() -> None:
            state["unload"] = True
            window.destroy()

        def on_closing() -> bool:
            if state["quit"] or state["unload"]:
                return True
            threading.Thread(target=window.hide, daemon=True).start()
            state["timer"] = threading.Timer(UNLOAD_AFTER, unload)
            state["timer"].daemon = True
            state["timer"].start()
            return False

        window.events.loaded += on_loaded
        window.events.closing += on_closing
        state["unload"] = False
        api._window = window
        webview.start()
        api._window = None

    app.on_status = lambda: call(f"window.deck?.status({json.dumps(app.status)}, {json.dumps(app.online)})")
    app.on_knobs = lambda: call(f"window.deck?.knobs({json.dumps(app.knob_values)})")
    app.on_config = lambda: call("window.deck?.reload()")

    menu = pystray.Menu(
        pystray.MenuItem("설정 열기", lambda: open_requested(), default=True),
        pystray.MenuItem("종료", lambda: quit_requested()),
    )
    tray = pystray.Icon("diystreamdeck", tray_image(), "DIY 스트림덱", menu)
    tray.run_detached()
    app.start()
    visible = not hidden
    while not state["quit"]:
        if visible:
            show_window()
        if state["quit"]:
            break
        wake.wait()
        wake.clear()
        visible = True
    tray.stop()
    app.stop()
