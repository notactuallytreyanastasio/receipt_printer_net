#!/usr/bin/env bash
set -euo pipefail
unit="paperpal-$(id -u).service"
if ! systemctl is-enabled --quiet "$unit" 2>/dev/null; then
  systemctl --user start paperpal.service
fi
for try in {1..30}; do
  if python3 -c 'from urllib.request import urlopen; urlopen("http://127.0.0.1:8765/status", timeout=1)' 2>/dev/null; then
    exec xdg-open http://127.0.0.1:8765/
  fi
  sleep 0.3
done
zenity --error --text="Could not reach Paperpal. Check the service or run setup again."
