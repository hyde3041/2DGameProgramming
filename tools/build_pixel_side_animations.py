"""Register the authored side idles and attacks on the game's pixel grid."""

import argparse
import json
from functools import lru_cache
from pathlib import Path
from statistics import median

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
GAME = ROOT / "game"
METADATA = ROOT / "metadata/character"
PIXEL = GAME / "asset/pixel"
STAGING = ROOT / ".build/four-way/pixel-unity-staged"
BLOCK = 4


def read_json(relative):
    return json.loads((METADATA / relative).read_text(encoding="utf-8"))


def sample_frames(motion, *, root=GAME, pixel_variant=False):
    frames = []
    filename = Path(motion["file"])
    if pixel_variant:
        filename = filename.relative_to("asset")
    with Image.open(root / filename) as atlas:
        atlas = atlas.convert("RGBA")
        for frame in motion["frames"]:
            x, y, width, height = frame["rect"]
            if width % BLOCK or height % BLOCK:
                raise ValueError(f"Invalid pixel grid: {motion['file']}")
            cell = atlas.crop((x, y, x + width, y + height))
            cell = cell.resize((width // BLOCK, height // BLOCK), Image.Resampling.BOX)
            cell.putalpha(cell.getchannel("A").point(lambda value: 255 if value >= 112 else 0))
            frames.append(cell)
    return frames


def luminance(color):
    red, green, blue = color
    return (54 * red + 183 * green + 19 * blue) / 256


def shared_palette(frames):
    colors = [pixel[:3] for frame in frames for pixel in frame.get_flattened_data() if pixel[3]]
    size = (256, (len(colors) + 255) // 256)
    sample = Image.new("RGB", size, colors[0])
    sample.putdata(colors)
    indexed = sample.quantize(colors=42, method=Image.Quantize.MEDIANCUT)
    values = indexed.getpalette()
    return tuple(tuple(values[index:index + 3]) for index in range(0, 126, 3))


def nearest(color, shades):
    red, green, blue = color
    return min(shades, key=lambda shade: 2 * (red - shade[0])**2 + 4 * (green - shade[1])**2 + 3 * (blue - shade[2])**2)


def is_slash_effect(profile, x, color, width):
    red, green, blue = color
    if profile == "swordsman" and x > width * 0.67:
        return blue > red + 45 and green > red + 25
    if profile == "whitehair" and x < width * 0.34:
        return red > green * 2 and red > blue * 1.6
    return False


def style_side(profile, resting, striking, palette):
    """Add clean inner contours and reuse the actor's front/rear shade ramps."""
    ink = tuple(sorted(palette, key=luminance)[:5])
    middle = median(luminance(pixel[:3]) for pixel in resting[0].get_flattened_data() if pixel[3])
    lift = min(7, max(0, (88 - middle) * .19))

    @lru_cache(maxsize=None)
    def shade(color, edge, detail):
        light = luminance(color)
        if edge:
            # A restrained hue in the darkest steps keeps white hair, ochre
            # leather and violet cloth from all acquiring the same black rim.
            return nearest(tuple(round(channel * 0.23 + 9) for channel in color), ink)
        # Keep separate pale strands and cloth shades instead of driving
        # every bright pixel into the same white palette entry.
        headroom = min(1, max(0, (255 - light) / 75))
        contrast = (light - middle) * .13 * headroom
        contrasted = tuple(max(0, min(255, round(channel + contrast + lift + detail + (channel - light) * .07)))
                           for channel in color)
        return nearest(contrasted, palette)

    for frames in (resting, striking):
        for index, frame in enumerate(frames):
            width, height = frame.size
            original = frame.get_flattened_data()
            light = [luminance(pixel[:3]) if pixel[3] else 0 for pixel in original]
            result = []
            for offset, (red, green, blue, alpha) in enumerate(original):
                if not alpha:
                    result.append((0, 0, 0, 0))
                    continue
                x, y = offset % width, offset // width
                color = (red, green, blue)
                exposed = (
                    x == 0 or not original[offset - 1][3]
                    or x == width - 1 or not original[offset + 1][3]
                    or y == 0 or not original[offset - width][3]
                    or y == height - 1 or not original[offset + width][3]
                )
                if is_slash_effect(profile, x, color, width):
                    result.append((*color, 255))
                else:
                    detail = 0
                    if not exposed:
                        surrounding = sum(light[index] for index in (offset - 1, offset + 1, offset - width, offset + width)) / 4
                        detail = max(-11, min(11, round((light[offset] - surrounding) * .26)))
                    result.append((*shade(color, exposed, detail), 255))
            styled = Image.new("RGBA", frame.size)
            styled.putdata(result)
            frames[index] = styled


def save_sheet(frames, motion, destination):
    with Image.open(GAME / motion["file"]) as source:
        atlas = Image.new("RGBA", source.size)
    for frame, placement in zip(frames, motion["frames"], strict=True):
        x, y, width, height = placement["rect"]
        atlas.paste(frame.resize((width, height), Image.Resampling.NEAREST), (x, y))
    relative = Path(motion["file"]).relative_to("asset")
    output = destination / relative
    output.parent.mkdir(parents=True, exist_ok=True)
    atlas.save(output, optimize=True)


def build_side(profile, destination):
    attack = read_json(f"sprites/{profile}.json")
    if attack.get("native_pixel_art"):
        return False
    idle = read_json(f"idle/{attack.get('idle_animation_id', profile)}.json")
    side = attack.get("direction_aliases", {}).get("right", "right")
    idle_motion = idle["animations"][side]
    attack_motion = attack["directional_attack_sheets"][side]
    resting = sample_frames(idle_motion)
    striking = sample_frames(attack_motion)
    style_references = []
    for view in ("front", "back"):
        style_references += sample_frames(idle["animations"][view], root=PIXEL, pixel_variant=True)[::4]
        style_references += sample_frames(attack["directional_attack_sheets"][view], root=PIXEL, pixel_variant=True)[::4]
    style_side(profile, resting, striking, shared_palette(style_references))
    striking[0] = striking[-1] = resting[0]
    save_sheet(resting, idle_motion, destination)
    save_sheet(striking, attack_motion, destination)
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Install pixel sheets in the game")
    options = parser.parse_args()
    destination = PIXEL if options.apply else STAGING
    profiles = sorted(path.stem for path in (METADATA / "sprites").glob("*.json") if path.stem != "manifest")
    count = sum(build_side(profile, destination) for profile in profiles)
    print(f"Built {count} side idle/attack pairs in {destination}")


if __name__ == "__main__":
    main()
