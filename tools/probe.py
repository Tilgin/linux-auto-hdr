#!/usr/bin/env python3
"""Show how running games look to the system. Only reads; changes nothing."""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from hdr_games.detect import read_processes  # noqa: E402


WINDOWS = re.compile(r"\.exe\b|wine|proton|umu", re.I)
HOME = os.path.expanduser("~")


def hide_user(text):
    """Remove the user name from paths, and terminal control characters."""
    text = text.replace(HOME, "~")
    text = re.sub(r"([\\/](?:home|users)[\\/])(?!steamuser)[^\\/]+", r"\1<user>", text, flags=re.I)
    return "".join(c if c.isprintable() else "?" for c in text)


def clean(argv):
    """Keep only what detection needs. Other arguments can hold login details."""
    out = []
    for i, arg in enumerate(argv):
        keep = (i == 0 or arg in ("SteamLaunch", "--") or re.fullmatch(r"AppId=\d+", arg)
                or (arg.lower().endswith(".exe") and not arg.startswith("-") and "://" not in arg))
        out.append(hide_user(arg) if keep else "<arg>")
    return out


def main():
    procs = {p.pid: (p.ppid, p.argv, p.env) for p in read_processes() if p.pid != os.getpid()}

    marked = {
        pid for pid, (_, argv, env) in procs.items()
        if "SteamLaunch" in argv or "HEROIC_APP_NAME" in env or "LUTRIS_GAME_UUID" in env
    }
    while True:  # add the children of marked processes
        more = {pid for pid, p in procs.items() if p[0] in marked} - marked
        if not more:
            break
        marked |= more

    unmarked = {
        pid for pid, (_, argv, _) in procs.items()
        if pid not in marked and argv and WINDOWS.search(argv[0])
    }
    for title, pids in (("MARKED", marked), ("UNMARKED WINDOWS PROGRAMS", unmarked)):
        print(f"== {title}: {len(pids)} ==")
        for pid in sorted(pids):
            ppid, argv, env = procs[pid]
            print(f"{pid} parent={ppid} env={ {k: hide_user(v) for k, v in env.items()} }")
            print("    " + " | ".join(clean(argv)))


if __name__ == "__main__":
    main()
