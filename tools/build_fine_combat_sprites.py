"""Subdivide the authored combat sprites while keeping their atlas and foot anchors."""

import argparse
import json
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageChops

from combat_sprite_palette import style_frame


ROOT = Path(__file__).resolve().parents[1]
METADATA = ROOT / "metadata/character"
ASSETS = ROOT / "game/asset"
PIXEL = ASSETS / "pixel"
STAGING = ROOT / ".build/sprite-art-direction/staged"
BLOCK = 4
CLEAR = (0, 0, 0, 0)


def metadata(path):
    return json.loads(path.read_text(encoding="utf-8"))


def pixel_path(file):
    relative = Path(file).relative_to("asset")
    variant = PIXEL / relative
    return variant if variant.is_file() else ASSETS / relative


def combat_sheets():
    for path in sorted((METADATA / "sprites").glob("*.json")):
        attack = metadata(path)
        if "directional_attack_sheets" not in attack or attack.get("native_fine_art"):
            continue
        idle = metadata(METADATA / "idle" / f"{attack.get('idle_animation_id', path.stem)}.json")
        side = attack.get("direction_aliases", {}).get("right", "right")
        for state, motions in (("idle", idle["animations"]), ("attack", attack["directional_attack_sheets"])):
            for direction in ("front", "back", side):
                motion = motions[direction]
                source = pixel_path(motion["file"])
                if state == "attack" and not attack.get("native_pixel_art"):
                    authored = source.with_name("attack-motion-sheet.png")
                    if authored.is_file():
                        source = authored
                yield source, [frame["rect"] for frame in motion["frames"]], tuple(idle["pivot"])

    monster = metadata(METADATA / "monster-motion.json")
    width, height = monster["frame_size"]
    columns = monster["columns"]
    rects = [(frame % columns * width, frame // columns * height, width, height)
             for frame in range(monster["frame_count"])]
    for motion in monster["monsters"].values():
        if motion.get("connected_pose_atlas"):
            continue
        for state in ("walk", "attack"):
            yield pixel_path(motion[f"{state}_sheet"]), rects, tuple(monster["pivot"])


def distance(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1]) + abs(a[2] - b[2])


def luminance(color):
    return 3 * color[0] + 6 * color[1] + color[2]


def refined_corner(center, horizontal, vertical, opposite_h, opposite_v):
    """Follow diagonal contours and distinct color borders with existing palette colors."""
    if horizontal[3] != vertical[3]:
        return center
    if horizontal[3] != center[3]:
        if opposite_h[3] == center[3] == opposite_v[3]:
            return min(horizontal, vertical, key=luminance) if horizontal[3] else CLEAR
        return center
    if not (center[3] and opposite_h[3] and opposite_v[3]):
        return center
    if distance(horizontal, vertical) > 36:
        return center
    if distance(horizontal, opposite_h) < 64 or distance(vertical, opposite_v) < 64:
        return center
    across_h, across_v = distance(center, horizontal), distance(center, vertical)
    if min(across_h, across_v) < 64:
        return center
    return horizontal if across_h < across_v else vertical


@lru_cache(maxsize=128)
def refine_frame(data, size, pivot):
    frame = Image.frombytes("RGBA", size, data)
    # The monster grid starts at (2, 2), whereas the player grid starts at (0, 0).
    offset_x, offset_y = (value % BLOCK for value in pivot)
    width, height = ((length - offset) // BLOCK for length, offset in zip(size, (offset_x, offset_y)))
    area = frame.crop((offset_x, offset_y, offset_x + width * BLOCK, offset_y + height * BLOCK))
    source = area.resize((width, height), Image.Resampling.NEAREST)
    repacked = source.resize(area.size, Image.Resampling.NEAREST)
    if ImageChops.difference(area, repacked).getbbox(alpha_only=False):
        raise ValueError("Sprite source is not aligned to its authored four-texel grid")

    bounds = source.getchannel("A").getbbox()
    if bounds is None:
        return frame
    fine = source.resize((width * 2, height * 2), Image.Resampling.NEAREST)
    pixels, output = source.load(), fine.load()
    left, top, right, bottom = bounds
    planted = (pivot[1] - offset_y) // BLOCK - 1
    for y in range(top, min(bottom, planted)):
        for x in range(left, right):
            center = pixels[x, y]
            west = pixels[x - 1, y] if x else CLEAR
            east = pixels[x + 1, y] if x + 1 < width else CLEAR
            north = pixels[x, y - 1] if y else CLEAR
            south = pixels[x, y + 1] if y + 1 < height else CLEAR
            corners = ((0, 0, west, north, east, south), (1, 0, east, north, west, south),
                       (0, 1, west, south, east, north), (1, 1, east, south, west, north))
            for dx, dy, horizontal, vertical, opposite_h, opposite_v in corners:
                color = refined_corner(center, horizontal, vertical, opposite_h, opposite_v)
                touches_edge = x * 2 + dx in (left * 2, right * 2 - 1) or y * 2 + dy in (top * 2, bottom * 2 - 1)
                if color[3] == center[3] or not touches_edge:
                    output[x * 2 + dx, y * 2 + dy] = color

    frame.paste(fine.resize(area.size, Image.Resampling.NEAREST), (offset_x, offset_y))
    return frame


def calm_whitehair_side_idle(atlas, rects, pivot):
    """Use one registered pose so the hair, hands and katana breathe together."""
    x, y, width, height = rects[0]
    neutral = atlas.crop((x, y, x + width, y + height))
    lowered = neutral.copy()
    drop = 2  # Two atlas texels are one pixel at the base battle scale.
    boots_top = pivot[1] - 16
    lowered.paste(CLEAR, (0, 0, width, drop))
    lowered.paste(neutral.crop((0, 0, width, boots_top - drop)), (0, drop))

    for index, (x, y, _, _) in enumerate(rects[1:], start=1):
        atlas.paste(lowered if 5 <= index <= 11 else neutral, (x, y))


def build_sheet(source_path, rects, pivot, destination):
    with Image.open(source_path) as opened:
        source = opened.convert("RGBA")
    atlas = source.copy()
    asset_root = PIXEL if source_path.is_relative_to(PIXEL) else ASSETS
    relative = source_path.relative_to(asset_root)
    _, kind, _, profile, *_ = relative.parts
    for x, y, width, height in rects:
        frame = source.crop((x, y, x + width, y + height))
        try:
            refined = refine_frame(frame.tobytes(), frame.size, pivot)
        except ValueError as error:
            raise ValueError(f"{source_path} frame ({x}, {y}): {error}") from error
        painted = style_frame(refined.tobytes(), refined.size, pivot, kind, profile)
        atlas.paste(painted, (x, y))
    if profile == "9-whitehair" and relative.parent.name == "side" and relative.name == "idle-sheet.png":
        calm_whitehair_side_idle(atlas, rects, pivot)
    output = (destination / relative).with_name(f"{source_path.stem}-fine.png")
    output.parent.mkdir(parents=True, exist_ok=True)
    atlas.save(output, optimize=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Write finer variants beside the game sheets")
    args = parser.parse_args()
    destination = PIXEL if args.apply else STAGING
    sheets = list(combat_sheets())
    for path, rects, pivot in sheets:
        build_sheet(path, rects, pivot, destination)
    print(f"Built {len(sheets)} finer combat sheets in {destination}")


if __name__ == "__main__":
    main()
