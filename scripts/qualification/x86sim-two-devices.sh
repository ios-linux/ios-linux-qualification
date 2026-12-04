#!/usr/bin/env bash
set -euo pipefail

primary=$1
peer=qualification-peer
evidence=$2
bundle=org.ioslinuxqualification.reference
app="$RUNNER_TEMP/Qualification.app"
test -s "$app/Qualification"
trap 'x86sim stop "$peer" || true' EXIT

# Device selection must resolve the framebuffer for each phone independently.
unset SIMFB_RING SIMFB_RING_LINUX
export X86SIM_NO_AUTO_AOT=1
case "$BOOT_EXPERIMENT" in
  no-watchdog) export A64_BOOTWATCH=0 ;;
  extended-watchdog) export A64_STALL_NOFRAME=420 ;;
  signal-bootstrap) export A64_BOOTSTRAP_DONE=1 ;;
esac

{
  date -u '+second_boot_start=%Y-%m-%dT%H:%M:%SZ'
  /usr/bin/time -p x86sim device create --model 'iPhone 17 Pro' "$peer"
  x86sim fidelity "$peer" fast
  x86sim limits --json > "$evidence/two-device-limits-before.json"
  # The previous four-CPU host reported load 9.8 against its default 8.0 threshold.
  printf 'second_boot_X86SIM_MAX_LOAD=4x\n'
  X86SIM_MAX_LOAD=4x /usr/bin/time -p x86sim start "$peer" --wait 120
  /usr/bin/time -p timeout 620 x86sim --phone "$peer" wait home 600
  date -u '+second_home_ready=%Y-%m-%dT%H:%M:%SZ'
  x86sim device list
  x86sim limits --json > "$evidence/two-device-limits.json"
  /usr/bin/time -p x86sim --phone "$peer" install "$app"
  x86sim --phone "$primary" terminate "$bundle" || true
  for device in "$primary" "$peer"; do
    x86sim --phone "$device" launch "$bundle"
    x86sim --phone "$device" wait-for 'Qualification count: 0' --timeout 120
  done

  /usr/bin/time -p x86sim --phone "$primary" tap 'button:Increment'
  x86sim --phone "$primary" wait-for 'Qualification count: 1' --timeout 30
  x86sim --phone "$peer" wait-for 'Qualification count: 0' --timeout 30
  x86sim --phone "$peer" screenshot "$evidence/two-device-peer-unchanged.png"
  /usr/bin/time -p x86sim --phone "$peer" tap 'button:Increment'
  x86sim --phone "$peer" wait-for 'Qualification count: 1' --timeout 30

  x86sim --phone "$primary" snapshot --json > "$evidence/two-device-primary.json" &
  primary_capture=$!
  x86sim --phone "$peer" snapshot --json > "$evidence/two-device-peer.json"
  wait "$primary_capture"
  for device in "$primary" "$peer"; do
    x86sim --phone "$device" screenshot "$evidence/two-device-$device.png"
  done
  free -m
  df -h /mnt
  if [[ "${PEER_NETWORK:-false}" == true ]]; then
    bash scripts/qualification/x86sim-peer-network.sh "$primary" "$peer" "$evidence" "$bundle"
  fi
  if [[ "${PARALLEL_UI:-false}" == true ]]; then
    primary_result=0
    peer_result=0
    driver=$(command -v x86sim)
    bash integrations/ui-test-actions/x86sim-session.sh "$primary" \
      "$evidence/parallel-primary" "$driver" real-ios-guest &
    primary_session=$!
    bash integrations/ui-test-actions/x86sim-session.sh "$peer" \
      "$evidence/parallel-peer" "$driver" real-ios-guest &
    peer_session=$!
    wait "$primary_session" || primary_result=$?
    wait "$peer_session" || peer_result=$?
    printf 'primary_session_exit=%s\npeer_session_exit=%s\n' "$primary_result" "$peer_result"
    [[ "$primary_result" == 0 && "$peer_result" == 0 ]]
  fi
} 2>&1 | tee "$evidence/two-devices.log"
