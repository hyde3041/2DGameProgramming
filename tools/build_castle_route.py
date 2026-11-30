"""Build the 800×600 castle route art and its matching fog tile."""

import json
from pathlib import Path

from PIL import Image, ImageDraw


ROOT = Path(__file__).resolve().parents[1]
FIELD = ROOT / "game/asset/map/field/main"
LAYOUT = ROOT / "metadata/map/castle-route.json"
ROOM_SIZE = 64
PANEL = (43, 34, 46)


def battlement(draw, left, right, top, bottom, color):
    draw.rectangle((left, top + 4, right, bottom), fill=color)
    for x in range(left, right + 1, 9):
        draw.rectangle((x, top, min(x + 4, right), top + 5), fill=color)


def spire(draw, center, top, bottom, width, color):
    left, right = center - width // 2, center + width // 2
    eaves = top + width // 2
    draw.rectangle((left, eaves + 2, right, bottom), fill=color)
    draw.polygon(((center, top), (left - 3, eaves + 4), (right + 3, eaves + 4)), fill=color)
    draw.line((center, top - 3, center, top + 1), fill=color)


def banner(draw, x, top, length):
    draw.line((x - 12, top, x + 12, top), fill="#766175", width=2)
    draw.polygon(((x - 8, top + 1), (x + 8, top + 1), (x + 8, top + length - 6),
                  (x, top + length), (x - 8, top + length - 6)), fill="#662c3c")
    draw.line((x - 6, top + 3, x - 6, top + length - 7), fill="#903d48")
    draw.line((x + 6, top + 3, x + 6, top + length - 7), fill="#3d2030")
    middle = top + length // 2
    draw.polygon(((x, middle - 5), (x + 3, middle), (x, middle + 4), (x - 3, middle)),
                 fill="#d5a673")
    draw.line((x, middle - 2, x, middle + 1), fill="#8b443e")


def castle_backdrop():
    world = Image.new("RGB", (400, 300), "#201923")
    draw = ImageDraw.Draw(world)
    draw.rectangle((0, 44, 399, 148), fill="#2c202e")
    draw.ellipse((169, 44, 231, 106), fill="#58303c")
    draw.ellipse((174, 49, 226, 101), fill="#75414c")
    battlement(draw, 15, 385, 90, 179, "#2a2232")
    for center, top, width in ((22, 46, 30), (58, 57, 26), (109, 52, 35), (154, 61, 20),
                               (200, 49, 28), (246, 61, 20), (289, 54, 35), (341, 57, 25),
                               (378, 46, 32)):
        spire(draw, center, top, 159, width, "#201c2b")
        if width >= 28:
            y = top + width // 2 + 14
            draw.polygon(((center, y - 3), (center + 1, y - 1), (center + 1, y + 3),
                          (center - 1, y + 3), (center - 1, y - 1)), fill="#a05850")
    battlement(draw, 0, 399, 103, 245, "#292332")
    for x in (20, 96, 304, 380):
        draw.rectangle((x - 4, 108, x + 2, 262), fill="#342a3a")
        draw.line((x - 4, 109, x - 4, 262), fill="#403246")
    for y in range(223, 293, 10):
        draw.line((0, y, 399, y), fill="#362d3b")
        for x in range(9 if y % 20 < 10 else 29, 400, 42):
            draw.line((x, y + 1, x, y + 9), fill="#302735")
    for x in (47, 148, 253, 354):
        draw.polygon(((x, 223), (x - 20, 240), (x - 20, 289), (x + 20, 289),
                      (x + 20, 240)), fill="#392e40")
        draw.polygon(((x, 230), (x - 15, 242), (x - 15, 288), (x + 15, 288),
                      (x + 15, 242)), fill="#241d2b")
    banner(draw, 42, 78, 44)
    banner(draw, 358, 78, 44)
    draw.rectangle((0, 0, 399, 43), fill="#201923")
    draw.line((0, 43, 399, 43), fill="#633644")

    panel = ((27, 60), (373, 60), (381, 68), (381, 231),
             (373, 239), (27, 239), (19, 231), (19, 68))
    draw.polygon(panel, fill=PANEL)
    draw.line((*panel, panel[0]), fill="#866277", width=2)
    draw.line((29, 63, 371, 63), fill="#57435a")
    draw.line((29, 236, 371, 236), fill="#382c40")
    for x in (28, 372):
        for y in (69, 230):
            shade = "#c49a75"
            draw.polygon(((x, y - 2), (x + 2, y), (x, y + 2), (x - 2, y)), fill=shade)
    return world.resize((800, 600), Image.Resampling.NEAREST)


def room_badge(kind, index, *, start=False):
    base = {0: "#414052", 2: "#52483c", 3: "#594037", 4: "#5c3549"}.get(kind, "#503744")
    image = Image.new("RGB", (32, 32), "#2b222e")
    draw = ImageDraw.Draw(image)
    draw.rectangle((1, 1, 30, 30), outline="#a77883")
    draw.rectangle((3, 3, 28, 28), fill=base)
    draw.line((3, 3, 28, 3), fill="#79535e")
    draw.line((4, 28, 28, 28), fill="#3e2a3c")
    for x, y in ((2, 2), (29, 2), (2, 29), (29, 29)):
        draw.point((x, y), fill="#d9a77f")

    shadow, steel, gold = "#271c2b", "#d8c5ca", "#e1ae78"
    if kind == 0:
        draw.polygon(((6, 25), (6, 14), (16, 5), (25, 14), (25, 25)), fill=shadow)
        draw.polygon(((8, 24), (8, 15), (16, 8), (23, 15), (23, 24)), fill=steel)
        draw.polygon(((11, 24), (11, 16), (16, 11), (20, 16), (20, 24)), fill="#412e44")
        draw.line((8, 16, 8, 23), fill="#fff0dd")
        draw.rectangle((6, 24, 25, 25), fill=gold)
        if not start:
            for x in (13, 16, 19):
                draw.line((x, 16, x, 24), fill="#ab8799")
            draw.line((11, 20, 20, 20), fill="#ab8799")
        else:
            draw.polygon(((16, 16), (18, 19), (16, 22), (14, 19)), fill="#ec9968")
    elif kind == 2:
        bag = ((12, 7), (20, 7), (18, 13), (23, 17), (24, 24),
               (21, 26), (10, 26), (7, 23), (9, 17), (14, 13))
        draw.polygon(bag, fill=shadow)
        draw.polygon(((13, 8), (18, 8), (16, 13), (20, 16), (22, 22),
                      (20, 24), (11, 24), (9, 22), (11, 17), (15, 13)), fill="#a77265")
        draw.line((12, 13, 20, 13), fill=gold, width=2)
        draw.ellipse((14, 16, 21, 23), fill="#655044", outline=gold)
        draw.line((17, 18, 17, 21), fill="#edd6a4")
        draw.line((12, 17, 10, 22), fill="#d09a75")
    elif kind == 3:
        draw.rounded_rectangle((5, 10, 26, 24), radius=3, fill="#302129")
        draw.rectangle((7, 14, 24, 22), fill="#a26246")
        draw.polygon(((7, 15), (9, 11), (22, 11), (25, 15)), fill="#c28455")
        draw.line((7, 16, 24, 16), fill="#e1ad6f", width=2)
        for x in (9, 23):
            draw.line((x, 12, x, 22), fill="#dfa76b", width=2)
        draw.rectangle((13, 15, 18, 20), fill="#302129")
        draw.rectangle((14, 16, 17, 19), fill="#f0bc75")
        draw.point((15, 18), fill="#743d43")
    elif kind == 4:
        draw.polygon(((6, 9), (12, 13), (16, 6), (20, 13), (26, 9), (23, 24), (9, 24)), fill=shadow)
        draw.polygon(((8, 11), (12, 16), (16, 9), (20, 16), (24, 11), (22, 23), (10, 23)), fill=gold)
        draw.rectangle((10, 22, 22, 24), fill="#8c5a53")
        draw.polygon(((16, 14), (19, 18), (16, 22), (13, 18)), fill="#a54253")
        draw.point((16, 16), fill="#ffb586")
    elif index == 3:
        draw.polygon(((7, 8), (16, 5), (25, 8), (24, 18), (16, 26), (8, 18)), fill=shadow)
        draw.polygon(((9, 9), (16, 7), (23, 9), (22, 17), (16, 24), (10, 17)), fill=steel)
        draw.polygon(((12, 10), (16, 9), (21, 10), (20, 17), (16, 21), (12, 17)), fill="#745268")
        draw.polygon(((16, 11), (19, 15), (16, 20), (13, 15)), fill=gold)
        draw.point((16, 13), fill="#ffe6bd")
    else:
        for left, right in ((7, 24), (24, 7)):
            draw.line((left, 7, right, 24), fill=shadow, width=5)
            draw.line((left, 7, right, 24), fill=steel, width=2)
            grip = right - 4 if right > left else right + 4
            draw.line((grip - 3, 23, grip + 3, 17), fill=gold, width=2)
            draw.rectangle((right - 1, 24, right + 1, 25), fill=gold)
    return image.resize((ROOM_SIZE, ROOM_SIZE), Image.Resampling.NEAREST)


def draw_connection(draw, first, last):
    x1, y1 = (coordinate + ROOM_SIZE // 2 for coordinate in first[1:3])
    x2, y2 = (coordinate + ROOM_SIZE // 2 for coordinate in last[1:3])
    if x1 != x2 and y1 != y2:
        raise ValueError(f"Castle route connection must be axis-aligned: {first} to {last}")

    vertical = x1 == x2
    for offset, width, color in ((0, 12, "#29202b"), (-1, 6, "#925c70"), (-3, 2, "#c39189")):
        dx, dy = (offset, 0) if vertical else (0, offset)
        draw.line((x1 + dx, y1 + dy, x2 + dx, y2 + dy), fill=color, width=width)
    cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
    if vertical:
        # Room captions sit under the upper badge, inside the connection.
        caption_y = min(y1, y2) + ROOM_SIZE // 2 + 20
        draw.rectangle((cx - 7, caption_y - 9, cx + 7, caption_y + 9), fill=PANEL)
        cy = caption_y + 22
    draw.polygon(((cx - 6, cy), (cx, cy - 6), (cx + 6, cy), (cx, cy + 6)), fill="#bc8b76")
    draw.rectangle((cx - 1, cy - 1, cx + 1, cy + 1), fill="#694050")


def main():
    layout = json.loads(LAYOUT.read_text(encoding="utf-8"))
    rooms, links = layout["rooms"], layout["links"]
    image = castle_backdrop()
    draw = ImageDraw.Draw(image)
    for first, last in links:
        draw_connection(draw, rooms[first], rooms[last])
    for number, (kind, left, top, index, *_) in enumerate(rooms):
        image.paste(room_badge(kind, index, start=number == 0), (left, top))
    image.save(FIELD / "castle-route.png")
    Image.new("RGBA", (ROOM_SIZE, ROOM_SIZE), (*PANEL, 255)).save(FIELD / "castle-cover.png")


if __name__ == "__main__":
    main()
