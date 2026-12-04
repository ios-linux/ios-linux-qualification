#!/usr/bin/env bash
set -euo pipefail

mode=$1
device=$2
slot=$3
evidence="$RUNNER_TEMP/runtime-evidence/overlay"
bundle=org.ioslinuxqualification.reference
overlay_address=10.204.0.1
attempt="$GITHUB_RUN_ATTEMPT"
mkdir -p "$evidence"
documents=$(timeout 25 x86sim --phone "$device" get_app_container "$bundle" data)/Documents
source_hash=$(sha256sum fixtures/x86sim-uikit/PeerNetwork.m | cut -d ' ' -f 1)
room=$(printf 'qualification-overlay-%s-%s' "$GITHUB_RUN_ID" "$attempt" | sha256sum | cut -c 1-32)

launch_role() {
  local role=$1
  shift
  timeout 60 x86sim --phone "$device" launch --terminate-running-process \
    --env "QUALIFICATION_PEER_ROLE=$role" --env "QUALIFICATION_PEER_TOKEN=$room" \
    --env QUALIFICATION_PEER_PRIVATE_OVERLAY=1 --env QUALIFICATION_PEER_ROUNDS=4 "$@" "$bundle"
}

collect_result() {
  if [[ -s "$documents/peer-result.txt" ]]; then
    cp "$documents/peer-result.txt" "$evidence/app-result.txt"
  fi
  sudo wg show ui-wg latest-handshakes | awk '{print $2}' > "$evidence/latest-handshake.txt" || true
  sudo wg show ui-wg transfer | awk '{print "received_bytes=" $2 "\nsent_bytes=" $3}' > "$evidence/transfer.txt" || true
  timeout 20 x86sim --phone "$device" screenshot "$evidence/device.png" > "$evidence/screenshot.log" 2>&1 || true
}

wait_result() {
  local expected=$1
  for ((attempts=0; attempts<175; attempts++)); do
    [[ ! -s "$documents/peer-result.txt" ]] || break
    sleep 1
  done
  cat "$documents/peer-result.txt"
  grep -Fxq "$expected" "$documents/peer-result.txt"
}

case "$mode" in
  advertise)
    [[ "$slot" == 1 ]]
    rm -f "$documents/peer-ready.txt" "$documents/peer-result.txt"
    launch_role host
    for ((attempts=0; attempts<50; attempts++)); do
      [[ ! -s "$documents/peer-ready.txt" && ! -s "$documents/peer-result.txt" ]] || break
      sleep 1
    done
    if [[ ! -s "$documents/peer-ready.txt" ]]; then
      collect_result
      exit 1
    fi
    port=$(<"$documents/peer-ready.txt")
    [[ "$port" =~ ^[0-9]{1,5}$ ]]
    (( port > 0 && port <= 65535 ))
    ss -H -lnt "sport = :$port" | tee "$evidence/private-listener.txt" |
      awk -v expected="$overlay_address:$port" 'NF { seen++; if ($4 == expected) matched++ } END { exit !(seen == 1 && matched == 1) }'
    jq -n --arg address "$overlay_address" --argjson port "$port" --arg sha "$source_hash" \
      '{address:$address, port:$port, source_sha256:$sha}' > "$evidence/ready.json"
    ;;
  assert-host)
    [[ "$slot" == 1 ]]
    trap collect_result EXIT
    wait_result 'host passed rounds=4'
    ;;
  join)
    [[ "$slot" == 2 ]]
    trap collect_result EXIT
    connection="$RUNNER_TEMP/overlay-address"
    for ((attempts=0; attempts<35; attempts++)); do
      if gh run download "$GITHUB_RUN_ID" -R "$GITHUB_REPOSITORY" \
          -n "x86sim-overlay-listener-$attempt" -D "$connection" 2>/dev/null; then
        break
      fi
      sleep 3
    done
    port=$(jq -er --arg address "$overlay_address" --arg sha "$source_hash" \
      'select(.address == $address and .source_sha256 == $sha) | .port |
       select(type == "number" and (. == floor) and . > 0 and . <= 65535)' "$connection/ready.json")
    gh api "repos/$GITHUB_REPOSITORY/actions/runs/$GITHUB_RUN_ID/attempts/$attempt/jobs" |
      jq -e '[.jobs[] | select(.name == "runtime (runner 1)" or .name == "runtime (runner 2)") | .runner_id] |
        length == 2 and all(.[]; . > 0) and (unique | length == 2)' > "$evidence/distinct-standard-runners.json"
    rm -f "$documents/peer-result.txt" "$documents/peer-timings.json"
    launch_role join --env "QUALIFICATION_PEER_PORT=$port"
    wait_result 'join passed rounds=4'
    cp "$documents/peer-timings.json" "$evidence/client-timings.json"
    jq -e '[.samples[].round] == [1,2,3,4] and
      all(.samples[]; .connect_and_exchange_ms >= 0)' "$evidence/client-timings.json"
    ;;
  *) exit 2 ;;
esac
