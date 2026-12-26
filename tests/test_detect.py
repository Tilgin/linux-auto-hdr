import ast
import os
import re
import tempfile
import unittest
from pathlib import Path

from hdr_games.config import DEFAULT_IGNORE
from hdr_games.detect import Proc, find_games, read_processes

FIXTURES = Path(__file__).parent / "fixtures"
IGNORE = {"steam", "heroic", "lutris", "Battle.net"}


def load(name):
    """Turn saved probe output back into processes."""
    lines = (FIXTURES / name).read_text().splitlines()
    procs = []
    for head, command in zip(lines, lines[1:]):
        match = re.match(r"(\d+) parent=(\d+) env=(\{.*\})$", head)
        if match:
            pid, ppid, env = match.groups()
            procs.append(Proc(int(pid), int(ppid), command.strip().split(" | "), ast.literal_eval(env)))
    return procs


def games(procs, extra=frozenset()):
    return find_games(procs, IGNORE, set(extra))


class FindGames(unittest.TestCase):
    def test_launchers_alone_find_nothing(self):
        procs = [
            Proc(1, 0, ["/home/u/.local/share/Steam/steamrt64/steam"], {}),
            Proc(2, 1, ["./steamwebhelper"], {}),
            Proc(3, 0, ["/usr/lib64/heroic/heroic"], {}),
            Proc(4, 0, ["/usr/bin/lutris"], {}),
        ]
        self.assertEqual(games(procs), set())
        self.assertEqual(games(load("idle.txt")), set())

    def test_steam_game(self):
        self.assertEqual(games(load("steam.txt")), {"steam:1000"})

    def test_heroic_mark(self):
        self.assertEqual(games(load("heroic.txt")), {"heroic:00000000000000000000000000000000"})

    def test_lutris_mark(self):
        env = {"LUTRIS_GAME_UUID": "abc", "GAME_NAME": "Some Game"}
        self.assertEqual(games([Proc(1, 0, ["/games/x"], env)]), {"lutris:abc"})

    def test_ignored_group_dropped_with_helpers(self):
        reaper = ["/s/reaper", "SteamLaunch", "AppId=5", "--", "x"]
        procs = [
            Proc(1, 0, reaper, {}),
            Proc(2, 1, [r"C:\Program Files\Battle.net\Battle.net.EXE"], {}),
            Proc(3, 1, [r"C:\ProgramData\Battle.net\Agent\Agent.exe"], {}),
        ]
        self.assertEqual(games(procs), set())

    def test_ignored_by_game_name(self):
        env = {"LUTRIS_GAME_UUID": "abc", "GAME_NAME": "Battle.net"}
        self.assertEqual(games([Proc(1, 0, ["/games/x"], env)]), set())

    def test_proton_steam_exe_not_ignored(self):
        procs = load("steam.txt")
        self.assertTrue(any(p.argv[0] == r"c:\windows\system32\steam.exe" for p in procs))
        self.assertEqual(games(procs), {"steam:1000"})

    def test_game_in_folder_named_heroic_not_ignored(self):
        env = {"HEROIC_APP_NAME": "x"}
        procs = [Proc(1, 0, ["/home/u/Games/Heroic/X/x.exe"], env)]
        self.assertEqual(games(procs), {"heroic:x"})

    def test_extra_program(self):
        procs = [Proc(1, 0, [r"X:\Games\Mine\Mine.exe"], {})]
        self.assertEqual(games(procs, {"mine"}), {"extra:mine"})


    def steam_group(self, *paths):
        reaper = Proc(1, 0, ["/s/reaper", "SteamLaunch", "AppId=5", "--", "x"], {})
        return [reaper] + [Proc(i, 1, [path], {}) for i, path in enumerate(paths, 2)]

    def default_games(self, *paths):
        return find_games(self.steam_group(*paths), set(DEFAULT_IGNORE), set())

    def test_game_beside_publisher_launcher_found(self):
        game = r"S:\steamapps\common\G\game.exe"
        for launcher in (r"C:\Program Files (x86)\Ubisoft\Ubisoft Game Launcher\upc.exe",
                         r"C:\Program Files\Electronic Arts\EA Desktop\EADesktop.exe"):
            self.assertEqual(self.default_games(launcher, game), {"steam:5"})

    def test_launcher_and_its_helpers_find_nothing(self):
        self.assertEqual(self.default_games(
            r"C:\Program Files (x86)\Ubisoft\Ubisoft Game Launcher\upc.exe",
            r"C:\Program Files (x86)\Ubisoft\Ubisoft Game Launcher\UplayWebCore.exe",
            r"C:\ProgramData\Battle.net\Agent\Agent.exe",
            r"S:\steamapps\common\Steamworks Shared\_CommonRedist\vc_redist.exe",
            r"c:\windows\system32\steam.exe",
            r"\\?\S:\compatibilitytools.d\GE\xalia.exe"), set())

    def test_ubisoft_games_folder_counts(self):
        self.assertEqual(self.default_games(
            r"C:\Ubisoft\Ubisoft Game Launcher\upc.exe",
            r"C:\Ubisoft\Ubisoft Game Launcher\games\G\g.exe"), {"steam:5"})

    def test_wallpaper_engine_stays_ignored(self):
        folder = r"S:\steamapps\common\wallpaper_engine"
        self.assertEqual(self.default_games(folder + r"\wallpaper64.exe",
                                            folder + r"\bin\ui32.exe"), set())

    def test_heroic_launcher_starting_finds_nothing(self):
        argv = ["/usr/bin/python3", "/usr/bin/umu-run", "/g/Battle.net Launcher.exe"]
        self.assertEqual(games([Proc(1, 0, argv, {"HEROIC_APP_NAME": "bnet"})]), set())

    def test_steam_proton_starting_finds_nothing(self):
        proton = ["proton", "waitforexitandrun", "/g/game.exe"]
        procs = [
            Proc(1, 0, ["/s/reaper", "SteamLaunch", "AppId=5", "--", *proton], {}),
            Proc(2, 1, ["python3", "/p/proton", *proton[1:]], {}),
        ]
        self.assertEqual(games(procs), set())

    def test_native_game_with_exe_argument_still_found(self):
        self.assertEqual(self.default_games("/g/mono", "/g/Game.exe"), {"steam:5"})

    def test_app_id_must_be_a_number(self):
        argv = ["/s/reaper", "SteamLaunch", "AppId=1\nHDR restored", "--", "x"]
        self.assertEqual(games([Proc(1, 0, argv, {})]), set())


class ReadProcesses(unittest.TestCase):
    def fake(self, root, pid, cmdline=None, stat=None, environ=None, uid=None):
        folder = Path(root) / str(pid)
        folder.mkdir()
        uid = os.getuid() if uid is None else uid
        (folder / "status").write_text(f"Name:\tx\nUid:\t{uid}\t{uid}\t{uid}\t{uid}\n")
        for name, data in (("cmdline", cmdline), ("stat", stat), ("environ", environ)):
            if data is not None:
                (folder / name).write_bytes(data)

    def test_reads_process_and_keeps_only_needed_keys(self):
        with tempfile.TemporaryDirectory() as root:
            self.fake(root, 7, b"/a b\0-x\0", b"7 (a) b) S 3 7",
                      b"HEROIC_APP_NAME=g\0SECRET=s\0")
            self.assertEqual(read_processes(root),
                             [Proc(7, 3, ["/a b", "-x"], {"HEROIC_APP_NAME": "g"})])

    def test_other_users_processes_ignored(self):
        with tempfile.TemporaryDirectory() as root:
            self.fake(root, 7, b"reaper\0SteamLaunch\0AppId=1\0", b"7 (reaper) S 1 7",
                      uid=os.getuid() + 1)
            self.assertEqual(read_processes(root), [])

    def test_unreadable_process_skipped(self):
        with tempfile.TemporaryDirectory() as root:
            self.fake(root, 7, b"a\0", b"7 (a) S 1 7")  # no environ
            self.fake(root, 8)  # already gone
            (Path(root) / "self").mkdir()
            self.assertEqual(read_processes(root), [Proc(7, 1, ["a"], {})])


if __name__ == "__main__":
    unittest.main()
