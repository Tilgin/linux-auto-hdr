import unittest

from hdr_games.ambiglow import Ambiglow


class Lights(unittest.TestCase):
    def setUp(self):
        self.device, self.sent, self.broken = ("/dev/hidraw2", "1"), [], False
        self.lights = Ambiglow(2.0, find=lambda: self.device, send=self.send)

    def send(self, path, on):
        if self.broken:
            raise OSError("no access")
        self.sent.append(on)

    def test_off_without_game_sent_once(self):
        self.lights.tick(False, 0)
        self.lights.tick(False, 1)
        self.assertEqual(self.sent, [False])

    def test_on_while_playing_off_after_delay(self):
        for playing, now in ((False, 0), (True, 1), (False, 2)):
            self.lights.tick(playing, now)
        self.assertEqual(self.sent, [False, True])
        self.lights.tick(False, 3.5)
        self.assertEqual(self.sent, [False, True, False])

    def test_replugged_monitor_is_set_again(self):
        self.lights.tick(False, 0)
        self.device = None
        self.lights.tick(False, 1)
        self.device = ("/dev/hidraw2", "2")
        self.lights.tick(False, 2)
        self.assertEqual(self.sent, [False, False])

    def test_error_logged_once_then_retried(self):
        self.broken = True
        with self.assertLogs(level="ERROR") as logs:
            self.lights.tick(False, 0)
            self.lights.tick(False, 1)
        self.assertEqual(len(logs.output), 1)
        self.broken = False
        self.lights.tick(False, 2)
        self.assertEqual(self.sent, [False])

    def test_stopping_hands_lights_back_to_monitor(self):
        self.lights.tick(False, 0)
        self.lights.restore()
        self.assertEqual(self.sent, [False, True])


if __name__ == "__main__":
    unittest.main()
