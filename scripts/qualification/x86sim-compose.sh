#!/usr/bin/env bash
set -euo pipefail

device=$1
evidence=$2
bundle=org.ioslinuxqualification.compose
work=$(mktemp -d "$RUNNER_TEMP/x86sim-compose.XXXXXX")
trap 'rm -rf "$work"' EXIT
fixture_run=${COMPOSE_FIXTURE_RUN:-$GITHUB_RUN_ID}
[[ "$fixture_run" =~ ^[0-9]+$ ]]

verify_frame() {
  local state=$1
  for ((attempt = 0; attempt < 30; attempt++)); do
    if x86sim --phone "$device" screenshot "$evidence/compose-$state.png" &&
        "$work/.venv/bin/python" scripts/qualification/compose-frame-check.py \
          "$evidence/compose-$state.png" "$state"; then
      return 0
    fi
    sleep 2
  done
  return 1
}

{
  for ((attempt = 0; attempt < 45; attempt++)); do
    if gh run download "$fixture_run" --repo "$GITHUB_REPOSITORY" \
      --name synthetic-compose-simulator-fixture --dir "$work"; then
      break
    fi
    sleep 15
  done
  printf 'fixture_producer_run=%s\n' "$fixture_run"
  (cd "$work" && sha256sum -c app.sha256 && tar -xf ComposeQualification.tar)
  app="$work/Qualification.app"
  test -s "$app/Qualification"
  llvm-readobj-18 --macho-version-min "$app/Qualification"
  python3 -m venv "$work/.venv"
  "$work/.venv/bin/python" -m pip --disable-pip-version-check install Pillow==12.1.1

  /usr/bin/time -p x86sim --phone "$device" install "$app"
  /usr/bin/time -p x86sim --phone "$device" launch "$bundle"
  x86sim --phone "$device" app-state "$bundle"
  render_status=0
  verify_frame before || render_status=$?
  x86sim --phone "$device" snapshot --json > "$evidence/compose-before.json" || true
  x86sim --phone "$device" logs Qualification > "$evidence/compose-app.log" 2>&1 || true
  data_root=$(x86sim --phone "$device" get_app_container "$bundle" data)
  if [[ -f "$data_root/Documents/qualification.txt" ]]; then
    cat "$data_root/Documents/qualification.txt" | tee "$evidence/compose-startup-marker.txt"
  fi
  [[ "$render_status" == 0 ]]
  grep -Fx compose-effect-executed "$evidence/compose-startup-marker.txt"

  /usr/bin/time -p x86sim --phone "$device" wait-for 'Compose reference 42' --timeout 90
  /usr/bin/time -p x86sim --phone "$device" tap 'Compose reference 42'
  x86sim --phone "$device" wait-for 'Compose reference 43' --timeout 30
  x86sim --phone "$device" snapshot --json > "$evidence/compose-after.json"
  verify_frame after
} 2>&1 | tee "$evidence/compose-linux.log"
