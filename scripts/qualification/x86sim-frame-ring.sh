#!/usr/bin/env bash
set -euo pipefail

device=$1
evidence=$2
runtime_dir="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
ring="$runtime_dir/x86sim-a64-$device-simfb.ring"
app="$X86SIM_CI_DIR/appimage/AppRun"
ctl() {
  env SHELL=/bin/bash "$app" shell -c \
    'exec "$X86SIM_APP/tools/launcher/target/release/x86sim-ctl" "$@"' x86sim-ring "$@"
}
stop_at=$((SECONDS + 240))
captured=0
set +e
while (( SECONDS < stop_at )); do
  if [[ -s "$ring" ]]; then
    printf '\n%s ring=%s\n' "$(date -u +%FT%TZ)" "$ring"
    ctl framecheck "$ring" stats
    if (( captured < 8 )); then
      name=$(printf 'guest-frame-%02d.png' "$((captured + 1))")
      if ctl fb2png "$ring" "$evidence/$name"; then
        captured=$((captured + 1))
      fi
    fi
    if ctl framecheck "$ring" home; then
      ctl fb2png "$ring" "$evidence/home-ring.png"
      export SIMFB_RING_LINUX="$ring"
      if x86sim check --no-aot > "$evidence/guest-ready.txt" 2>&1 &&
        x86sim --phone "$device" wait home 30; then
        break
      fi
      timeout 12 x86sim --phone "$device" snapshot --json > "$evidence/early-accessibility.json" 2>&1
    fi
  else
    printf '%s ring absent\n' "$(date -u +%FT%TZ)"
  fi
  sleep 12
done | tee "$evidence/ring-observations.txt"
test -s "$evidence/home-ring.png"
