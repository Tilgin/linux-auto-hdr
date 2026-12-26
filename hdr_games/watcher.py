"""Turn HDR on while a game runs, then put it back."""
import json
import logging
import os
from pathlib import Path

from . import hdr as real_hdr
from .config import Config


class Watcher:
    def __init__(self, config: Config, state_file: Path, hdr=real_hdr):
        self.config = config
        self.state_file = state_file
        self.hdr = hdr
        self.on = False  # HDR has been switched on for the current game
        self.idle_since = None
        self.last_error = None

    def tick(self, games: set[str], now: float) -> None:
        if games:
            self.idle_since = None
            if not self.on:
                self._try(self._enable)
        elif self.state_file.exists():
            if self.idle_since is None:
                self.idle_since = now
            if now - self.idle_since >= self.config.off_delay:
                self.restore()
        else:
            self.on = False

    def restore(self) -> None:
        self.on = False
        self._try(self._restore)

    def _try(self, action) -> None:
        try:
            action()
            self.last_error = None
        except (self.hdr.HdrError, OSError) as error:
            if str(error) != self.last_error:  # don't repeat it every second
                logging.error("%s (will retry)", error)
            self.last_error = str(error)

    def _saved(self) -> dict:
        """What each screen was like before we changed it."""
        try:
            saved = json.loads(self.state_file.read_text())
            if not (isinstance(saved, dict) and all(
                    isinstance(settings, dict) and set(settings) <= {"hdr", "wcg"}
                    and all(isinstance(on, bool) for on in settings.values())
                    for settings in saved.values())):
                raise ValueError("unexpected contents")
            return saved
        except FileNotFoundError:
            return {}
        except ValueError:
            logging.warning("Saved state %s is damaged, discarding it", self.state_file)
            self.state_file.unlink()
            return {}

    def _save(self, state: dict) -> None:
        self.state_file.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.state_file.with_suffix(".tmp")
        temporary.write_text(json.dumps(state))
        os.replace(temporary, self.state_file)

    def _enable(self) -> None:
        current = self.hdr.get_state(self.config.screens)
        if not current:
            return  # no HDR screen connected right now
        # A saved screen may already be switched by us, so never overwrite it.
        saved = self._saved()
        before = {**current, **saved}
        if before != saved:
            self._save(before)
        self.hdr.set_state({name: dict.fromkeys(settings, True)
                            for name, settings in current.items()})
        self.on = True
        logging.info("HDR on")

    def _restore(self) -> None:
        saved = self._saved()
        if not saved:
            self.state_file.unlink(missing_ok=True)
            return
        connected = self.hdr.get_state(list(saved))
        if connected:
            self.hdr.set_state({name: saved[name] for name in connected})
            logging.info("HDR restored")
        # A screen that is unplugged or off is restored when it comes back.
        missing = {name: state for name, state in saved.items() if name not in connected}
        if missing:
            self._save(missing)
            self.idle_since = None
        else:
            self.state_file.unlink()
