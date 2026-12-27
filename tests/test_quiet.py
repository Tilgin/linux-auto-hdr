import unittest

from hdr_games.quiet import Quiet


class FakeProcess:
    def __init__(self):
        self.code = None

    def poll(self):
        return self.code


class Holding(unittest.TestCase):
    def setUp(self):
        self.started, self.stopped, self.broken = [], [], False
        self.quiet = Quiet(["--notifications"], 2.0, start=self.start, stop=self.stopped.append)

    def start(self, flags):
        if self.broken:
            raise OSError("missing")
        self.started.append(FakeProcess())
        return self.started[-1]

    def test_held_while_playing_released_after_delay(self):
        for playing, now in ((False, 0), (True, 1), (True, 2), (False, 3)):
            self.quiet.tick(playing, now)
        self.assertEqual((len(self.started), self.stopped), (1, []))
        self.quiet.tick(False, 4.5)
        self.assertEqual(self.stopped, self.started)

    def test_failure_logged_once_per_game(self):
        self.broken = True
        with self.assertLogs(level="ERROR") as logs:
            for now in range(5):
                self.quiet.tick(True, now)
        self.assertEqual(len(logs.output), 1)

    def test_helper_dying_is_logged_not_respawned(self):
        self.quiet.tick(True, 0)
        self.started[0].code = 1
        with self.assertLogs(level="ERROR"):
            self.quiet.tick(True, 1)
        self.quiet.tick(True, 2)
        self.assertEqual(len(self.started), 1)

    def test_next_game_tries_again(self):
        self.quiet.tick(True, 0)
        self.quiet.tick(False, 10)
        self.quiet.tick(True, 20)
        self.assertEqual(len(self.started), 2)

    def test_stopping_releases(self):
        self.quiet.tick(True, 0)
        self.quiet.restore()
        self.assertEqual(self.stopped, self.started)


if __name__ == "__main__":
    unittest.main()
