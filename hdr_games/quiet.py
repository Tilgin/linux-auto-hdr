"""Do Not Disturb and paused Night Light while a game runs, using KDE's kde-inhibit."""
import logging
import os
import signal
import subprocess


def start(flags: list[str]) -> subprocess.Popen:
    # KDE drops the inhibition when kde-inhibit exits, so nothing can be left switched on.
    return subprocess.Popen(["kde-inhibit", *flags, "sleep", "infinity"], start_new_session=True)


def stop(process: subprocess.Popen) -> None:
    try:
        os.killpg(process.pid, signal.SIGTERM)  # the group, so "sleep" goes too
    except ProcessLookupError:
        pass
    process.wait()


class Quiet:
    def __init__(self, flags: list[str], off_delay: float, start=start, stop=stop):
        self.flags, self.off_delay = flags, off_delay
        self.start, self.stop = start, stop
        self.until = float("-inf")
        self.process = None
        self.failed = False  # don't retry until the next game

    def tick(self, playing: bool, now: float) -> None:
        if playing:
            self.until = now + self.off_delay
        if not (playing or now < self.until):
            self.restore()
        elif not self.failed:
            if self.process is None:
                try:
                    self.process = self.start(self.flags)
                    logging.info("Quiet mode on")
                except OSError as error:
                    self._fail(error)
            elif self.process.poll() is not None:
                self._fail(f"kde-inhibit exited with code {self.process.poll()}")

    def restore(self) -> None:
        self.failed = False
        if self.process is not None:
            self.stop(self.process)
            self.process = None
            logging.info("Quiet mode off")

    def _fail(self, error) -> None:
        logging.error("Do Not Disturb / Night Light: %s", error)
        self.failed = True
