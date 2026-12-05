#!/usr/bin/env bash
# Construct a destination-specific Linux executable view of a staged Xcode toolchain.
set -euo pipefail
[[ ${GITHUB_ACTIONS:-} == true ]]
dest=$1
llvm_tools=$2
apple_usr=$3
mkdir "$dest"
mkdir "$dest/bin" "$dest/lib"
for spec in ld:ld64.lld libtool:llvm-libtool-darwin strip:llvm-strip dsymutil:dsymutil clang:clang clang++:clang++; do
  src=$llvm_tools/bin/${spec#*:}
  test -x "$src"
  ln -s "$src" "$dest/bin/${spec%:*}"
done
for dir in clang swift; do
  test -d "$apple_usr/lib/$dir"
  ln -s "$apple_usr/lib/$dir" "$dest/lib/$dir"
done
