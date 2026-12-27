#!/bin/sh
# Optional add-on for the Philips Evnia 34M2C6500. Run ./install.sh first.
# Asks for sudo once, to give your user access to the monitor's lights.
# "./install-ambiglow.sh --remove" undoes it.
set -eu
rule=/etc/udev/rules.d/60-ambiglow.rules
config="$HOME/.config/hdr-games/config.toml"

fail() { echo "Not installed: $1" >&2; exit 1; }
reload() {
  sudo udevadm control --reload
  sudo udevadm trigger --subsystem-match=hidraw
}
unset_ambiglow() {
  [ ! -f "$config" ] || sed -i -e '/^[[:space:]]*ambiglow[[:space:]]*=/d' -e '$a\' "$config"
}

if [ "${1:-}" = --remove ]; then
  unset_ambiglow
  systemctl --user try-restart hdr-games  # stopping hands the lights back to the monitor
  sudo rm -f "$rule"
  reload
  echo "Ambiglow add-on removed."
  exit 0
fi

[ -d "$HOME/.local/share/hdr-games" ] || fail "run ./install.sh first."
grep -qs '0CF2:0000B208' /sys/class/hidraw/hidraw*/device/uevent ||
  fail "no 34M2C6500 lighting device found. Is the monitor's USB cable connected?"

echo 'KERNEL=="hidraw*", ATTRS{idVendor}=="0cf2", ATTRS{idProduct}=="b208", TAG+="uaccess"' |
  sudo tee "$rule" >/dev/null
reload
mkdir -p "${config%/*}"
unset_ambiglow
echo 'ambiglow = true' >> "$config"
systemctl --user restart hdr-games
echo "Installed. Ambiglow now lights up only while a game runs."
