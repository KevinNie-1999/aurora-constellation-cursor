from __future__ import annotations

import io
import json
import math
import struct
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont


ROOT = Path(__file__).resolve().parent
BUILD_DIR = ROOT / "aurora-pack"
PREVIEW = BUILD_DIR / "aurora-constellation-preview.png"
ARROW_ASSET = ROOT / "aurora-assets" / "aurora-glass-arrow-transparent.png"
SIZES = (32, 48, 64, 96)
BASE = 96
SUPERSAMPLE = 4

PEARL = (252, 253, 255, 255)
ICE = (138, 239, 255, 255)
LILAC = (157, 136, 246, 255)
ROSE = (255, 173, 221, 255)
GOLD = (255, 223, 155, 255)
INK = (75, 75, 148, 255)
GLOW = (119, 226, 255, 180)

FONT_PATH = Path(r"C:\Windows\Fonts\segoeui.ttf")
FONT_BOLD_PATH = Path(r"C:\Windows\Fonts\segoeuib.ttf")

ROLE_FILES = {
    "Arrow": "normal-select.cur",
    "Help": "help-select.cur",
    "AppStarting": "working-in-background.cur",
    "Wait": "busy.cur",
    "Crosshair": "precision-select.cur",
    "IBeam": "text-select.cur",
    "NWPen": "handwriting.cur",
    "No": "unavailable.cur",
    "SizeNS": "vertical-resize.cur",
    "SizeWE": "horizontal-resize.cur",
    "SizeNWSE": "diagonal-nwse-resize.cur",
    "SizeNESW": "diagonal-nesw-resize.cur",
    "SizeAll": "move.cur",
    "UpArrow": "alternate-select.cur",
    "Hand": "link-select.cur",
    "Pin": "location-select.cur",
    "Person": "person-select.cur",
}


class Painter:
    def __init__(self, size: int) -> None:
        self.size = size
        self.factor = size / BASE * SUPERSAMPLE
        side = size * SUPERSAMPLE
        self.image = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        self.glow = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        self.draw = ImageDraw.Draw(self.image)
        self.glow_draw = ImageDraw.Draw(self.glow)

    def p(self, point: tuple[float, float]) -> tuple[int, int]:
        return round(point[0] * self.factor), round(point[1] * self.factor)

    def width(self, value: float) -> int:
        return max(1, round(value * self.factor))

    def box(self, box: tuple[float, float, float, float]) -> tuple[int, int, int, int]:
        return tuple(round(value * self.factor) for value in box)

    def line(
        self,
        points: list[tuple[float, float]],
        width: float = 5.0,
        core: tuple[int, int, int, int] = PEARL,
        outer: tuple[int, int, int, int] = LILAC,
    ) -> None:
        scaled = [self.p(point) for point in points]
        self.glow_draw.line(scaled, fill=GLOW, width=self.width(width + 8), joint="curve")
        self.draw.line(scaled, fill=outer, width=self.width(width + 4), joint="curve")
        self.draw.line(scaled, fill=ICE, width=self.width(width + 2), joint="curve")
        self.draw.line(scaled, fill=core, width=self.width(width), joint="curve")

    def polygon(self, points: list[tuple[float, float]], fill: tuple[int, int, int, int] = PEARL) -> None:
        scaled = [self.p(point) for point in points]
        self.glow_draw.polygon(scaled, fill=GLOW)
        self.glow_draw.line(scaled + [scaled[0]], fill=GLOW, width=self.width(10), joint="curve")
        self.draw.polygon(scaled, fill=fill)
        self.draw.line(scaled + [scaled[0]], fill=LILAC, width=self.width(6), joint="curve")
        self.draw.line(scaled + [scaled[0]], fill=ICE, width=self.width(3), joint="curve")
        self.draw.line(scaled + [scaled[0]], fill=PEARL, width=self.width(1), joint="curve")

    def ellipse(
        self,
        box: tuple[float, float, float, float],
        fill: tuple[int, int, int, int] | None = PEARL,
        outline: tuple[int, int, int, int] | None = ICE,
        width: float = 2,
        glow: bool = True,
    ) -> None:
        scaled = self.box(box)
        if glow:
            self.glow_draw.ellipse(scaled, fill=GLOW if fill else None, outline=GLOW, width=self.width(width + 6))
        self.draw.ellipse(scaled, fill=fill, outline=outline, width=self.width(width))

    def star(self, center: tuple[float, float], radius: float = 5.0, color: tuple[int, int, int, int] = GOLD) -> None:
        x, y = center
        self.line([(x - radius, y), (x + radius, y)], width=0.85, core=color, outer=ROSE)
        self.line([(x, y - radius), (x, y + radius)], width=0.85, core=color, outer=ROSE)
        self.ellipse((x - 1.4, y - 1.4, x + 1.4, y + 1.4), fill=PEARL, outline=PEARL, width=1, glow=False)

    def finish(self) -> Image.Image:
        glow = self.glow.filter(ImageFilter.GaussianBlur(max(2, self.width(2.6))))
        composed = Image.alpha_composite(glow, self.image)
        return composed.resize((self.size, self.size), Image.Resampling.LANCZOS)


def arrow(painter: Painter, scale: float = 1.0, offset: tuple[float, float] = (0, 0)) -> None:
    ox, oy = offset
    points = [
        (15, 10),
        (18, 70),
        (31, 57),
        (43, 84),
        (57, 78),
        (44, 53),
        (70, 51),
    ]
    points = [(ox + x * scale, oy + y * scale) for x, y in points]
    painter.polygon(points)
    painter.star((ox + 57 * scale, oy + 28 * scale), 4.4 * scale)


def draw_arrow(painter: Painter) -> tuple[int, int]:
    arrow(painter)
    return 15, 10


def draw_help(painter: Painter) -> tuple[int, int]:
    arrow(painter, 0.82, (0, 2))
    painter.ellipse((58, 52, 89, 83), fill=(246, 244, 255, 255), outline=ICE, width=3)
    font = ImageFont.truetype(str(FONT_BOLD_PATH), painter.width(22))
    painter.draw.text(painter.p((65, 51)), "?", font=font, fill=INK, stroke_width=painter.width(1), stroke_fill=PEARL)
    return 12, 10


def orbit(painter: Painter, center: tuple[float, float], radius: float, dot_count: int = 8) -> None:
    cx, cy = center
    colors = (ICE, LILAC, ROSE, GOLD)
    for index in range(dot_count):
        angle = -math.pi / 2 + index * math.tau / dot_count
        x = cx + math.cos(angle) * radius
        y = cy + math.sin(angle) * radius
        dot = 2.4 + (index % 3) * 0.55
        painter.ellipse((x - dot, y - dot, x + dot, y + dot), fill=colors[index % len(colors)], outline=PEARL, width=1)
    painter.star(center, 4.2, PEARL)


def draw_app_starting(painter: Painter) -> tuple[int, int]:
    arrow(painter, 0.78, (-1, -1))
    orbit(painter, (69, 68), 15, 7)
    return 11, 8


def draw_wait(painter: Painter) -> tuple[int, int]:
    orbit(painter, (48, 48), 26, 10)
    painter.ellipse((35, 35, 61, 61), fill=(245, 249, 255, 255), outline=LILAC, width=3)
    painter.star((48, 48), 7, GOLD)
    return 48, 48


def draw_crosshair(painter: Painter) -> tuple[int, int]:
    painter.line([(48, 15), (48, 81)], width=3.0)
    painter.line([(15, 48), (81, 48)], width=3.0)
    painter.ellipse((38, 38, 58, 58), fill=None, outline=ROSE, width=3)
    painter.ellipse((45, 45, 51, 51), fill=PEARL, outline=ICE, width=1)
    return 48, 48


def draw_ibeam(painter: Painter) -> tuple[int, int]:
    painter.line([(48, 17), (48, 79)], width=4.0)
    painter.line([(34, 18), (62, 18)], width=4.0)
    painter.line([(34, 78), (62, 78)], width=4.0)
    painter.star((68, 29), 3.6, ROSE)
    return 48, 48


def draw_pen(painter: Painter) -> tuple[int, int]:
    painter.polygon([(18, 76), (27, 57), (65, 19), (78, 32), (40, 70)])
    painter.polygon([(15, 82), (18, 76), (27, 77), (22, 84)], fill=GOLD)
    painter.line([(32, 62), (69, 25)], width=2.6, core=ROSE, outer=LILAC)
    return 17, 82


def draw_no(painter: Painter) -> tuple[int, int]:
    painter.ellipse((17, 17, 79, 79), fill=(252, 250, 255, 255), outline=ROSE, width=7)
    painter.line([(27, 27), (69, 69)], width=7.0, core=ROSE, outer=LILAC)
    return 48, 48


def arrowhead(painter: Painter, tip: tuple[float, float], direction: tuple[float, float], size: float = 12) -> None:
    tx, ty = tip
    dx, dy = direction
    perpendicular = -dy, dx
    base_x, base_y = tx - dx * size, ty - dy * size
    wing = size * 0.62
    painter.polygon(
        [
            (tx, ty),
            (base_x + perpendicular[0] * wing, base_y + perpendicular[1] * wing),
            (base_x - perpendicular[0] * wing, base_y - perpendicular[1] * wing),
        ],
        fill=PEARL,
    )


def double_arrow(painter: Painter, start: tuple[float, float], end: tuple[float, float]) -> tuple[int, int]:
    dx = end[0] - start[0]
    dy = end[1] - start[1]
    distance = math.hypot(dx, dy)
    direction = dx / distance, dy / distance
    painter.line([start, end], width=4.0)
    arrowhead(painter, end, direction)
    arrowhead(painter, start, (-direction[0], -direction[1]))
    painter.star((48, 48), 3.4, ROSE)
    return 48, 48


def draw_size_ns(painter: Painter) -> tuple[int, int]:
    return double_arrow(painter, (48, 15), (48, 81))


def draw_size_we(painter: Painter) -> tuple[int, int]:
    return double_arrow(painter, (15, 48), (81, 48))


def draw_size_nwse(painter: Painter) -> tuple[int, int]:
    return double_arrow(painter, (23, 23), (73, 73))


def draw_size_nesw(painter: Painter) -> tuple[int, int]:
    return double_arrow(painter, (73, 23), (23, 73))


def draw_size_all(painter: Painter) -> tuple[int, int]:
    painter.line([(48, 16), (48, 80)], width=4.0)
    painter.line([(16, 48), (80, 48)], width=4.0)
    arrowhead(painter, (48, 13), (0, -1), 11)
    arrowhead(painter, (48, 83), (0, 1), 11)
    arrowhead(painter, (13, 48), (-1, 0), 11)
    arrowhead(painter, (83, 48), (1, 0), 11)
    painter.star((48, 48), 3.8, ROSE)
    return 48, 48


def draw_up_arrow(painter: Painter) -> tuple[int, int]:
    painter.line([(48, 80), (48, 26)], width=6.0)
    arrowhead(painter, (48, 14), (0, -1), 17)
    painter.star((69, 65), 3.8, GOLD)
    return 48, 14


def draw_hand(painter: Painter) -> tuple[int, int]:
    painter.line([(39, 67), (39, 25)], width=11.0)
    painter.line([(50, 64), (50, 38)], width=10.0)
    painter.line([(60, 65), (60, 44)], width=9.0)
    painter.line([(69, 67), (69, 51)], width=8.0)
    painter.line([(39, 58), (27, 48), (22, 55), (36, 76), (61, 79), (72, 68)], width=10.0)
    painter.star((76, 29), 4.2, GOLD)
    return 39, 19


def draw_pin(painter: Painter) -> tuple[int, int]:
    painter.ellipse((24, 14, 72, 62), fill=(248, 247, 255, 255), outline=ICE, width=4)
    painter.polygon([(29, 52), (67, 52), (48, 85)], fill=(248, 247, 255, 255))
    painter.star((48, 38), 7, ROSE)
    return 48, 85


def draw_person(painter: Painter) -> tuple[int, int]:
    painter.ellipse((36, 15, 60, 39), fill=PEARL, outline=ICE, width=3)
    painter.ellipse((22, 45, 74, 84), fill=(248, 247, 255, 255), outline=ICE, width=4)
    painter.star((69, 24), 4, GOLD)
    return 48, 48


DRAWERS = {
    "Arrow": draw_arrow,
    "Help": draw_help,
    "AppStarting": draw_app_starting,
    "Wait": draw_wait,
    "Crosshair": draw_crosshair,
    "IBeam": draw_ibeam,
    "NWPen": draw_pen,
    "No": draw_no,
    "SizeNS": draw_size_ns,
    "SizeWE": draw_size_we,
    "SizeNWSE": draw_size_nwse,
    "SizeNESW": draw_size_nesw,
    "SizeAll": draw_size_all,
    "UpArrow": draw_up_arrow,
    "Hand": draw_hand,
    "Pin": draw_pin,
    "Person": draw_person,
}


def load_glass_arrow() -> tuple[Image.Image, tuple[int, int]]:
    image = Image.open(ARROW_ASSET).convert("RGBA")
    alpha = image.getchannel("A")
    visible = alpha.point(lambda value: 255 if value > 8 else 0)
    bbox = visible.getbbox()
    if not bbox:
        raise RuntimeError(f"No visible arrow artwork found in {ARROW_ASSET}")

    padding = 10
    left = max(0, bbox[0] - padding)
    top = max(0, bbox[1] - padding)
    right = min(image.width, bbox[2] + padding)
    bottom = min(image.height, bbox[3] + padding)
    art = image.crop((left, top, right, bottom))

    # The generated artwork has a small illuminated cap before the geometric tip.
    # Pin the hotspot just inside that cap so clicking still feels precise.
    hotspot = 332 - left, 182 - top
    return art, hotspot


def render_glass_arrow(size: int) -> tuple[Image.Image, tuple[int, int]]:
    art, hotspot = load_glass_arrow()
    max_art_size = size - max(1, round(size * 0.025))
    scale = min(max_art_size / art.width, max_art_size / art.height)
    scaled_size = max(1, round(art.width * scale)), max(1, round(art.height * scale))
    scaled = art.resize(scaled_size, Image.Resampling.LANCZOS)
    scaled = ImageEnhance.Sharpness(scaled).enhance(1.18)

    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    offset = max(0, round(size * 0.01)), max(0, round(size * 0.01))
    canvas.alpha_composite(scaled, offset)
    scaled_hotspot = (
        max(0, min(size - 1, offset[0] + round(hotspot[0] * scale))),
        max(0, min(size - 1, offset[1] + round(hotspot[1] * scale))),
    )
    return canvas, scaled_hotspot


def render_role(role: str, size: int) -> tuple[Image.Image, tuple[int, int]]:
    if role == "Arrow":
        return render_glass_arrow(size)
    painter = Painter(size)
    hotspot = DRAWERS[role](painter)
    image = painter.finish()
    scale = size / BASE
    scaled_hotspot = (
        max(0, min(size - 1, round(hotspot[0] * scale))),
        max(0, min(size - 1, round(hotspot[1] * scale))),
    )
    return image, scaled_hotspot


def write_cursor(images: list[Image.Image], hotspots: list[tuple[int, int]], target: Path) -> None:
    payloads = []
    for image in images:
        buffer = io.BytesIO()
        image.save(buffer, format="PNG", optimize=True)
        payloads.append(buffer.getvalue())

    offset = 6 + 16 * len(images)
    entries = []
    for image, hotspot, payload in zip(images, hotspots, payloads):
        size = image.width
        entries.append(
            struct.pack(
                "<BBBBHHII",
                size if size < 256 else 0,
                size if size < 256 else 0,
                0,
                0,
                hotspot[0],
                hotspot[1],
                len(payload),
                offset,
            )
        )
        offset += len(payload)

    with target.open("wb") as cursor_file:
        cursor_file.write(struct.pack("<HHH", 0, 2, len(images)))
        for entry in entries:
            cursor_file.write(entry)
        for payload in payloads:
            cursor_file.write(payload)


def write_preview(images: dict[str, Image.Image]) -> None:
    width, height = 760, 600
    preview = Image.new("RGBA", (width, height), (8, 16, 42, 255))
    draw = ImageDraw.Draw(preview)
    title_font = ImageFont.truetype(str(FONT_BOLD_PATH), 30)
    label_font = ImageFont.truetype(str(FONT_PATH), 15)
    draw.text((30, 20), "Aurora Constellation", font=title_font, fill=(236, 248, 255, 255))
    draw.text((31, 59), "Complete Windows cursor theme", font=label_font, fill=(151, 204, 242, 255))

    for index in range(80):
        x = (index * 83 + 41) % width
        y = (index * 47 + 96) % height
        color = (91, 143, 189, 110) if index % 3 else (176, 135, 210, 120)
        radius = 1 if index % 7 else 2
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=color)

    for index, role in enumerate(ROLE_FILES):
        column = index % 6
        row = index // 6
        left = 28 + column * 121
        top = 102 + row * 156
        draw.rounded_rectangle((left, top, left + 104, top + 128), radius=15, fill=(16, 30, 70, 235), outline=(76, 108, 175, 255), width=1)
        icon = images[role]
        preview.alpha_composite(icon, (left + 20, top + 11))
        label_box = draw.textbbox((0, 0), role, font=label_font)
        label_width = label_box[2] - label_box[0]
        draw.text((left + (104 - label_width) / 2, top + 103), role, font=label_font, fill=(213, 229, 255, 255))

    preview.save(PREVIEW)


def main() -> None:
    BUILD_DIR.mkdir(exist_ok=True)
    preview_images = {}
    for role, filename in ROLE_FILES.items():
        rendered = [render_role(role, size) for size in SIZES]
        images = [item[0] for item in rendered]
        hotspots = [item[1] for item in rendered]
        write_cursor(images, hotspots, BUILD_DIR / filename)
        if role == "Arrow":
            images[SIZES.index(48)].save(BUILD_DIR / "normal-select-48-preview.png")
        preview_images[role] = render_role(role, 72)[0]

    manifest = {
        "name": "Aurora Constellation",
        "sizes": list(SIZES),
        "roles": ROLE_FILES,
    }
    (BUILD_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="ascii")
    write_preview(preview_images)
    print(BUILD_DIR)


if __name__ == "__main__":
    main()
