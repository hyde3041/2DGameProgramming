"""Bake the ten shared exploration layouts in each region's colors."""

from argparse import ArgumentParser
import json
from pathlib import Path

from PIL import Image, ImageDraw


ROOT = Path(__file__).resolve().parents[1]
FIELD = ROOT / "game/asset/map/field"
DEFAULT_OUTPUT = ROOT / "game/asset/pixel/map/field"
SIZE = (800, 600)

# The paper and fog use the same flat color. Room colors are fill, bevel, and shadow.
THEMES = {
    "cave": {
        "background": "#202c37", "outline": "#121a23", "trim": "#9b8767", "frame": "#576975",
        "paper": "#b8c3c2", "corner": "#748784", "track": "#647d84", "track_edge": "#354c58",
        "rooms": (
            ("#3e635b", "#8cb5a2", "#243f3d"), ("#42596b", "#8da9b8", "#293d50"),
            ("#77532f", "#d5a86c", "#513820"), ("#806139", "#e1bc7c", "#593e24"),
            ("#70424b", "#d79696", "#492c37"),
        ),
    },
    "forest": {
        "background": "#203329", "outline": "#15241d", "trim": "#a29167", "frame": "#597257",
        "paper": "#c7c7a0", "corner": "#899574", "track": "#708369", "track_edge": "#394e39",
        "rooms": (
            ("#456b4e", "#aed099", "#2a4737"), ("#45615a", "#95ba9b", "#2d473e"),
            ("#795836", "#d7b073", "#513b28"), ("#826237", "#e4c17d", "#594222"),
            ("#78505a", "#d197a1", "#512e40"),
        ),
    },
    "castle": {
        "background": "#302530", "outline": "#1b161f", "trim": "#b49172", "frame": "#725a68",
        "paper": "#c4b1aa", "corner": "#9a7f7e", "track": "#896d77", "track_edge": "#523c4a",
        "rooms": (
            ("#4b6254", "#9eb3a1", "#303e37"), ("#635164", "#b39bb0", "#473749"),
            ("#7d563c", "#dcb183", "#583a2e"), ("#896442", "#e5bd86", "#604531"),
            ("#794151", "#d4929e", "#542935"),
        ),
    },
}
TEXT = "#f2e4ca"
GOLD = ("#211b1d", "#443127", "#6a4c33", "#886842",
        "#ae8a55", "#d2a86a", "#e9c088", "#f8dfa8")
SILVER = ("#1b2227", "#3a4346", "#526060", "#777f77",
          "#9da08d", "#bab9a6", "#dfd8c4", "#fff0d5")


def room_symbol(image):
    source = image.crop((8, 8, 56, 56))
    symbol = Image.new("RGBA", source.size)
    for y in range(0, source.height, 2):
        for x in range(0, source.width, 2):
            red, green, blue = source.getpixel((x + 1, y + 1))
            if abs(red - 121) + abs(green - 125) + abs(blue - 134) < 12:
                continue
            value = (red * 24 + green * 61 + blue * 15) // 3200
            palette = GOLD if red - blue > 26 else SILVER
            symbol.paste(palette[value], (x, y, x + 2, y + 2))
    return symbol


def badge(kind, symbol, theme):
    fill, edge, shadow = theme["rooms"][kind]
    tile = Image.new("RGB", (64, 64), theme["outline"])
    pen = ImageDraw.Draw(tile)
    pen.rectangle((2, 2, 61, 61), fill=shadow)
    pen.rectangle((4, 4, 59, 57), fill=fill)
    pen.line((4, 4, 59, 4), fill=edge, width=2)
    pen.line((4, 6, 4, 57), fill=edge, width=2)
    if symbol is not None:
        tile.paste(symbol, (8, 8), symbol)
    return tile


def paint_text(target, original, bounds):
    # The source chart has a flat dark ground behind its localized lettering.
    mask = original.crop(bounds).convert("L").point(lambda value: max(0, min(255, (value - 65) * 255 // 156)))
    target.paste(TEXT, bounds, mask)


def draw_chart(original, rooms, links, symbols, theme):
    image = Image.new("RGB", SIZE, theme["background"])
    pen = ImageDraw.Draw(image)
    pen.rectangle((24, 98, 775, 535), fill=theme["outline"])
    pen.rectangle((26, 100, 773, 533), fill=theme["trim"])
    pen.rectangle((29, 103, 770, 530), fill=theme["frame"])
    pen.rectangle((34, 108, 765, 525), fill=theme["paper"])
    pen.line((24, 553, 775, 553), fill=theme["trim"])
    for x in (42, 737):
        for y in (116, 516):
            pen.line((x, y, x + 20, y), fill=theme["corner"], width=2)
            pen.line((x + 9, y - 3, x + 9, y + 3), fill=theme["corner"], width=2)

    for first, second in links:
        _, x1, y1 = rooms[first]
        _, x2, y2 = rooms[second]
        path = (x1 + 32, y1 + 32, x2 + 32, y2 + 32)
        pen.line(path, fill=theme["track_edge"], width=8)
        pen.line(path, fill=theme["track"], width=4)

    _, left, top = rooms[0]
    start_symbol = room_symbol(original.crop((left, top, left + 64, top + 64)))
    tiles = [badge(0, start_symbol, theme)] + [badge(kind, symbol, theme) for kind, symbol in symbols.items()]
    for kind, left, top in rooms:
        image.paste(tiles[kind], (left, top))

    for kind in range(len(tiles)):
        x = 35 + kind * 141
        icon = badge(0, None, theme) if kind == 0 else tiles[kind]
        image.paste(icon.resize((18, 18), Image.Resampling.NEAREST), (x, 567))
        paint_text(image, original, (x + 27, 566, min(x + 130, 775), 595))
    return image


def build(destination):
    routes = json.loads((ROOT / "metadata/map/cave-routes.json").read_text(encoding="utf-8"))
    symbols = {}
    for kind, name in enumerate(("battle", "shop", "treasure", "boss"), start=1):
        with Image.open(FIELD / "icon" / f"{name}-room.png") as source:
            symbols[kind] = room_symbol(source.convert("RGB"))
    for folder in ("main", "icon"):
        (destination / folder).mkdir(parents=True, exist_ok=True)
    for number, (rooms, links) in enumerate(zip(routes["routes"], routes["links"], strict=True)):
        with Image.open(FIELD / "main" / f"cave-route-{number}.png") as source:
            original = source.convert("RGB")
        for region, theme in THEMES.items():
            draw_chart(original, rooms, links, symbols, theme).save(
                destination / "main" / f"{region}-route-{number}.png"
            )
    for region, theme in THEMES.items():
        cover = "empty.png" if region == "cave" else f"{region}-empty.png"
        # SDL's texture alpha modulation needs blending on when marking a cleared room.
        Image.new("RGBA", (64, 64), theme["paper"]).save(destination / "icon" / cover)
    return len(routes["routes"]) * len(THEMES)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    print(f"Baked {build(parser.parse_args().output)} exploration charts and their matching fog tiles.")
