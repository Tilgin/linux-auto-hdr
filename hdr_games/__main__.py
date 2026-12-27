"""Watch for games until told to stop."""
import logging
import signal
import threading
import time
from pathlib import Path

from .ambiglow import Ambiglow
from .config import load_config
from .detect import find_games, read_processes
from .quiet import Quiet
from .watcher import Watcher

STATE_FILE = Path.home() / ".local" / "state" / "hdr-games" / "before.json"


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    stop = threading.Event()
    for number in (signal.SIGTERM, signal.SIGINT):
        signal.signal(number, lambda *_: stop.set())

    config = load_config()
    watcher = Watcher(config, STATE_FILE)
    extras = [Ambiglow(config.off_delay)] if config.ambiglow else []
    flags = [flag for flag, wanted in (("--notifications", config.do_not_disturb),
                                       ("--nightLight", config.pause_night_light)) if wanted]
    if flags:
        extras.append(Quiet(flags, config.off_delay))
    running = set()
    logging.info("Watching for games")
    while not stop.is_set():
        games = find_games(read_processes(), config.ignore, config.extra)
        if games != running:
            logging.info("Games running: %s", ", ".join(sorted(games)) or "none")
            running = games
        now = time.monotonic()
        watcher.tick(games, now)
        for extra in extras:
            extra.tick(bool(games), now)
        stop.wait(config.interval)
    watcher.restore()
    for extra in extras:
        extra.restore()


if __name__ == "__main__":
    main()
