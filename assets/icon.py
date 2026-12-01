#!/usr/bin/env python3
"""Generate assets/icon.png — the plugin icon for Beautiful DevOps.

A simple original mark: a hexagon cluster with three connected nodes —
platform, data, and edge wired into one contract.

Stdlib only (zlib + struct). Run from the repo root:

    python3 assets/icon.py
"""

from __future__ import annotations

import math
import struct
import zlib
from pathlib import Path
from typing import List, Tuple

SIZE = 512
BG = (13, 27, 42)        # deep blue-black field
INK = (214, 228, 240)    # glyph strokes
ACCENT = (86, 156, 214)  # node fill


def image() -> List[List[Tuple[int, int, int]]]:
    px = [[BG for _ in range(SIZE)] for _ in range(SIZE)]

    def stroke(x: int, y: int, color=INK, width: int = 14) -> None:
        half = width // 2
        for dx in range(-half, half + 1):
            for dy in range(-half, half + 1):
                a, b = x + dx, y + dy
                if 0 <= a < SIZE and 0 <= b < SIZE:
                    px[b][a] = color

    def line(x0: int, y0: int, x1: int, y1: int, color=INK, width: int = 14) -> None:
        steps = max(abs(x1 - x0), abs(y1 - y0), 1)
        for i in range(steps + 1):
            x = round(x0 + (x1 - x0) * i / steps)
            y = round(y0 + (y1 - y0) * i / steps)
            stroke(x, y, color, width)

    def fill_circle(cx: int, cy: int, radius: int, color) -> None:
        for y in range(max(0, cy - radius), min(SIZE, cy + radius + 1)):
            span = int(math.sqrt(max(0, radius * radius - (y - cy) ** 2)))
            for x in range(max(0, cx - span), min(SIZE, cx + span + 1)):
                px[y][x] = color

    def hexagon(center: Tuple[int, int], radius: int, width: int = 16) -> None:
        cx, cy = center
        pts: List[Tuple[float, float]] = []
        for i in range(6):
            angle = math.pi / 3 * i + math.pi / 6
            pts.append((cx + radius * math.cos(angle), cy + radius * math.sin(angle)))
        for i in range(6):
            x0, y0 = pts[i]
            x1, y1 = pts[(i + 1) % 6]
            line(int(x0), int(y0), int(x1), int(y1), width=width)

    # The cluster edge: a pointy-top hexagon, drawn flat and even.
    hexagon((256, 256), 176)

    # Three nodes on the hexagon's edge, wired to the center node.
    ring = []
    for i in (0, 2, 4):
        angle = math.pi / 3 * i + math.pi / 6
        ring.append((256 + int(128 * math.cos(angle)), 256 + int(128 * math.sin(angle))))
    for x, y in ring:
        line(256, 256, x, y, width=10)
    for x, y in ring:
        fill_circle(x, y, 48, INK)
        fill_circle(x, y, 40, ACCENT)
    fill_circle(256, 256, 56, INK)
    fill_circle(256, 256, 38, BG)

    return px


def write_png(path: Path, px) -> None:
    raw = bytearray()
    for row in px:
        raw.append(0)  # filter: none
        for r, g, b in row:
            raw.extend((r, g, b))

    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    ihdr = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        + chunk(b"IEND", b"")
    )


if __name__ == "__main__":
    out = Path(__file__).resolve().parent / "icon.png"
    write_png(out, image())
    print("wrote %s (%dx%d)" % (out, SIZE, SIZE))
