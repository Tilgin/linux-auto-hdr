#!/bin/sh
# Undo install.sh. Your settings file in ~/.config/hdr-games is kept.
set -eu
# Stopping the service also puts HDR back the way it was.
systemctl --user disable --now hdr-games || true
rm -f "$HOME/.config/systemd/user/hdr-games.service" \
      "$HOME/.config/environment.d/90-hdr-games.conf"
rm -rf "$HOME/.local/share/hdr-games"
systemctl --user daemon-reload
echo "Removed. Log out and back in to drop the Proton HDR settings."
