# linux-auto-hdr

Turns HDR on when a Steam or Heroic game starts on KDE Plasma, and puts it back when the
game closes. There is no per-game setup.

It's meant for people who keep HDR off on the desktop and don't want to toggle it by
hand before and after every game.

## What it does

- Notices games started from Steam or Heroic (Lutris detection is included but untested).
- Turns HDR and wide colour gamut on for your HDR screens.
- Restores the previous setting 2 seconds after the last game closes. If you had HDR on
  already, it stays on.
- Optionally turns on Do Not Disturb and pauses Night Light while a game runs (see Settings).
- Leaves HDR alone when only a launcher is open. For Windows games it switches when the
  game's own program starts.
- Sets `PROTON_ENABLE_WAYLAND=1` and `PROTON_ENABLE_HDR=1` so Windows games can offer HDR.

It's a small Python background service: twice a second it looks at the running processes,
and it switches the screen with `kscreen-doctor`.

## Requirements

- KDE Plasma on Wayland with an HDR screen (`kscreen-doctor`)
- systemd and Python 3.11 or newer at `/usr/bin/python3`; no extra packages
- For Windows games, a Proton version with HDR support, such as GE-Proton

If a game's HDR option stays greyed out, check which Proton it uses. Valve's Proton may not
offer HDR (Proton Experimental didn't, as of December 2026); GE-Proton did. In Steam, set it
under the game's Properties, Compatibility.

So far it has had limited testing, on Nobara only.

## Install

    git clone https://github.com/Tilgin/linux-auto-hdr
    cd linux-auto-hdr
    ./install.sh

Then log out and back in. No root is needed. To update, `git pull` and run `./install.sh`
again. To remove it, run `./uninstall.sh`.

The two Proton settings apply to every Proton game. If one misbehaves (for example the
Steam overlay or controller input), remove `~/.config/environment.d/90-hdr-games.conf`
and log in again.

## Ambiglow add-on (Philips Evnia 34M2C6500 only)

Skip this unless you have this monitor. It keeps the monitor's Ambiglow lights dark and lets
them run only while a game is open, with the effect chosen in the monitor's menu.

While the lights are kept dark, the monitor greys out its Ambiglow menu. Change the effect or
brightness while a game is running.

With the monitor's USB cable connected, run this after `./install.sh`:

    ./install-ambiglow.sh

It asks for `sudo` once, to give your user access to the lighting device. To remove it, run
`./install-ambiglow.sh --remove`, also before uninstalling the app. No other monitor has
been tested.

## Settings (optional)

Create `~/.config/hdr-games/config.toml`, then run `systemctl --user restart hdr-games`:

    screens = ["DP-1"]       # default: every HDR-capable screen
    ignore = ["someprogram"] # not a game (added to the built-in list)
    extra = ["mygame"]       # program names to treat as games
    off_delay = 2            # seconds to wait after the last game closes
    do_not_disturb = true    # no notification popups while a game runs
    pause_night_light = true # normal colours while a game runs

## Known limits

- Ubisoft, EA and Battle.net games are detected when started through Steam or Heroic. This
  has only been tested with made-up process lists. If one is missed, add its program name
  under `extra`.
- Some games added to Heroic by hand aren't detected yet. Add them under `extra` too.
- Other desktops (GNOME, Hyprland and so on) aren't supported.

## Troubleshooting

    systemctl --user status hdr-games
    journalctl --user -u hdr-games -e

To run the tests: `python3 -m unittest`

## License

MIT, see [LICENSE](LICENSE).
