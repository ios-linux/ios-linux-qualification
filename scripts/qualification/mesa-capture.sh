#!/usr/bin/env bash
# Root-owned copy installed as a kernel core_pipe helper on an ephemeral Actions VM.
set -eu
pid=$1
tid=${2:-$pid}
exe=$(readlink "/proc/$pid/exe") || exit 0
[[ ${exe##*/} == mtlvk ]] || exit 0
umask 077
tmp=$(mktemp /mnt/mesa-core.XXXXXX)
trap 'rm -f "$tmp"' EXIT
out=/mnt/mesa-faults/$pid.stack
{
  printf 'Crash PID %s, TID %s\n' "$pid" "$tid"
  cat "/proc/$pid/task/$tid/comm" || true
  # The core's mapping notes may omit anonymous JIT mappings.
  printf '\n/proc/%s/maps at core capture\n' "$pid"
  cat "/proc/$pid/maps" || true
  cat > "$tmp"
  gdb -nx -batch -iex 'set auto-load off' -ex 'set print frame-arguments none' \
    -ex 'info sharedlibrary' -ex 'info registers' -ex 'print $_siginfo' \
    -ex 'x/16i $rip' -ex 'info proc mappings' -ex 'thread apply all bt 20' \
    "$exe" "$tmp"
} > "$out" 2>&1
