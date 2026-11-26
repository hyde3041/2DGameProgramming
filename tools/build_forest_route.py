"""Build the 800×600 forest route and matching fog tile."""

import json
import random
from pathlib import Path

from PIL import Image, ImageDraw


ROOT = Path(__file__).resolve().parents[1]
FIELD = ROOT / "game/asset/map/field"
ROUTE = ROOT / "metadata/map/forest-route.json"
PANEL = (37, 58, 46)
ROOM_SIZE = 64


def pine(draw, x, base, size, foliage, trunk):
    draw.rectangle((x - 1, base - size // 2, x + 1, base), fill=trunk)
    for top, bottom, width in ((.0, .52, .25), (.19, .73, .34), (.36, .94, .45)):
        draw.polygon(((x, base - size + round(size * top)),
                      (x - round(size * width), base - size + round(size * bottom)),
                      (x + round(size * width), base - size + round(size * bottom))), fill=foliage)


def forest_backdrop():
    world = Image.new("RGB", (400, 300), "#172a27")
    draw = ImageDraw.Draw(world)
    draw.rectangle((0, 49, 399, 249), fill="#263e32")
    randomizer = random.Random(13431)
    for base, interval, size, leaves, trunk in (
        (115, 11, (25, 54), "#2c4438", "#273b31"),
        (126, 17, (37, 70), "#203830", "#20352e"),
        (280, 18, (45, 75), "#1c352c", "#172c25"),
        (304, 24, (43, 71), "#162f27", "#142921"),
    ):
        for x in range(0, 414, interval):
            pine(draw, x + randomizer.randrange(-5, 6), base + randomizer.randrange(-6, 7),
                 randomizer.randint(*size), leaves, trunk)
    draw.rectangle((0, 1, 399, 40), fill="#172a27")
    draw.rectangle((20, 89, 380, 214), fill=PANEL, outline="#577258", width=1)
    draw.line((24, 93, 376, 93), fill="#415d49")
    draw.line((24, 210, 376, 210), fill="#253f33")
    for left in (22, 364):
        for top in (91, 202):
            draw.line((left, top, left + 13, top), fill="#829068")
            draw.line((left, top + 1, left + 5, top + 1), fill="#829068")
    return world.resize((800, 600), Image.Resampling.NEAREST)


def main():
    data = json.loads(ROUTE.read_text(encoding="utf-8"))
    rooms, links = data["rooms"], data["links"]
    image = forest_backdrop()
    draw = ImageDraw.Draw(image)
    for one, two in links:
        x1, y1 = rooms[one][1:3]
        x2, y2 = rooms[two][1:3]
        point = (x1 + ROOM_SIZE // 2, y1 + ROOM_SIZE // 2, x2 + ROOM_SIZE // 2, y2 + ROOM_SIZE // 2)
        draw.line(point, fill="#263c2c", width=11)
        draw.line(point, fill="#829166", width=5)
        draw.line((point[0], point[1] - 2, point[2], point[3] - 2), fill="#a6ae76")
    icons = {0: "basic-room", 1: "battle-room", 4: "boss-room"}
    for kind, x, y, _ in rooms:
        with Image.open(FIELD / "icon" / f"{icons[kind]}.png") as source:
            icon = source.convert("RGB")
        base = (126, 118, 85) if kind == 4 else (89, 107, 85)
        palette = {(121, 125, 134): base, (53, 43, 36): (35, 50, 40)}
        pixels = icon.load()
        for py in range(icon.height):
            for px in range(icon.width):
                color = pixels[px, py]
                pixels[px, py] = palette.get(color, color)
        image.paste(icon, (x, y))
        draw.rectangle((x, y, x + 63, y + 63), outline="#92a078", width=2)
        if kind == 0:
            draw.polygon(((x + 18, y + 44), (x + 32, y + 16), (x + 46, y + 44)), fill="#e1e3b3")
            draw.polygon(((x + 25, y + 42), (x + 32, y + 26), (x + 39, y + 42)), fill="#3b5242")
            draw.line((x + 15, y + 47, x + 49, y + 47), fill="#c1c692", width=3)
    image.save(FIELD / "main/forest-route.png")
    Image.new("RGB", (ROOM_SIZE, ROOM_SIZE), PANEL).save(FIELD / "main/forest-cover.png")


if __name__ == "__main__":
    main()
