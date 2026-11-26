"""Build attack poses with anticipation, a planted strike, and follow-through."""

import argparse
import json
import sys
from pathlib import Path

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
GAME = ROOT / "game"
METADATA = ROOT / "metadata/character"
PIXEL = GAME / "asset/pixel"
STAGING = ROOT / ".build/impact-motion-qa/staged"
BLOCK = 4

sys.path.insert(0, str(GAME / "code"))
from character import ATTACK_HIT_FRAMES


# Native pixel travel at impact and the steepness of the preparation. The
# archer's existing shoulders/limbs carry the shot while the body stays put.
MOVEMENT = {
    "swordsman": (4, 2, 1.35),
    "guardian": (3, 2, 1.25),
    "archer": (0, 0, 1.22),
    "crossbowman": (2, 1, 1.27),
    "cleric": (2, 2, 1.34),
    "herbalist": (3, 2, 1.29),
    "frost-mage": (3, 2, 1.32),
    "shadow-thief": (4, 2, 1.45),
    "whitehair": (4, 2, 1.40),
}
WEIGHTED_HITS = {"swordsman", "guardian", "shadow-thief", "whitehair"}


def movement_at(frame, hit, last):
    keys = ((0, 0), (hit - 4, -.32), (hit - 2, -.55), (hit - 1, .16), (hit, 1),
            (hit + 1, .84), (hit + 2, .53), (min(last - 1, hit + 4), .18), (last, 0))
    for (first, start), (end, finish) in zip(keys, keys[1:]):
        if frame <= end:
            return start + (finish - start) * (frame - first) / (end - first)
    return 0


def source_pose(frame, hit, curve, hold_impact):
    if frame < hit - 1:
        return round(hit * (frame / hit) ** curve)
    if hold_impact and frame == hit + 1:
        return hit
    return frame


def rooted_pose(frame, dx, dy, foot, *, density=1):
    """Offset the head, hands and gear together and leave the sole row planted."""
    if not (dx or dy):
        return frame
    width, height = frame.size
    planted = foot - 5 * density
    output = frame.copy()
    output.paste((0, 0, 0, 0), (0, 0, width, planted))
    for y in range(planted):
        weight = min(1, (planted - y - 1) / (10 * density))
        source_y = y - round(dy * weight)
        if 0 <= source_y < planted:
            strip = frame.crop((0, source_y, width, source_y + 1))
            output.paste(strip, (round(dx * weight), y))
    return output


def moving_pose(poses, profile, view, facing, index, hit, foot, *, density=1):
    horizontal, vertical, curve = MOVEMENT[profile]
    pose = poses[source_pose(index, hit, curve, profile in WEIGHTED_HITS)]
    force = movement_at(index, hit, len(poses) - 1)
    if view == "side":
        side = -1 if facing == "left" else 1
        dx, dy = side * round(horizontal * force), round(-.5 * vertical * abs(force))
        if profile in ("swordsman", "whitehair") and hit <= index <= hit + 3:
            # These original side cels already have a broad visible blade arc.
            dx, dy = 0, 0
    else:
        sign = -1 if view == "back" else 1
        dx, dy = sign * round(.35 * horizontal * force), sign * round(vertical * force)
    return rooted_pose(pose, dx * density, dy * density, foot, density=density)


def build_motion(profile, view, facing, motion, hit, foot, destination):
    relative = Path(motion["file"]).relative_to("asset")
    cells = [frame["rect"] for frame in motion["frames"]]
    with Image.open(PIXEL / relative) as source:
        atlas = Image.new("RGBA", source.size)
        poses = [source.crop((x, y, x + w, y + h)).convert("RGBA").resize(
            (w // BLOCK, h // BLOCK), Image.Resampling.NEAREST,
        ) for x, y, w, h in cells]
    for index, (x, y, width, height) in enumerate(cells):
        rendered = moving_pose(poses, profile, view, facing, index, hit, foot)
        atlas.paste(rendered.resize((width, height), Image.Resampling.NEAREST), (x, y))
    output = (destination / relative).with_name("attack-motion-sheet.png")
    output.parent.mkdir(parents=True, exist_ok=True)
    atlas.save(output, optimize=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Install the derived game attack sheets")
    args = parser.parse_args()
    destination = PIXEL if args.apply else STAGING
    for config in sorted((METADATA / "sprites").glob("*.json")):
        profile = config.stem
        if profile not in MOVEMENT:
            continue
        attack = json.loads(config.read_text(encoding="utf-8"))
        idle_path = METADATA / "idle" / f"{attack.get('idle_animation_id', profile)}.json"
        idle = json.loads(idle_path.read_text(encoding="utf-8"))
        side_key = attack.get("direction_aliases", {}).get("right", "right")
        facing = attack.get("side_facing", "right")
        for view, key in (("front", "front"), ("back", "back"), ("side", side_key)):
            motion = attack["directional_attack_sheets"][key]
            character_dir = next(part for part in Path(motion["file"]).parts if part.endswith(f"-{profile}"))
            build_motion(profile, view, facing, motion, ATTACK_HIT_FRAMES[character_dir],
                         idle["pivot"][1] // BLOCK, destination)
    print(f"Built attack-motion sheets in {destination}")


if __name__ == "__main__":
    main()
