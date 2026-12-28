#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
chmod +x ./startup.sh ./open.sh ./run.sh
if [[ $(uname) == Linux ]]; then
  sudo apt-get update
  sudo apt-get install -y python3 python3-venv libusb-1.0-0 fonts-dejavu-core xdg-utils zenity
  echo 'SUBSYSTEM=="usb", ENV{DEVTYPE}=="usb_device", ATTR{idVendor}=="04b8", ATTR{idProduct}=="0202", TAG+="uaccess"' | sudo tee /etc/udev/rules.d/70-paperpal.rules >/dev/null
  sudo udevadm control --reload-rules
  echo 'Unplug and reconnect the Epson USB cable before printing.'
elif [[ $(uname) == Darwin ]]; then
  brew list libusb >/dev/null 2>&1 || brew install libusb
fi
"${PYTHON:-python3}" -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
if [[ $(uname) == Linux ]]; then
  mkdir -p "$HOME/.local/share/applications" "$HOME/.config/systemd/user"
  cat > "$HOME/.local/share/applications/paperpal.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Paperpal
Exec="$PWD/open.sh"
Icon=printer
Terminal=false
Categories=Utility;
DESKTOP
  ./startup.sh
  exec ./open.sh
else
  exec ./run.sh
fi
