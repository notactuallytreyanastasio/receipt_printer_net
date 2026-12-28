#!/usr/bin/env bash
# Exercise both startup plans with service management and privileged writes mocked.
set -euo pipefail
export HOME="$(mktemp -d)"
trap 'rm -rf "$HOME"' EXIT
export log="$HOME/calls"
uname() { echo Linux; }
zenity() { return 1; }
systemctl() {
  echo "$*" >> "$log"
  case "$*" in *is-enabled*|cat*) return 1;; esac
}
getent() { return 0; }
sudo() {
  echo "$*" >> "$log"
  if [[ $1 == tee ]]; then cat > "$HOME/$(basename "$2")"; fi
}
export -f uname zenity systemctl getent sudo
bash startup.sh
grep -q -- '--user start paperpal.service' "$log"
if grep -q 'enable --now' "$log"; then exit 1; fi
bash startup.sh on
unit="paperpal-$(id -u).service"
grep -q "enable --now $unit" "$log"
grep -q "^User=$(id -u)$" "$HOME/$unit"
grep -q '^WantedBy=multi-user.target' "$HOME/$unit"
grep -q 'paperpal-usb' "$HOME/70-paperpal.rules"
if [[ -n "${GITHUB_ACTIONS:-}" ]] && command -v systemd-analyze >/dev/null; then
  mkdir -p .venv/bin
  if [[ ! -e .venv/bin/python ]]; then ln -s "$(command -v python3)" .venv/bin/python; fi
  systemd-analyze verify "$HOME/$unit" "$HOME/.config/systemd/user/paperpal.service"
fi
