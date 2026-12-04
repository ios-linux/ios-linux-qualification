#!/usr/bin/env bash
set -euo pipefail

device=$1
evidence=$2
bundle=org.ioslinuxqualification.compose
app=${3:-}
work=$(mktemp -d "$RUNNER_TEMP/x86sim-compose.XXXXXX")
trap 'rm -rf "$work"' EXIT
mkdir -p "$evidence"
fixture_run=${COMPOSE_FIXTURE_RUN:-$GITHUB_RUN_ID}
[[ "$fixture_run" =~ ^[0-9]+$ ]]
device_build=false

verify_frame() {
  local state=$1
  for ((attempt = 0; attempt < 30; attempt++)); do
    if timeout 15 x86sim --phone "$device" screenshot "$evidence/compose-$state.png" &&
        "$work/.venv/bin/python" scripts/qualification/compose-frame-check.py \
          "$evidence/compose-$state.png" "$state"; then
      return 0
    fi
    sleep 2
  done
  return 1
}

{
  if [[ -z "$app" ]]; then
    printf 'waiting_for_fixture_run=%s\n' "$fixture_run"
    for ((attempt = 0; attempt < 18; attempt++)); do
      if timeout 20 gh run download "$fixture_run" --repo "$GITHUB_REPOSITORY" \
        --name synthetic-compose-simulator-fixture --dir "$work"; then
        break
      fi
      sleep 10
    done
    printf 'fixture_producer_run=%s\n' "$fixture_run"
    (cd "$work" && sha256sum -c app.sha256 && tar -xf ComposeQualification.tar)
    app="$work/Qualification.app"
    expect_marker=true
  else
    printf 'fixture_producer_run=%s\n' "$GITHUB_RUN_ID"
    device_build=true
    expect_marker=${XCROSS_SWIFT_HOST:-false}
  fi
  executable=$(python3 -c 'import plistlib, sys; print(plistlib.load(open(sys.argv[1], "rb"))["CFBundleExecutable"])' \
    "$app/Info.plist")
  test -s "$app/$executable"
  llvm-readobj-18 --macho-version-min "$app/$executable"
  python3 -m venv "$work/.venv"
  "$work/.venv/bin/python" -m pip --disable-pip-version-check install Pillow==12.1.1

  if [[ "${COMPOSE_APP_JIT:-false}" == true ]]; then
    printf 'compose_install_aot_update=disabled\n'
    export X86SIM_APP_AOT=0
  fi
  /usr/bin/time -p x86sim --phone "$device" install "$app"
  if [[ "$device_build" == true ]]; then
    installed=$(x86sim --phone "$device" get_app_container "$bundle" app)
    llvm-readobj-18 --macho-version-min "$installed/$executable" |
      tee "$evidence/xcross-installed-macho.txt"
  fi
  /usr/bin/time -p x86sim --phone "$device" launch --oslog "$bundle"
  x86sim --phone "$device" app-state "$bundle" | tee "$evidence/compose-launch-state.txt"
  render_status=0
  verify_frame before || render_status=$?
  timeout 20 x86sim --phone "$device" snapshot --json > "$evidence/compose-before.json" || true
  timeout 15 x86sim --phone "$device" logs "$bundle" > "$evidence/compose-app.log" 2>&1 || true
  timeout 15 x86sim --phone "$device" app-state "$bundle" > "$evidence/compose-final-state.txt" 2>&1 || true
  data_root=''
  if [[ "$expect_marker" == true ]]; then
    data_root=$(timeout 15 x86sim --phone "$device" get_app_container "$bundle" data) || true
  fi
  if [[ "${COMPOSE_CINTEROP:-false}" == true && -n "$data_root" && -s "$data_root/Documents/qualification-cinterop.txt" ]]; then
    interop_result=$(<"$data_root/Documents/qualification-cinterop.txt")
    printf 'swift_to_kotlin_to_c_result=%s\n' "$interop_result" | tee "$evidence/compose-cinterop.txt"
  fi
  if ((render_status != 0)); then
    timeout 55 x86sim --phone "$device" launch --terminate-running-process --oslog --console \
      "$bundle" > "$evidence/compose-relaunch-console.log" 2>&1 || true
    timeout 15 x86sim --phone "$device" app-state "$bundle" > "$evidence/compose-relaunch-state.txt" 2>&1 || true
  fi
  [[ "$render_status" == 0 ]]
  if [[ "$expect_marker" == true ]]; then
    test -n "$data_root"
    grep -Fx compose-effect-executed "$data_root/Documents/qualification.txt" |
      tee "$evidence/compose-startup-marker.txt"
    if [[ "${COMPOSE_CINTEROP:-false}" == true ]]; then
      [[ "${interop_result:-}" == 42 ]]
    fi
  fi

  /usr/bin/time -p timeout 110 x86sim --phone "$device" wait-for 'Compose reference 42' --timeout 90
  /usr/bin/time -p timeout 40 x86sim --phone "$device" tap 'Compose reference 42'
  timeout 45 x86sim --phone "$device" wait-for 'Compose reference 43' --timeout 30
  timeout 20 x86sim --phone "$device" snapshot --json > "$evidence/compose-after.json"
  verify_frame after
} 2>&1 | tee "$evidence/compose-linux.log"
