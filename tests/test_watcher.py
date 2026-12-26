import json
import tempfile
import unittest
from pathlib import Path

from hdr_games.config import DEFAULT_IGNORE, Config, load_config
from hdr_games.hdr import HdrError
from hdr_games.watcher import Watcher

OFF = {"DP-1": {"hdr": False, "wcg": False}}
ON = {"DP-1": {"hdr": True, "wcg": True}}


class FakeHdr:
    HdrError = HdrError

    def __init__(self, state=OFF):
        self.state, self.sets, self.broken = state, [], False

    def get_state(self, screens):
        if self.broken:
            raise HdrError("broken")
        return {name: value for name, value in self.state.items()
                if screens is None or name in screens}

    def set_state(self, state):
        if self.broken:
            raise HdrError("broken")
        self.sets.append(state)
        self.state = state


class Watching(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.file = self.folder / "state" / "before.json"
        self.hdr = FakeHdr()
        self.watcher = self.make()

    def make(self):
        return Watcher(Config(), self.file, hdr=self.hdr)

    def test_first_game_saves_then_enables(self):
        self.watcher.tick({"a"}, 0)
        self.assertEqual(json.loads(self.file.read_text()), OFF)
        self.assertEqual(self.hdr.sets, [ON])

    def test_second_game_changes_nothing(self):
        self.watcher.tick({"a"}, 0)
        self.watcher.tick({"a", "b"}, 1)
        self.assertEqual(self.hdr.sets, [ON])

    def test_restores_after_off_delay(self):
        self.watcher.tick({"a"}, 0)
        self.watcher.tick(set(), 10)
        self.watcher.tick(set(), 11)
        self.assertEqual(self.hdr.state, ON)
        self.watcher.tick(set(), 12)
        self.assertEqual(self.hdr.state, OFF)
        self.assertFalse(self.file.exists())

    def test_quick_restart_stays_on(self):
        for games, now in (({"a"}, 0), (set(), 1), ({"a"}, 2.5), (set(), 4), (set(), 5.5)):
            self.watcher.tick(games, now)
        self.assertEqual(self.hdr.sets, [ON])

    def test_hdr_already_on_stays_on(self):
        self.hdr.state = ON
        for games, now in (({"a"}, 0), (set(), 1), (set(), 7)):
            self.watcher.tick(games, now)
        self.assertEqual(self.hdr.state, ON)

    def test_restart_keeps_saved_state(self):
        self.watcher.tick({"a"}, 0)
        restarted = self.make()
        restarted.tick({"a"}, 100)
        self.assertEqual(json.loads(self.file.read_text()), OFF)

    def test_crash_leftover_restored_when_no_game(self):
        self.watcher.tick({"a"}, 0)
        restarted = self.make()
        restarted.tick(set(), 100)
        restarted.tick(set(), 105)
        self.assertEqual(self.hdr.state, OFF)

    def test_hdr_error_retries(self):
        self.hdr.broken = True
        with self.assertLogs(level="ERROR"):
            self.watcher.tick({"a"}, 0)
        self.hdr.broken = False
        self.watcher.tick({"a"}, 1)
        self.assertEqual(self.hdr.state, ON)
        self.hdr.broken = True
        self.watcher.tick(set(), 2)
        with self.assertLogs(level="ERROR"):
            self.watcher.tick(set(), 7)
        self.assertTrue(self.file.exists())
        self.hdr.broken = False
        self.watcher.tick(set(), 8)
        self.assertEqual(self.hdr.state, OFF)

    def test_no_hdr_screen_saves_nothing(self):
        self.hdr.state = {}
        self.watcher.tick({"a"}, 0)
        self.assertFalse(self.file.exists())

    def test_damaged_state_file_discarded(self):
        self.file.parent.mkdir()
        self.file.write_text("{")
        with self.assertLogs(level="WARNING"):
            self.watcher.tick({"a"}, 0)
        self.assertEqual(json.loads(self.file.read_text()), OFF)

    def test_unplugged_screen_restored_when_back(self):
        self.watcher.tick({"a"}, 0)
        self.hdr.state = {}
        self.watcher.tick(set(), 1)
        self.watcher.tick(set(), 5)
        self.assertTrue(self.file.exists())
        self.hdr.state = ON
        self.watcher.tick(set(), 6)
        self.watcher.tick(set(), 10)
        self.assertEqual(self.hdr.state, OFF)
        self.assertFalse(self.file.exists())

    def test_wrong_shaped_state_file_discarded(self):
        self.file.parent.mkdir()
        for text in ("[]", '{"DP-1": 1}', '{"DP-1": {"x": true}}'):
            self.file.write_text(text)
            with self.assertLogs(level="WARNING"):
                self.watcher.restore()
            self.assertFalse(self.file.exists())

    def test_unwritable_state_does_not_crash(self):
        self.file.parent.write_text("a file where the folder should be")
        with self.assertLogs(level="ERROR"):
            self.watcher.tick({"a"}, 0)
        self.assertEqual(self.hdr.sets, [])

    def test_no_matching_screen_logged_once_and_backs_off(self):
        self.hdr.state = {}
        reads = []
        self.hdr.get_state = lambda screens: reads.append(1) or {}
        with self.assertLogs(level="ERROR") as logs:
            for now in range(600):
                self.watcher.tick({"a"}, now)
        self.assertEqual(len(logs.output), 1)
        self.assertLess(len(reads), 30)

    def test_settings(self):
        path = self.folder / "config.toml"
        self.assertEqual(load_config(path), Config())
        path.write_text('screens = ["DP-1"]\nignore = ["x"]\noff_delay = 3\n')
        self.assertEqual(load_config(path), Config(
            screens=["DP-1"], ignore=set(DEFAULT_IGNORE) | {"x"}, off_delay=3.0))

    def test_broken_config_uses_defaults(self):
        path = self.folder / "config.toml"
        for text in ("screens = [", 'ignore = "steam"', "interval = 0", "interval = inf"):
            path.write_text(text)
            with self.assertLogs(level="WARNING"):
                self.assertEqual(load_config(path), Config())


if __name__ == "__main__":
    unittest.main()
