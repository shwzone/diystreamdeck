import json
import os
import shutil
import time
from pathlib import Path

KEYS = 8
KNOBS = 2
BACKUPS = 10


def default_path() -> Path:
    return Path(os.environ.get("APPDATA", Path.home())) / "diystreamdeck" / "config.json"


def empty_key() -> dict:
    return {"icon": None, "label": None, "action": None}


def new_profile(name: str) -> dict:
    return {
        "name": name,
        "keys": [empty_key() for _ in range(KEYS)],
        "knobs": [{"preset": "system_volume"}, {"preset": "none"}],
    }


def normalize(data: dict) -> dict:
    profiles = data.get("profiles") or [new_profile("기본")]
    for profile in profiles:
        profile.setdefault("name", "이름 없음")
        keys = [{**empty_key(), **key} for key in profile.get("keys", [])][:KEYS]
        profile["keys"] = keys + [empty_key() for _ in range(KEYS - len(keys))]
        knobs = list(profile.get("knobs", []))[:KNOBS]
        profile["knobs"] = knobs + [{"preset": "none"} for _ in range(KNOBS - len(knobs))]
    current = data.get("current", 0)
    return {
        "brightness": max(0, min(100, int(data.get("brightness", 80)))),
        "port": data.get("port"),
        "current": current if 0 <= current < len(profiles) else 0,
        "profiles": profiles,
    }


def read(path: Path) -> dict:
    return normalize(json.loads(path.read_text(encoding="utf-8")))


def backups(path: Path) -> list[Path]:
    return sorted((path.parent / "backups").glob("config-*.json"), reverse=True)


def backup(path: Path) -> None:
    if not path.is_file():
        return
    existing = backups(path)
    if existing and existing[0].read_bytes() == path.read_bytes():
        return
    folder = path.parent / "backups"
    folder.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(path, folder / f"config-{time.strftime('%Y%m%d-%H%M%S')}.json")
    for old in backups(path)[BACKUPS:]:
        old.unlink()


def load(path: Path) -> dict:
    try:
        return read(path)
    except FileNotFoundError:
        return normalize({})
    except (ValueError, TypeError, AttributeError, KeyError):
        path.replace(path.with_name(f"config.broken-{time.strftime('%Y%m%d-%H%M%S')}.json"))
    for candidate in backups(path):
        try:
            return read(candidate)
        except (ValueError, TypeError, AttributeError, KeyError):
            continue
    return normalize({})


def save(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(path)
