import ctypes
from array import array
from ctypes import wintypes
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont

ICON_SIZE = (120, 120)


def to_rgb565(image: Image.Image) -> bytes:
    red, green, blue = image.convert("RGB").split()
    high = ImageChops.add(red.point(lambda v: v & 0xF8), green.point(lambda v: v >> 5))
    low = ImageChops.add(green.point(lambda v: (v << 3) & 0xE0), blue.point(lambda v: v >> 3))
    return Image.merge("LA", (high, low)).tobytes()


def from_rgb565(data: bytes, size=ICON_SIZE) -> Image.Image:
    words = array("H", data)
    words.byteswap()
    return Image.frombytes("RGB", size, words.tobytes(), "raw", "BGR;16")


@lru_cache(maxsize=16)
def font(size: int):
    for name in ("malgunbd.ttf", "malgun.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


GLYPHS = {
    "launch": "", "hotkey": "", "text": "", "macro": "", "command": "", "device": "",
    "play_pause": "", "next": "", "prev": "", "mute": "", "vol_up": "", "vol_down": "", "lock": "",
    "profile_next": "", "profile_prev": "", "profile_set": "", "brightness_up": "", "brightness_down": "",
    "web": "", "folder": "", "file": "",
}


@lru_cache(maxsize=4)
def _glyph_font(size: int):
    return ImageFont.truetype("segmdl2.ttf", size)


def glyph_for(action: dict) -> str | None:
    kind = action.get("type")
    if kind == "media":
        return GLYPHS.get(action.get("key"))
    if kind == "device":
        return GLYPHS.get(action.get("op"), GLYPHS["device"])
    if kind == "open":
        target = action.get("target") or ""
        if Path(target).is_dir():
            return GLYPHS["folder"]
        return GLYPHS["file" if Path(target).exists() else "web"]
    return GLYPHS.get(kind)


def _load(path: Path) -> Image.Image | None:
    try:
        with Image.open(path) as image:
            return image.convert("RGBA")
    except (OSError, ValueError):
        return None


@lru_cache(maxsize=64)
def _program_icon(path: str) -> Image.Image | None:
    return program_icon(path) if Path(path).exists() else None


def render(key: dict, library: Path | None = None, size=ICON_SIZE) -> Image.Image:
    canvas = Image.new("RGB", size, "black")
    action = key.get("action") or {}
    label = key.get("label")
    source = None
    if key.get("icon"):
        chosen = Path(key["icon"])
        source = _load(chosen if chosen.is_absolute() or library is None else library / chosen)
    elif action.get("type") in ("launch", "open"):
        source = _program_icon(action.get("path") or action.get("target") or "")
    if source:
        source = source.copy()
        source.thumbnail(size, Image.LANCZOS)
        canvas.paste(source, ((size[0] - source.width) // 2, (size[1] - source.height) // 2), source)
        return canvas
    glyph = glyph_for(action)
    if not glyph and not label:
        return canvas
    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle((6, 6, size[0] - 7, size[1] - 7), radius=14, fill="#1f2a3a")
    middle = size[0] / 2
    if glyph:
        try:
            draw.text((middle, 50 if label else 60), glyph, font=_glyph_font(46), fill="white", anchor="mm")
        except OSError:
            glyph = None
    if label and glyph:
        draw.text((middle, 94), label.splitlines()[0][:8], font=font(16), fill="#c9d3e0", anchor="mm")
    elif label:
        draw.multiline_text((middle, size[1] / 2), label, font=font(22), fill="white", anchor="mm", align="center")
    return canvas


class _BitmapHeader(ctypes.Structure):
    _fields_ = [
        ("size", wintypes.DWORD), ("width", wintypes.LONG), ("height", wintypes.LONG),
        ("planes", wintypes.WORD), ("bits", wintypes.WORD), ("compression", wintypes.DWORD),
        ("image_size", wintypes.DWORD), ("x_ppm", wintypes.LONG), ("y_ppm", wintypes.LONG),
        ("colors", wintypes.DWORD), ("important", wintypes.DWORD),
    ]


def _shortcut_target(path: Path) -> Path:
    import comtypes.client

    return Path(comtypes.client.CreateObject("WScript.Shell").CreateShortcut(str(path)).TargetPath)


def program_icon(path: str, size: int = 256) -> Image.Image | None:
    source = Path(path)
    try:
        if source.suffix.lower() == ".lnk":
            source = _shortcut_target(source)
    except Exception:
        return None
    user32 = ctypes.WinDLL("user32")
    gdi32 = ctypes.WinDLL("gdi32")
    handle = ctypes.c_void_p
    user32.PrivateExtractIconsW.argtypes = [wintypes.LPCWSTR, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.POINTER(handle), ctypes.c_void_p, wintypes.UINT, wintypes.UINT]
    user32.GetDC.restype = gdi32.CreateCompatibleDC.restype = gdi32.CreateDIBSection.restype = gdi32.SelectObject.restype = handle
    user32.GetDC.argtypes = [handle]
    user32.ReleaseDC.argtypes = [handle, handle]
    user32.DestroyIcon.argtypes = gdi32.DeleteObject.argtypes = gdi32.DeleteDC.argtypes = gdi32.CreateCompatibleDC.argtypes = [handle]
    user32.DrawIconEx.argtypes = [handle, ctypes.c_int, ctypes.c_int, handle, ctypes.c_int, ctypes.c_int, wintypes.UINT, handle, wintypes.UINT]
    gdi32.CreateDIBSection.argtypes = [handle, ctypes.c_void_p, wintypes.UINT, ctypes.POINTER(ctypes.c_void_p), handle, wintypes.DWORD]
    gdi32.SelectObject.argtypes = [handle, handle]

    icon = handle()
    count = user32.PrivateExtractIconsW(str(source), 0, size, size, ctypes.byref(icon), None, 1, 0)
    if count in (0, 0xFFFFFFFF) or not icon.value:
        return None
    screen = user32.GetDC(None)
    memory = gdi32.CreateCompatibleDC(screen)
    header = _BitmapHeader(ctypes.sizeof(_BitmapHeader), size, -size, 1, 32, 0, 0, 0, 0, 0, 0)
    bits = ctypes.c_void_p()
    bitmap = gdi32.CreateDIBSection(memory, ctypes.byref(header), 0, ctypes.byref(bits), None, 0)
    previous = gdi32.SelectObject(memory, bitmap)
    user32.DrawIconEx(memory, 0, 0, icon, size, size, 0, None, 3)
    image = Image.frombuffer("RGBA", (size, size), ctypes.string_at(bits, size * size * 4), "raw", "BGRa", 0, 1).copy()
    gdi32.SelectObject(memory, previous)
    gdi32.DeleteObject(bitmap)
    gdi32.DeleteDC(memory)
    user32.ReleaseDC(None, screen)
    user32.DestroyIcon(icon)
    if image.getchannel("A").getextrema()[1] == 0:
        image.putalpha(255)
    return image
