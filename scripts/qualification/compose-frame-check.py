"""Verify that a device screenshot contains the expected Compose state color."""

import sys

from PIL import Image


expected, coverage = {
    "before": ((133, 209, 178), 0.6),
    "after": ((218, 145, 108), 0.6),
    "animation-idle": ((97, 55, 168), 0.035),
    "animation-completed": ((27, 139, 225), 0.035),
}[sys.argv[2]]
with Image.open(sys.argv[1]) as screenshot:
    pixels = list(screenshot.convert("RGB").resize((20, 20)).getdata())

matched = sum(all(abs(actual - wanted) <= 12 for actual, wanted in zip(pixel, expected))
              for pixel in pixels)
print(f"compose_{sys.argv[2]}_background_matches={matched}/{len(pixels)}")
if matched < len(pixels) * coverage:
    raise SystemExit(f"The expected Compose color did not cover {coverage:.1%} of the screenshot")
