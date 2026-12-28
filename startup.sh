#!/usr/bin/env bash
# Ubuntu Desktop. Run as your own user. Only the system installation needs sudo.
set -euo pipefail
cd "$(dirname "$0")"
[[ $(uname) == Linux && $EUID != 0 ]] || { echo "Run this as your Ubuntu desktop user."; exit 1; }
if [[ ! "$PWD$HOME" =~ ^[a-zA-Z0-9_./@+[:blank:]-]+$ ]]; then
  echo "Please use a simple folder path for Paperpal."
  exit 2
fi
mode=${1:-ask}
unit="paperpal-$(id -u).service"
if [[ $mode == ask ]]; then
  if systemctl is-enabled --quiet "$unit" 2>/dev/null; then
    mode=on
  elif zenity --question --default-cancel --title="Paperpal startup" \
      --ok-label="Start at boot" --cancel-label="Only when opened" \
      --text="Start Paperpal when this computer boots, even before sign-in?\n\nAnyone using this computer can reach the local app while it runs. Automatic printing is a separate setting."; then
    mode=on
  else
    mode=off
  fi
fi
case "$mode" in
  on|off) ;;
  *) echo 'Use ./startup.sh on or ./startup.sh off'; exit 2 ;;
esac
dest="$HOME/.config/systemd/user/paperpal.service"
mkdir -p "$(dirname "$dest")"
# The system service and the on-demand user service must never poll together.
systemctl --user stop paperpal.service 2>/dev/null || true
if systemctl --user is-enabled --quiet paperpal.service 2>/dev/null; then
  systemctl --user disable paperpal.service
fi
if systemctl cat "$unit" >/dev/null 2>&1; then
  sudo systemctl disable --now "$unit"
fi
cat > "$dest" <<UNIT
[Unit]
Description=Paperpal local printer and mailbox
[Service]
WorkingDirectory=$PWD
Environment=PAPERPAL_HEADLESS=1
ExecStart="$PWD/.venv/bin/python" -m paperpal
Restart=on-failure
RestartSec=10
UNIT
systemctl --user daemon-reload
if [[ $mode == on ]]; then
  # Give only this service access to the matching USB device before login.
  getent group paperpal-usb >/dev/null || sudo groupadd --system paperpal-usb
  echo 'SUBSYSTEM=="usb", ENV{DEVTYPE}=="usb_device", ATTR{idVendor}=="04b8", ATTR{idProduct}=="0202", GROUP="paperpal-usb", MODE="0660", TAG+="uaccess"' | sudo tee /etc/udev/rules.d/70-paperpal.rules >/dev/null
  sudo udevadm control --reload-rules
  {
    echo '[Unit]'
    echo 'Description=Paperpal background receiver'
    echo "RequiresMountsFor=\"$PWD\" \"$HOME\""
    echo '[Service]'
    echo "User=$(id -u)"
    echo 'SupplementaryGroups=paperpal-usb'
    echo 'NoNewPrivileges=yes'
    echo "WorkingDirectory=$PWD"
    echo 'Environment=PAPERPAL_HEADLESS=1'
    echo "ExecStart=\"$PWD/.venv/bin/python\" -m paperpal"
    echo 'Restart=on-failure'
    echo 'RestartSec=10'
    echo '[Install]'
    echo 'WantedBy=multi-user.target'
  } | sudo tee "/etc/systemd/system/$unit" >/dev/null
  sudo systemctl daemon-reload
  sudo systemctl enable --now "$unit"
  echo "Paperpal will start at boot."
else
  systemctl --user start paperpal.service
  echo "Paperpal will start only when opened."
fi
