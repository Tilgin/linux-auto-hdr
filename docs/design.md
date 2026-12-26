# Auto HDR for games: design (approved, built in two stages)

## Goal
On Nobara (KDE Plasma), HDR turns on when a game starts and goes back when it closes, with no per-game setup.

## Must not
- Turn HDR on for Steam, Heroic, Lutris or any other launcher on its own.
- Turn HDR off if the user had already switched it on.

## Approaches
- **A. Background watcher (chosen):** no per-game setup, but needs detection rules per launcher.
- **B. GameMode hooks:** little code, but Steam needs a launch option on every game.
- **C. Launch scripts:** simplest, but needs setup on every game or launcher.

## How it works
A small Python program (standard library only) runs as a systemd user service. Twice a second it looks at the running processes. Only your own processes are looked at. A process counts as a game only if it carries a launcher's mark:

| Launcher | Mark |
|---|---|
| Steam | started through `reaper SteamLaunch AppId=...` |
| Heroic | has `HEROIC_APP_NAME` in its environment |
| Lutris | has `LUTRIS_GAME_UUID` and `GAME_NAME` in its environment |

- First game starts: save the current HDR state, then turn HDR on with `kscreen-doctor`.
- Last game closes: restore the saved state.
- Crash or power cut: the saved state is kept on disk and restored at the next start.

## Stages
1. Steam, Heroic and Lutris games, detected by the marks above.
2. Fewer gaps:
   - Launchers inside launchers (Battle.net, EA app, Ubisoft Connect): ignore the launcher's own programs and helpers, and count another program from a game folder as the game. The same rule makes HDR wait past a publisher launcher that Steam opens.
   - Heroic's game list: read which games were added by hand and watch for their program files.

With Wine or Proton, a game counts only once its own Windows program is running, not while
wrappers or launchers are starting.

## Settings (one small text file)
- Screens: which to switch (default: every HDR-capable one).
- Ignore list: entries that look like games but aren't.
- Extra games: program names to treat as games.

## Proton
`~/.config/environment.d/` sets `PROTON_ENABLE_WAYLAND=1` and `PROTON_ENABLE_HDR=1`. Windows games need a Proton version that supports this, such as GE-Proton.

## Known limits
- Until Heroic's game list is read, some hand-added Heroic games need "extra games".
- Stage 2 timing: HDR switches as the game program starts, so a game that checks very quickly could miss it.
- A launcher update could add a helper that looks like a game. Fix: ignore list.

## Not in the first version
Window or tray icon, per-game profiles, other desktops.
