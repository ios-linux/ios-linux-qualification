#!/usr/bin/env bash
# The standard Ubuntu runner has no usable NVIDIA encoder. The x86Sim v0.11
# recorder otherwise chooses NVENC merely when FFmpeg advertises its name.
set -euo pipefail
binary="${QUALIFICATION_FFMPEG_BIN:?}"
if [[ "$*" == '-hide_banner -encoders' ]]; then
  "$binary" "$@" | awk '$2 != "h264_nvenc" && $2 != "hevc_nvenc"'
else
  exec "$binary" "$@"
fi
