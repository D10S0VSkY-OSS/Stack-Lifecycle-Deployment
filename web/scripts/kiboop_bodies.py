# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Builds the eyeless Kiboop bodies (public/kiboops/<name>-body.webp) from the OpenDots PNGs.

The eyes are drawn live on top (features/assistant/ui/kiboop.tsx) so they can look, blink
and sleep; here they are painted out by diffusing the surrounding shading into them.
Run: python3 -I web/scripts/kiboop_bodies.py web/public/kiboops
"""

import sys
from collections import deque

from PIL import Image

# Eye boxes in the 512px originals: (x0, x1, y0, y1). The mouth stays painted in.
EYES = {
    "blue": [(157, 205, 208, 271), (305, 353, 208, 270)],
    "mint": [(173, 213, 231, 282), (296, 332, 231, 282)],
    "orange": [(177, 217, 193, 245), (309, 348, 172, 223)],
    "purple": [(156, 204, 196, 254), (304, 352, 196, 254)],
}
# The right arm, cut off to wave: rows ya..yb, right of a line from (xa, ya) to (xb, yb).
ARMS = {
    "blue": (284, 404, 446, 410),
    "mint": (282, 394, 428, 418),
    "orange": (266, 382, 412, 418),
    "purple": (290, 414, 428, 406),
}
GROW = 6  # px around the dark eye, to take its anti-aliased rim too
ROUNDS = 400


def eye_mask(px, box):
    x0, x1, y0, y1 = box
    dark = {
        (x, y)
        for x in range(x0, x1 + 1)
        for y in range(y0, y1 + 1)
        if sum(px[x, y][:3]) < 330
    }
    mask, edge = set(dark), deque((p, 0) for p in dark)
    while edge:
        (x, y), d = edge.popleft()
        for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if n not in mask and d < GROW:
                mask.add(n)
                edge.append((n, d + 1))
    return mask


def paint_out(px, mask):
    for p in mask:
        px[p] = (0, 0, 0, 255)
    known = lambda p: p not in mask  # noqa: E731
    value = {}
    for _ in range(ROUNDS):
        for x, y in mask:
            around = [n for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1))]
            src = [px[n] if known(n) else value.get(n) for n in around]
            src = [s for s in src if s]
            if src:
                value[(x, y)] = tuple(sum(c[i] for c in src) // len(src) for i in range(4))
    for p in mask:
        px[p] = value[p]


def cut_arm(image, arm):
    """Moves the arm's pixels from the body to a same-size layer of their own."""
    ya, yb, xa, xb = arm
    hand = Image.new("RGBA", image.size)
    body, layer = image.load(), hand.load()
    for y in range(ya, yb + 1):
        edge = xa + (xb - xa) * (y - ya) / (yb - ya)
        for x in range(int(edge), image.width):
            layer[x, y], body[x, y] = body[x, y], (0, 0, 0, 0)
    return hand


def main(folder):
    for name, boxes in EYES.items():
        image = Image.open(f"{folder}/{name}.png").convert("RGBA")
        px = image.load()
        for box in boxes:
            paint_out(px, eye_mask(px, box))
        hand = cut_arm(image, ARMS[name])
        for layer, part in ((image, "body"), (hand, "hand")):
            layer.resize((256, 256), Image.LANCZOS).save(f"{folder}/{name}-{part}.webp", quality=90)
        print(name, "ok")


if __name__ == "__main__":
    main(sys.argv[1])
