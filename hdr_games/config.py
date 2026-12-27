"""Settings from ~/.config/hdr-games/config.toml. Everything in it is optional."""
import logging
import math
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from .detect import LAUNCHERS

DEFAULT_PATH = Path.home() / ".config" / "hdr-games" / "config.toml"

# Program names that are not games.
DEFAULT_IGNORE = LAUNCHERS | {"wallpaper32", "wallpaper64"}


@dataclass
class Config:
    screens: list[str] | None = None  # None: every HDR-capable screen
    ignore: set[str] = field(default_factory=lambda: set(DEFAULT_IGNORE))
    extra: set[str] = field(default_factory=set)
    interval: float = 0.5
    off_delay: float = 2.0
    ambiglow: bool = False
    do_not_disturb: bool = False
    pause_night_light: bool = False


def _names(data: dict, key: str) -> list[str]:
    value = data.get(key, [])
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise ValueError(f'"{key}" must be a list of names')
    return value


def _seconds(data: dict, key: str, default: float, minimum: float) -> float:
    value = data.get(key, default)
    if not isinstance(value, (int, float)) or not (math.isfinite(value) and value >= minimum):
        raise ValueError(f'"{key}" must be a number, at least {minimum}')
    return float(value)


def _flag(data: dict, key: str) -> bool:
    value = data.get(key, False)
    if not isinstance(value, bool):
        raise ValueError(f'"{key}" must be true or false')
    return value


def load_config(path: Path = DEFAULT_PATH) -> Config:
    try:
        with open(path, "rb") as f:
            data = tomllib.load(f)
        return Config(
            screens=_names(data, "screens") if "screens" in data else None,
            ignore=set(DEFAULT_IGNORE) | set(_names(data, "ignore")),
            extra=set(_names(data, "extra")),
            interval=_seconds(data, "interval", 0.5, 0.1),
            off_delay=_seconds(data, "off_delay", 2.0, 0.0),
            ambiglow=_flag(data, "ambiglow"),
            do_not_disturb=_flag(data, "do_not_disturb"),
            pause_night_light=_flag(data, "pause_night_light"),
        )
    except FileNotFoundError:
        return Config()
    except (OSError, ValueError) as error:  # bad TOML is a ValueError
        logging.warning("Settings file %s ignored: %s", path, error)
        return Config()
