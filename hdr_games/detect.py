"""Find running games by the marks their launchers leave on processes."""
import os
import re
from dataclasses import dataclass

ENV_KEYS = ("HEROIC_APP_NAME", "LUTRIS_GAME_UUID", "GAME_NAME")


@dataclass
class Proc:
    pid: int
    ppid: int
    argv: list[str]
    env: dict[str, str]


def _owner(base: str) -> int:
    """Real user id of a process."""
    with open(f"{base}/status", "rb") as f:
        for line in f:
            if line.startswith(b"Uid:"):
                return int(line.split()[1])
    raise OSError("no user id")


def read_processes(proc_root: str = "/proc") -> list[Proc]:
    """Your own processes. Other users must not be able to switch your screen."""
    procs = []
    for entry in os.listdir(proc_root):
        if not entry.isdigit():
            continue
        base = f"{proc_root}/{entry}"
        try:
            if _owner(base) != os.getuid():
                continue
            with open(f"{base}/cmdline", "rb") as f:
                argv = [a.decode(errors="replace") for a in f.read().split(b"\0") if a]
            with open(f"{base}/stat", "rb") as f:
                # The program name is in brackets and may contain spaces or ")".
                ppid = int(f.read().rsplit(b")", 1)[1].split()[1])
        except (OSError, IndexError, ValueError):
            continue  # the process ended
        env = {}
        try:
            with open(f"{base}/environ", "rb") as f:
                for pair in f.read().split(b"\0"):
                    key, _, value = pair.decode(errors="replace").partition("=")
                    if key in ENV_KEYS:
                        env[key] = value
        except OSError:
            pass  # belongs to another user, or just ended
        procs.append(Proc(int(entry), ppid, argv, env))
    return procs


def _plain(name: str) -> str:
    return name.lower().removesuffix(".exe")


def _program(proc: Proc) -> str:
    """Program file name, or "" for none and for Windows' own programs."""
    if not proc.argv:
        return ""
    path = proc.argv[0]
    # Proton runs its own steam.exe from C:\windows inside every Windows game.
    if path.lower().startswith("c:\\windows\\"):
        return ""
    return _plain(re.split(r"[\\/]", path)[-1])


def _steam_id(proc: Proc) -> str | None:
    if _program(proc) != "reaper" or "SteamLaunch" not in proc.argv:
        return None
    for arg in proc.argv:
        if arg == "--":  # the game's own arguments start here
            break
        number = arg.removeprefix("AppId=")
        if number != arg and number.isdigit():
            return "steam:" + number
    return None


def find_games(procs: list[Proc], ignore: set[str], extra: set[str]) -> set[str]:
    ignore = {_plain(name) for name in ignore}
    extra = {_plain(name) for name in extra}
    children: dict[int, list[Proc]] = {}
    for proc in procs:
        children.setdefault(proc.ppid, []).append(proc)

    groups: dict[str, list[Proc]] = {}
    found = set()
    for proc in procs:
        steam = _steam_id(proc)
        if steam:
            members, seen = [proc], {proc.pid}
            for member in members:  # grows while we walk down the tree
                for child in children.get(member.pid, []):
                    if child.pid not in seen:
                        seen.add(child.pid)
                        members.append(child)
            groups.setdefault(steam, []).extend(members)
        if "HEROIC_APP_NAME" in proc.env:
            groups.setdefault("heroic:" + proc.env["HEROIC_APP_NAME"], []).append(proc)
        if "LUTRIS_GAME_UUID" in proc.env and "GAME_NAME" in proc.env:
            groups.setdefault("lutris:" + proc.env["LUTRIS_GAME_UUID"], []).append(proc)
        if _program(proc) in extra:
            found.add("extra:" + _program(proc))

    for game, members in groups.items():
        if not any(_program(p) in ignore or _plain(p.env.get("GAME_NAME", "")) in ignore
                   for p in members):
            found.add(game)
    return found
