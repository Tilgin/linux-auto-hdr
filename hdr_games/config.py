"""Settings from ~/.config/hdr-games/config.toml. Everything in it is optional."""
import logging
import math
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_PATH = Path.home() / ".config" / "hdr-games" / "config.toml"

# Program names of launchers and other things that are not games.
DEFAULT_IGNORE = frozenset({
    "steam", "heroic", "com.heroicgameslauncher.hgl", "lutris",
    "battle.net", "eadesktop", "ealauncher", "upc", "ubisoftconnect",
    "wallpaper32", "wallpaper64",
})


@dataclass
class Config:
    screens: list[str] | None = None  # None: every HDR-capable screen
    ignore: set[str] = field(default_factory=lambda: set(DEFAULT_IGNORE))
    extra: set[str] = field(default_factory=set)
    interval: float = 1.0
    off_delay: float = 2.0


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


def load_config(path: Path = DEFAULT_PATH) -> Config:
    try:
        with open(path, "rb") as f:
            data = tomllib.load(f)
        return Config(
            screens=_names(data, "screens") if "screens" in data else None,
            ignore=set(DEFAULT_IGNORE) | set(_names(data, "ignore")),
            extra=set(_names(data, "extra")),
            interval=_seconds(data, "interval", 1.0, 0.1),
            off_delay=_seconds(data, "off_delay", 2.0, 0.0),
        )
    except FileNotFoundError:
        return Config()
    except (OSError, ValueError) as error:  # bad TOML is a ValueError
        logging.warning("Settings file %s ignored: %s", path, error)
        return Config()
