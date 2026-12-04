"""Correct the pinned action wrapper's dispatch for the release's split AOT CLI."""

from pathlib import Path
import sys

path = Path(sys.argv[1])
source = path.read_text()
old = r'''printf '#!/bin/sh\nexec "%s/appimage/AppRun" x86sim "$@"\n' "$CI_DIR"'''
new = r'''printf '#!/bin/sh\nif [ "${1:-}" = aot ]; then exec "%s/appimage/AppRun" "$@"; fi\nexec "%s/appimage/AppRun" x86sim "$@"\n' "$CI_DIR" "$CI_DIR"'''
if source.count(old) != 1:
    sys.exit("Pinned action wrapper changed; review its AppImage routing")
path.write_text(source.replace(old, new))
