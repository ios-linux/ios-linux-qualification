#!/usr/bin/env bash
set -euo pipefail

# The Ubuntu 24.04 libimobiledevice package lacks the subscription API used by
# x86Sim's pinned xtool fork. Build the upstream dependencies on the runner.
sudo apt-get update -qq
sudo apt-get install -y --no-install-recommends autoconf automake libtool \
  libcurl4-openssl-dev libssl-dev libusb-1.0-0-dev liblzma-dev \
  libheif-examples poppler-utils
prefix="$RUNNER_TEMP/imobiledevice"
work=$(mktemp -d "$RUNNER_TEMP/imobiledevice-source.XXXXXX")
trap 'rm -rf "$work"' EXIT
export PKG_CONFIG_PATH="$prefix/lib/pkgconfig${PKG_CONFIG_PATH:+:$PKG_CONFIG_PATH}"
export LD_LIBRARY_PATH="$prefix/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
while read -r repository release; do
  git clone --quiet --depth 1 --branch "$release" \
    "https://github.com/libimobiledevice/$repository.git" "$work/$repository"
  (
    cd "$work/$repository"
    printf 'Building %s %s at %s\n' "$repository" "$release" "$(git rev-parse HEAD)"
    ./autogen.sh --prefix="$prefix" --without-cython
    make -j"$(nproc)"
    make install
  )
done <<'RELEASES'
libplist 2.8.1
libimobiledevice-glue 1.3.3
libtatsu 1.1.1
libusbmuxd 2.1.1
libimobiledevice 1.4.0
RELEASES
pkg-config --modversion libimobiledevice-1.0
printf 'PKG_CONFIG_PATH=%s\nLD_LIBRARY_PATH=%s\n' "$PKG_CONFIG_PATH" "$LD_LIBRARY_PATH" >> "$GITHUB_ENV"
