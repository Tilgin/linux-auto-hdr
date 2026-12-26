#!/bin/sh
# Install for the current user. No root needed. Safe to run again to update.
set -eu
cd "$(dirname "$0")"
app="$HOME/.local/share/hdr-games"
units="$HOME/.config/systemd/user"
envdir="$HOME/.config/environment.d"

mkdir -p "$app/hdr_games" "$units" "$envdir"
rm -f "$app"/hdr_games/*.py
cp hdr_games/*.py "$app/hdr_games/"
cp hdr-games.service "$units/"
printf 'PROTON_ENABLE_WAYLAND=1\nPROTON_ENABLE_HDR=1\n' > "$envdir/90-hdr-games.conf"

systemctl --user daemon-reload
systemctl --user enable hdr-games
systemctl --user restart hdr-games
echo "Installed. Log out and back in so games get the Proton HDR settings."
