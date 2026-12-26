#!/usr/bin/env python3
"""Show how running games look to the system. Only reads; changes nothing."""
import os
import re

KEYS = ("HEROIC_APP_NAME", "HEROIC_APP_RUNNER", "LUTRIS_GAME_UUID", "GAME_NAME")
WINDOWS = re.compile(r"\.exe\b|wine|proton|umu", re.I)
HOME = os.path.expanduser("~")


def read(pid):
    base = f"/proc/{pid}"
    with open(f"{base}/cmdline", "rb") as f:
        argv = [a.decode(errors="replace") for a in f.read().split(b"\0") if a]
    with open(f"{base}/stat") as f:
        ppid = int(f.read().rsplit(")", 1)[1].split()[1])
    try:
        with open(f"{base}/environ", "rb") as f:
            pairs = (e.decode(errors="replace").partition("=") for e in f.read().split(b"\0"))
            env = {k: v for k, _, v in pairs if k in KEYS}
    except PermissionError:
        env = {}
    return ppid, argv, env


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
    procs = {}
    for name in os.listdir("/proc"):
        if name.isdigit() and int(name) != os.getpid():
            try:
                if os.stat(f"/proc/{name}").st_uid != os.getuid():
                    continue
                procs[int(name)] = read(name)
            except OSError:
                pass  # the process ended or isn't ours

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
