"""Register the stone gatekeeper's connected 160-pixel cels and pack battle atlases."""

import argparse
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw

from build_cave_monster_sprites import GAME, ROOT, pack


PROFILE = "18-castle-overlord"
SIDE = Path("asset/pixel/character/monster/main") / PROFILE / "side"
SOURCE = Path("asset/pixel/character/monster/icon/source") / PROFILE
NATIVE = (160, 160)
PIVOT = (77, 143)
FRAME = (320, 320)
CAST_CENTERS = (214, 544, 903, 1274, 182, 566, 912, 1298)
ATTACK_CENTERS = (237, 740, 1244, 260, 735, 1223)
WALK_CENTERS = (224, 603, 987, 1373, 222, 603, 986, 1369)
CAST_EYES = (
    ((225, 162, 242, 175), (250, 157, 266, 170)),
    ((588, 210, 606, 227), (615, 203, 635, 225)),
    ((925, 187, 945, 206), (950, 183, 968, 206)),
    ((1315, 204, 1333, 224), (1339, 197, 1358, 218)),
    ((251, 671, 272, 689), (276, 663, 295, 683)),
    ((585, 637, 605, 654), (613, 631, 634, 653)),
    ((955, 709, 977, 730), (976, 700, 999, 725)),
    ((1297, 638, 1321, 654), (1326, 630, 1347, 652)),
)
ATTACK_ORDER = (0, 0, 0, 1, 1, 1, 2, 2, 2, 3, 3, 4, 4, 4, 5, 5)
WALK_ORDER = (0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7)
CAST_CRACKS = (
    ((244, 228), (225, 264), (242, 284), (228, 306)),
    ((617, 275), (590, 295), (604, 312), (570, 329)),
    ((967, 265), (926, 287), (952, 304), (931, 327)),
    ((1310, 283), (1294, 304), (1313, 321), (1296, 332)),
    ((257, 727), (238, 746), (258, 778), (242, 792)),
    ((622, 731), (599, 748), (616, 775), (596, 797)),
)


@dataclass
class Drawing:
    cel: Image.Image
    crop: tuple[int, int, int, int]
    offset: tuple[int, int]
    scale: float

    def project(self, point):
        x, y = point
        return (self.offset[0] + round((x - self.crop[0]) * self.scale),
                self.offset[1] + round((y - self.crop[1]) * self.scale))


def grid_panels(sheet, columns, rows):
    mask = sheet.getchannel("A").point(lambda a: 255 if a >= 130 else 0)
    for row in range(rows):
        top, bottom = sheet.height * row // rows, sheet.height * (row + 1) // rows
        occupied = mask.crop((0, top, sheet.width, bottom)).getprojection()[0]
        boundaries = [0]
        for column in range(1, columns):
            center = sheet.width * column // columns
            gutter = [x for x in range(center - 99, center + 99) if not occupied[x]]
            if not gutter:
                raise ValueError(f"No alpha gutter at row {row}, column {column}")
            boundaries.append(min(gutter, key=lambda x: abs(x - center)))
        boundaries.append(sheet.width)
        for left, right in zip(boundaries, boundaries[1:]):
            box = mask.crop((left, top, right, bottom)).getbbox()
            if not box:
                raise ValueError("The artist's sheet contains an empty pose")
            yield (left + box[0], top + box[1], left + box[2], top + box[3])


def erase_artist_ground(crop, alpha):
    """Trim the thin baseline between the walking source's feet."""
    width, height = crop.size
    for y in range(height - 6, height):
        for x in range(width):
            red, green, blue, _ = crop.getpixel((x, y))
            if max(red, green, blue) > 27 or alpha.getpixel((x, y)) == 0:
                continue
            if not any(alpha.getpixel((x, y - rise)) for rise in range(6, 10)):
                alpha.putpixel((x, y), 0)


def load_drawings(path, columns, rows, centers, scale, *, walk=False):
    with Image.open(path) as img:
        sheet = img.convert("RGBA")
    drawings = []
    for box, center in zip(grid_panels(sheet, columns, rows), centers, strict=True):
        crop = sheet.crop(box)
        alpha = crop.getchannel("A").point(lambda a: 255 if a >= 130 else 0)
        if walk:
            erase_artist_ground(crop, alpha)
        art = Image.new("RGBA", crop.size)
        art.paste(crop.convert("RGB"), (0, 0), alpha)
        native = art.resize((round(art.width * scale), round(art.height * scale)), Image.Resampling.NEAREST)
        x = PIVOT[0] - round((center - box[0]) * scale)
        y = PIVOT[1] - native.getchannel("A").getbbox()[3]
        cel = Image.new("RGBA", NATIVE)
        cel.alpha_composite(native, (x, y))
        if native.getbbox()[2] + x > NATIVE[0] - 2 or min(x, y) < 2:
            raise ValueError(f"{path.name}: pose {(x, y)} exceeds the registered cel")
        drawings.append(Drawing(cel, box, (x, y), scale))
    return drawings


def make_eye_overlay(drawing, boxes):
    overlay = Image.new("RGBA", NATIVE)
    pen = ImageDraw.Draw(overlay)
    for index, box in enumerate(boxes):
        left, top = drawing.project(box[:2])
        right, bottom = drawing.project(box[2:])
        pixels = []
        for y in range(top, bottom + 1):
            for x in range(left, right + 1):
                r, g, b, a = drawing.cel.getpixel((x, y))
                if a and r >= 184 and g >= 98 and r - b >= 87 and r - g >= 22:
                    pixels.append((r + g - b, x, y))
        if pixels:
            _, x, y = max(pixels, key=lambda item: (item[0], -item[2]))
        else:
            x, y = (left + right) // 2, (top + bottom) // 2
        length = 3 if index == 0 else 2
        for step in range(length):
            yy = y + (step if index == 0 else -step) // 2
            for border in (-1, 1):
                if drawing.cel.getpixel((x + step, yy + border))[3]:
                    pen.point((x + step, yy + border), fill=(255, 105, 13, 136))
            if drawing.cel.getpixel((x + step, yy))[3]:
                pen.point((x + step, yy), fill=(255, 234, 153, 255))
        if drawing.cel.getpixel((x + 1, y))[3]:
            pen.point((x + 1, y), fill=(255, 255, 225, 255))
    return overlay


def cracked(drawing, source_points):
    cel = drawing.cel.copy()
    points = tuple(drawing.project(point) for point in source_points)
    fork = (points[1], (points[1][0] - 4, points[1][1] - 3), (points[1][0] - 7, points[1][1] - 2))
    fractures = Image.new("RGBA", NATIVE)
    pen = ImageDraw.Draw(fractures)
    pen.line(points, fill=(137, 47, 29, 224), width=4)
    pen.line(points, fill=(255, 108, 21, 255), width=2)
    pen.line(points, fill=(255, 188, 69, 255), width=1)
    pen.line(fork, fill=(221, 82, 27, 255), width=1)
    for x in range(NATIVE[0]):
        for y in range(NATIVE[1]):
            r, g, b, a = cel.getpixel((x, y))
            if not a or r < 54 or abs(r - b) > 46:
                fractures.putpixel((x, y), (0, 0, 0, 0))
    cel.alpha_composite(fractures)
    return cel


def verify(frames, count, *, overlay=False):
    if len(frames) != count:
        raise ValueError(f"Expected {count} frames, got {len(frames)}")
    for cel in frames:
        bounds = cel.getchannel("A").getbbox()
        if bounds is None or min(bounds[:2]) < 2 or bounds[2] > NATIVE[0] - 2:
            raise ValueError(f"A cel is missing or clipped at {bounds}")
        if not overlay and bounds[3] != PIVOT[1]:
            raise ValueError(f"Expected grounded silhouette, got {bounds}")


def build_sources(raw):
    walk = load_drawings(raw / "walk.png", 4, 2, WALK_CENTERS, .282, walk=True)
    attack = load_drawings(raw / "attack.png", 3, 2, ATTACK_CENTERS, .303)
    attack_cracked = load_drawings(raw / "cracked-attack.png", 3, 2, ATTACK_CENTERS, .303)
    cast = load_drawings(raw / "cast.png", 4, 2, CAST_CENTERS, .303)
    walk_cracked = []
    for index, drawing in enumerate(walk):
        dx, dy = (index % 4) * 384, (index // 4) * 512
        points = ((270, 205), (248, 230), (259, 244), (242, 260))
        walk_cracked.append(cracked(drawing, tuple((x + dx, y + dy) for x, y in points)))
    cast_cracked = [cracked(cast[index], points) for index, points in enumerate(CAST_CRACKS)]
    cast_cracked.extend(item.cel for item in cast[6:])
    eyes = [make_eye_overlay(item, boxes) for item, boxes in zip(cast, CAST_EYES, strict=True)]
    return {
        "walk": [item.cel for item in walk],
        "cracked-walk": walk_cracked,
        "attack": [item.cel for item in attack] + [attack[0].cel] * 2,
        "cracked-attack": [item.cel for item in attack_cracked] + [attack_cracked[0].cel] * 2,
        "cast": [item.cel for item in cast],
        "cracked-cast": cast_cracked,
        "cast-eyes": eyes,
    }


def save_native(frames_by_kind):
    (GAME / SOURCE).mkdir(parents=True, exist_ok=True)
    for kind, frames in frames_by_kind.items():
        verify(frames, 8, overlay=kind == "cast-eyes")
        pack(frames, 4, NATIVE).save(GAME / SOURCE / f"stone-gatekeeper-{kind}-poses.png", optimize=True)


def read_native(kind):
    with Image.open(GAME / SOURCE / f"stone-gatekeeper-{kind}-poses.png") as sheet:
        if sheet.size != (640, 320):
            raise ValueError(f"Invalid source atlas for {kind}: {sheet.size}")
        return [sheet.crop((x, y, x + 160, y + 160)) for y in range(0, 320, 160) for x in range(0, 640, 160)]


def pack_runtime(output):
    side = output / SIDE
    side.mkdir(parents=True, exist_ok=True)
    for kind in ("walk", "cracked-walk", "attack", "cracked-attack", "cast", "cracked-cast", "cast-eyes"):
        frames = read_native(kind)
        order = WALK_ORDER if kind.endswith("walk") else ATTACK_ORDER if kind.endswith("attack") else range(8)
        frames = [frames[index] for index in order]
        verify(frames, len(order), overlay=kind == "cast-eyes")
        atlas = pack(frames, 4, FRAME)
        atlas.save(side / f"stone-gatekeeper-{kind}-sheet.png", optimize=True)
        if kind == "cast-eyes":
            atlas.save(side / "stone-gatekeeper-cracked-cast-eyes-sheet.png", optimize=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, help="Register original walk, attack, cracked-attack and cast sheets")
    parser.add_argument("--output", type=Path, default=ROOT / ".build/boss-redesign/runtime-stage")
    parser.add_argument("--apply", action="store_true", help="Install the registered battle atlases")
    args = parser.parse_args()
    if args.raw is not None:
        save_native(build_sources(args.raw))
    pack_runtime(GAME if args.apply else args.output)


if __name__ == "__main__":
    main()
