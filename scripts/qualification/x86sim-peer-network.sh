#!/usr/bin/env bash
set -euo pipefail

host=$1
join=$2
evidence=$3
bundle=$4

{
  echo 'transport=IPv4 TCP loopback; endpoint supplied by the host app'
  start=$SECONDS
  token=$(openssl rand -hex 16)
  host_documents=$(x86sim --phone "$host" get_app_container "$bundle" data)/Documents
  join_documents=$(x86sim --phone "$join" get_app_container "$bundle" data)/Documents
  host_ready="$host_documents/peer-ready.txt"
  host_result="$host_documents/peer-result.txt"
  join_result="$join_documents/peer-result.txt"
  [[ "$host_documents" != "$join_documents" ]]
  rm -f "$host_ready" "$host_result" "$join_result"
  timeout 45 x86sim --phone "$host" launch --terminate-running-process \
    --env QUALIFICATION_PEER_ROLE=host --env "QUALIFICATION_PEER_TOKEN=$token" "$bundle" >/dev/null
  for ((attempt = 0; attempt < 45; attempt++)); do
    [[ ! -s "$host_ready" && ! -s "$host_result" ]] || break
    sleep 1
  done
  if [[ ! -s "$host_ready" ]]; then
    if [[ -s "$host_result" ]]; then cat "$host_result"; fi
    echo 'Host app did not publish a listening port.'
    exit 1
  fi
  port=$(<"$host_ready")
  [[ "$port" =~ ^[0-9]{1,5}$ ]]
  date -u '+host_ready=%Y-%m-%dT%H:%M:%SZ'
  timeout 45 x86sim --phone "$join" launch --terminate-running-process \
    --env QUALIFICATION_PEER_ROLE=join --env "QUALIFICATION_PEER_TOKEN=$token" \
    --env "QUALIFICATION_PEER_PORT=$port" "$bundle" >/dev/null
  for ((attempt = 0; attempt < 55; attempt++)); do
    [[ ! -s "$join_result" ]] || break
    sleep 1
  done
  if [[ -s "$join_result" ]]; then cat "$join_result"; fi
  for ((attempt = 0; attempt < 5; attempt++)); do
    [[ ! -s "$host_result" ]] || break
    sleep 1
  done
  if [[ -s "$host_result" ]]; then cat "$host_result"; fi
  printf 'launch_and_exchange_wall_seconds=%s\n' "$((SECONDS - start))"
  date -u '+finished=%Y-%m-%dT%H:%M:%SZ'
  grep -Fxq 'host passed rounds=2' "$host_result"
  grep -Fxq 'join passed rounds=2' "$join_result"
} 2>&1 | tee "$evidence/peer-network.log"
