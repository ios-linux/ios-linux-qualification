#!/usr/bin/env bash
# Root-owned copy installed as a kernel core_pipe helper on an ephemeral Actions VM.
set -eu
pid=$1
exe=$(readlink "/proc/$pid/exe") || exit 0
[[ ${exe##*/} == mtlvk ]] || exit 0
umask 077
tmp=$(mktemp /mnt/mesa-core.XXXXXX)
trap 'rm -f "$tmp"' EXIT
cat > "$tmp"
out=/mnt/mesa-faults/$pid.stack
gdb -nx -batch -iex 'set auto-load off' -ex 'set print frame-arguments none' -ex 'info sharedlibrary' -ex 'thread apply all bt 24' "$exe" "$tmp" > "$out" 2>&1
