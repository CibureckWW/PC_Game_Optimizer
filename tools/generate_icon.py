"""Generate a 256x256 ICO without third-party libraries."""
from __future__ import annotations

import math
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "app.ico"
SIZE = 256


def blend(a: tuple[int, int, int, int], b: tuple[int, int, int, int], t: float):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(4))


def inside_rounded_rect(x: int, y: int, left: int, top: int, right: int, bottom: int, radius: int) -> bool:
    if x < left or x >= right or y < top or y >= bottom:
        return False
    cx = min(max(x, left + radius), right - radius - 1)
    cy = min(max(y, top + radius), bottom - radius - 1)
    return (x - cx) ** 2 + (y - cy) ** 2 <= radius ** 2


def build_pixels() -> bytes:
    top = (24, 19, 54, 255)
    bottom = (13, 40, 54, 255)
    accent = (139, 124, 255, 255)
    cyan = (56, 217, 255, 255)
    white = (245, 248, 255, 255)
    pixels = bytearray()
    cx = cy = (SIZE - 1) / 2
    for y in range(SIZE - 1, -1, -1):  # ICO DIB is bottom-up
        for x in range(SIZE):
            t = (x + y) / (2 * SIZE)
            color = blend(top, bottom, t)
            if not inside_rounded_rect(x, y, 12, 12, SIZE - 12, SIZE - 12, 48):
                color = (0, 0, 0, 0)
            else:
                dx, dy = x - cx, y - cy
                radius = math.hypot(dx, dy)
                if 74 <= radius <= 80:
                    color = blend(color, accent, 0.9)
                if 48 <= radius <= 51:
                    color = blend(color, cyan, 0.75)
                if abs(dx) <= 9 and abs(dy) <= 58:
                    color = blend(color, white, 0.92)
                if abs(dy) <= 9 and abs(dx) <= 58:
                    color = blend(color, white, 0.92)
                if radius <= 7:
                    color = blend(color, cyan, 0.9)
                # Small corner glints
                if (x - 55) ** 2 + (y - 55) ** 2 <= 4:
                    color = blend(color, cyan, 0.9)
                if (x - 201) ** 2 + (y - 201) ** 2 <= 4:
                    color = blend(color, accent, 0.9)
            # BGRA
            pixels.extend((color[2], color[1], color[0], color[3]))
    mask_row = (SIZE + 7) // 8
    pixels.extend(b"\x00" * (mask_row * SIZE))
    return bytes(pixels)


def main() -> None:
    pixels = build_pixels()
    header = struct.pack("<HHH", 0, 1, 1)
    offset = 6 + 16
    dib_size = 40 + len(pixels)
    directory = struct.pack(
        "<BBBBHHII",
        0,
        0,
        0,
        0,
        1,
        32,
        dib_size,
        offset,
    )
    bitmap_header = struct.pack(
        "<IiiHHIIiiII",
        40,
        SIZE,
        SIZE * 2,
        1,
        32,
        0,
        len(pixels),
        0,
        0,
        0,
        0,
    )
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes(header + directory + bitmap_header + pixels)
    print(f"Created {OUT} ({OUT.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
