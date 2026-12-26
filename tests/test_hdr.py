import json
import subprocess
import unittest
from pathlib import Path
from unittest import mock

from hdr_games import hdr

KSCREEN = (Path(__file__).parent / "fixtures" / "kscreen.json").read_text()
TWO_SCREENS = json.dumps({"outputs": [
    {"name": "DP-1", "connected": True, "hdr": False, "wcg": False},
    {"name": "HDMI-1", "connected": True},  # no HDR support
    {"name": "DP-3", "connected": True, "enabled": False, "hdr": False, "wcg": False},
    {"name": "DP-2", "connected": False, "hdr": False, "wcg": False},
]})


def fake_run(output):
    done = subprocess.CompletedProcess([], 0, stdout=output, stderr="")
    return mock.patch("subprocess.run", return_value=done)


class Hdr(unittest.TestCase):
    def test_reads_capable_screens(self):
        with fake_run(KSCREEN):
            self.assertEqual(hdr.get_state(None), {"DP-1": {"hdr": True, "wcg": True}})
        with fake_run(TWO_SCREENS):
            self.assertEqual(hdr.get_state(None), {"DP-1": {"hdr": False, "wcg": False}})
            self.assertEqual(hdr.get_state(["HDMI-1"]), {})

    def test_set_builds_expected_arguments(self):
        with fake_run(KSCREEN) as run:  # the fixture has both on
            hdr.set_state({"DP-1": {"hdr": True, "wcg": True}})
        self.assertEqual(run.call_args_list[1].args[0],
                         ["kscreen-doctor", "output.DP-1.hdr.enable", "output.DP-1.wcg.enable"])
        self.assertTrue(all(c.kwargs["timeout"] == 10 for c in run.call_args_list))

    def test_silent_failure_raises_HdrError(self):
        with fake_run(KSCREEN), self.assertRaises(hdr.HdrError):
            hdr.set_state({"DP-1": {"hdr": False, "wcg": False}})  # stays on

    def test_unplugged_screen_skipped(self):
        with fake_run(TWO_SCREENS) as run:
            hdr.set_state({"DP-2": {"hdr": True}, "GONE": {"hdr": True}})
        self.assertEqual(run.call_count, 1)  # only the read

    def test_failure_and_timeout_raise_HdrError(self):
        for error in (subprocess.CalledProcessError(1, "k"),
                      subprocess.TimeoutExpired("k", 10), FileNotFoundError()):
            with mock.patch("subprocess.run", side_effect=error):
                with self.assertRaises(hdr.HdrError):
                    hdr.get_state(None)
        with fake_run("not json"), self.assertRaises(hdr.HdrError):
            hdr.get_state(None)


if __name__ == "__main__":
    unittest.main()
