#!/usr/bin/env bash
set -euo pipefail

if swift --version | grep -q '^Swift version 6\.4\.3 '; then
  exit 0
fi
cd "$RUNNER_TEMP"
curl -fsSL --retry 2 "https://download.swift.org/swiftly/linux/swiftly-$(uname -m).tar.gz" -o swiftly.tar.gz
tar -xzf swiftly.tar.gz
./swiftly init --skip-install --quiet-shell-followup --assume-yes
source "$HOME/.local/share/swiftly/env.sh"
swiftly install --use 6.4.3
echo "$HOME/.local/share/swiftly/bin" >> "$GITHUB_PATH"
