"""Generate placeholder PNGs for actors and chores.

This script is dev-only: run it to refresh assets.
"""

from __future__ import annotations

import os
import random
import struct
import zlib

from app import seed_data

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
ASSET_DIR = os.path.join(ROOT_DIR, "app", "static", "assets")
DSM_ICON_DIR = os.path.join(ROOT_DIR, "synology", "ui", "images")
PKG_ICON_DIR = os.path.join(ROOT_DIR, "synology")


class ImageBuffer:
    def __init__(self, width: int, height: int, bg: tuple[int, int, int, int]):
        self.width = width
        self.height = height
        self.pixels = [list(bg) for _ in range(width * height)]

    def set_pixel(self, x: int, y: int, color: tuple[int, int, int, int]) -> None:
        if 0 <= x < self.width and 0 <= y < self.height:
            self.pixels[y * self.width + x] = list(color)

    def draw_rect(self, x0: int, y0: int, x1: int, y1: int, color: tuple[int, int, int, int]) -> None:
        for y in range(y0, y1):
            for x in range(x0, x1):
                self.set_pixel(x, y, color)

    def draw_circle(self, cx: int, cy: int, r: int, color: tuple[int, int, int, int]) -> None:
        rr = r * r
        for y in range(cy - r, cy + r + 1):
            for x in range(cx - r, cx + r + 1):
                if (x - cx) ** 2 + (y - cy) ** 2 <= rr:
                    self.set_pixel(x, y, color)

    def draw_triangle(self, points: list[tuple[int, int]], color: tuple[int, int, int, int]) -> None:
        xs = [p[0] for p in points]
        ys = [p[1] for p in points]
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)

        def area(x1, y1, x2, y2, x3, y3):
            return abs((x1 * (y2 - y3) + x2 * (y3 - y1) + x3 * (y1 - y2)) / 2.0)

        full_area = area(points[0][0], points[0][1], points[1][0], points[1][1], points[2][0], points[2][1])
        for y in range(min_y, max_y + 1):
            for x in range(min_x, max_x + 1):
                a1 = area(x, y, points[1][0], points[1][1], points[2][0], points[2][1])
                a2 = area(points[0][0], points[0][1], x, y, points[2][0], points[2][1])
                a3 = area(points[0][0], points[0][1], points[1][0], points[1][1], x, y)
                if abs(full_area - (a1 + a2 + a3)) < 0.5:
                    self.set_pixel(x, y, color)

    def to_bytes(self) -> bytes:
        raw = bytearray()
        for y in range(self.height):
            raw.append(0)
            for x in range(self.width):
                raw.extend(self.pixels[y * self.width + x])
        return bytes(raw)


def write_png(path: str, img: ImageBuffer) -> None:
    raw = img.to_bytes()
    compressor = zlib.compress(raw)

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)
        ) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    header = struct.pack(">IIBBBBB", img.width, img.height, 8, 6, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", compressor) + chunk(b"IEND", b"")

    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)


def palette() -> list[tuple[int, int, int, int]]:
    return [
        (248, 239, 227, 255),
        (242, 216, 197, 255),
        (214, 165, 125, 255),
        (180, 141, 105, 255),
        (199, 216, 198, 255),
        (141, 168, 140, 255),
        (107, 71, 52, 255),
    ]


def make_actor_icon(name: str, size: int = 256) -> ImageBuffer:
    rng = random.Random(f"actor-{name}")
    colors = palette()
    bg = colors[rng.randrange(len(colors))]
    fg = colors[rng.randrange(len(colors))]
    accent = colors[rng.randrange(len(colors))]

    img = ImageBuffer(size, size, bg)
    img.draw_circle(size // 2, size // 2 - 20, size // 4, fg)
    img.draw_rect(size // 2 - 50, size // 2, size // 2 + 50, size - 30, fg)
    img.draw_circle(size // 2 - 30, size // 2 - 30, 18, accent)
    img.draw_circle(size // 2 + 30, size // 2 - 30, 18, accent)
    return img


def make_chore_icon(name: str, variant: int, size: int = 256) -> ImageBuffer:
    rng = random.Random(f"chore-{name}-{variant}")
    colors = palette()
    bg = colors[rng.randrange(len(colors))]
    fg = colors[rng.randrange(len(colors))]
    accent = colors[rng.randrange(len(colors))]

    img = ImageBuffer(size, size, bg)
    padding = 30
    img.draw_rect(padding, padding, size - padding, size - padding, fg)
    img.draw_circle(size // 2, size // 2, size // 5, accent)

    if variant % 3 == 0:
        img.draw_triangle(
            [(size // 2, padding + 10), (size - padding - 10, size // 2), (padding + 10, size // 2)],
            (255, 255, 255, 200),
        )
    elif variant % 3 == 1:
        img.draw_rect(size // 2 - 40, size // 2 - 12, size // 2 + 40, size // 2 + 12, (255, 255, 255, 200))
        img.draw_rect(size // 2 - 12, size // 2 - 40, size // 2 + 12, size // 2 + 40, (255, 255, 255, 200))
    else:
        img.draw_circle(size // 2, size // 2, size // 8, (255, 255, 255, 200))
    return img


def make_app_icon(size: int = 256) -> ImageBuffer:
    img = ImageBuffer(size, size, (242, 216, 197, 255))
    img.draw_rect(30, 50, size - 30, size - 50, (107, 71, 52, 255))
    img.draw_rect(50, 70, size - 50, size - 70, (248, 239, 227, 255))
    img.draw_circle(size // 2, size // 2, size // 6, (199, 216, 198, 255))
    img.draw_rect(size // 2 - 60, size // 2 + 30, size // 2 + 60, size // 2 + 50, (214, 165, 125, 255))
    return img


def main() -> None:
    for actor in seed_data.ACTORS:
        path = os.path.join(ASSET_DIR, "actors", f"{seed_data.slugify(actor)}.png")
        write_png(path, make_actor_icon(actor))

    for chore in seed_data.CHORES:
        for idx in range(1, 4):
            path = os.path.join(ASSET_DIR, "chores", f"{seed_data.slugify(chore)}_{idx}.png")
            write_png(path, make_chore_icon(chore, idx))

    app_icon = make_app_icon(256)
    write_png(os.path.join(PKG_ICON_DIR, "PACKAGE_ICON_256.PNG"), app_icon)
    write_png(os.path.join(PKG_ICON_DIR, "PACKAGE_ICON.PNG"), make_app_icon(128))

    for size in (16, 24, 32, 48, 64, 72):
        write_png(os.path.join(DSM_ICON_DIR, f"DinoDone_{size}.png"), make_app_icon(size))


if __name__ == "__main__":
    main()
