"""Register six connected monster drawings and build candidate game atlases.

The manifest's profiles map uses monster-motion.json IDs. Each entry has a
source image path relative to the manifest, and optional width, height,
baseline and reach in native pixels. The art is arranged in reading order:
neutral, upstroke, downstroke, anticipation, impact, recovery. Use normalized
columns and rows to adapt the grid, or six normalized [left, top, right, bottom]
boxes for individual poses. Optional anchors specify six normalized [x, y]
points relative to their panels, identifying the same torso point in each.
Grounded entries in monster-motion.json keep their lowest pixel at the baseline.
Optional runtime_overrides select alternate atlas paths, such as a damaged boss.
"""

import argparse
import json
from pathlib import Path
from typing import NamedTuple

from PIL import Image

from build_cave_monster_sprites import GAME, METADATA, pack


POSE_NAMES = ("neutral", "upstroke", "downstroke", "anticipation", "impact", "recovery")
NEUTRAL, UPSTROKE, DOWNSTROKE, ANTICIPATION, IMPACT, RECOVERY = range(len(POSE_NAMES))
CELL_MARGIN = 3
RENDER_PADDING = 32


class Pose(NamedTuple):
    image: Image.Image
    anchor: tuple[int, int]


class Keyframe(NamedTuple):
    index: int
    pose: int
    x: int
    y: int
    pitch: float


def panel_boxes(config):
    if "boxes" in config:
        return config["boxes"]
    columns = config.get("columns", (0, 1 / 3, 2 / 3, 1))
    rows = config.get("rows", (0, 1 / 2, 1))
    if len(columns) != 4 or len(rows) != 3:
        raise ValueError("expected four column boundaries and three row boundaries")
    return [(left, top, right, bottom)
            for top, bottom in zip(rows, rows[1:])
            for left, right in zip(columns, columns[1:])]


def read_drawings(sheet, config):
    boxes = panel_boxes(config)
    anchors = config.get("anchors", [None] * len(POSE_NAMES))
    if len(boxes) != len(POSE_NAMES) or len(anchors) != len(POSE_NAMES):
        raise ValueError("expected six pose boxes and six anchors")
    cutoff = config.get("alpha_cutoff", 130)
    if not 1 <= cutoff <= 255:
        raise ValueError("alpha_cutoff must be in 1–255")
    alpha_lut = [255 if alpha >= cutoff else 0 for alpha in range(256)]
    drawings = []
    for name, (left, top, right, bottom), anchor in zip(POSE_NAMES, boxes, anchors, strict=True):
        if not (0 <= left < right <= 1 and 0 <= top < bottom <= 1):
            raise ValueError(f"{name}: expected ordered normalized panel boundaries")
        panel = sheet.crop((round(left * sheet.width), round(top * sheet.height),
                            round(right * sheet.width), round(bottom * sheet.height)))
        mask = panel.getchannel("A").point(alpha_lut)
        bounds = mask.getbbox()
        if bounds is None:
            raise ValueError(f"{name}: empty source panel")
        x0, y0, x1, y1 = bounds
        if x0 == 0 or y0 == 0 or x1 == panel.width or y1 == panel.height:
            raise ValueError(f"{name}: the drawing touches the panel edge {bounds} in {panel.size}; adjust boxes")
        art = Image.new("RGBA", (x1 - x0, y1 - y0))
        art.paste(panel.crop(bounds).convert("RGB"), (0, 0), mask.crop(bounds))
        position = (art.width / 2, art.height)
        if anchor is not None:
            x, y = anchor
            if not (0 <= x <= 1 and 0 <= y <= 1):
                raise ValueError(f"{name}: expected a normalized anchor point")
            position = (x * panel.width - x0, y * panel.height - y0)
            if not (0 <= position[0] < art.width and 0 <= position[1] < art.height):
                raise ValueError(f"{name}: torso anchor falls outside the drawing")
        drawings.append((art, position))
    return drawings


def register(drawings, width, height):
    scale = min(width / max(art.width for art, _ in drawings),
                height / max(art.height for art, _ in drawings))
    poses = []
    for art, anchor in drawings:
        size = (max(1, round(art.width * scale)), max(1, round(art.height * scale)))
        native = art.resize(size, Image.Resampling.NEAREST)
        bounds = native.getchannel("A").getbbox()
        if bounds is None:
            raise ValueError("an entire pose disappeared when sampled on the native pixel grid")
        position = (round(anchor[0] * scale) - bounds[0], round(anchor[1] * scale) - bounds[1])
        poses.append(Pose(native.crop(bounds), position))
    return poses, scale


def keyframes(hit, reach):
    walk = (
        Keyframe(0, NEUTRAL, 0, 0, 0),
        Keyframe(2, NEUTRAL, -1, -2, 1),
        Keyframe(4, UPSTROKE, -1, -5, 3),
        Keyframe(6, UPSTROKE, 0, -6, 1),
        Keyframe(8, NEUTRAL, 2, -4, -1),
        Keyframe(10, DOWNSTROKE, 3, -1, -3),
        Keyframe(12, DOWNSTROKE, 2, 2, -2),
        Keyframe(15, NEUTRAL, 0, 0, 0),
    )
    attack = (
        Keyframe(0, NEUTRAL, 0, 0, 0),
        Keyframe(2, ANTICIPATION, -2, -2, 1),
        Keyframe(hit - 2, ANTICIPATION, -5, -5, 4),
        Keyframe(hit - 1, ANTICIPATION, -2, -3, 2),
        Keyframe(hit, IMPACT, reach, 0, -3),
        Keyframe(hit + 1, IMPACT, max(0, reach - 2), 2, -2),
        Keyframe(hit + 2, RECOVERY, reach // 2, 3, -1),
        Keyframe(13, RECOVERY, 2, 1, 1),
        Keyframe(15, NEUTRAL, 0, 0, 0),
    )
    return walk, attack


def draw_frame(pose, size, origin, motion, torso_anchor, ground_baseline):
    x, y, pitch = motion
    x += origin[0] + RENDER_PADDING
    y += origin[1] + RENDER_PADDING
    width, height = size
    padding = RENDER_PADDING
    frame = Image.new("RGBA", (width + 2 * padding, height + 2 * padding))
    frame.paste(pose.image, (x - pose.anchor[0], y - pose.anchor[1]))
    if pitch:
        center_y = y if torso_anchor else y - pose.image.height // 2
        frame = frame.rotate(pitch, resample=Image.Resampling.NEAREST, center=(x, center_y))
    bounds = frame.getchannel("A").getbbox()
    if not bounds:
        raise ValueError("the registered pose is empty")
    top = padding if ground_baseline is None else bounds[3] - ground_baseline
    if not (padding + CELL_MARGIN <= bounds[0] < bounds[2] <= padding + width - CELL_MARGIN
            and top + CELL_MARGIN <= bounds[1] < bounds[3] <= top + height - CELL_MARGIN):
        raise ValueError(f"registered pose exceeds the native cell margin at offset {motion}; review size and anchors")
    return frame.crop((padding, top, padding + width, top + height))


def motion_frames(poses, size, origin, keys, torso_anchor, ground_baseline=None):
    frames = []
    for start, end in zip(keys, keys[1:]):
        for index in range(start.index, end.index):
            fraction = (index - start.index) / (end.index - start.index)
            draw = start.pose if fraction < .5 else end.pose
            x = round(start.x + (end.x - start.x) * fraction)
            y = round(start.y + (end.y - start.y) * fraction)
            pitch = start.pitch + (end.pitch - start.pitch) * fraction
            frames.append(draw_frame(poses[draw], size, origin, (x, y, pitch), torso_anchor, ground_baseline))
    last = keys[-1]
    frames.append(draw_frame(poses[last.pose], size, origin, (last.x, last.y, last.pitch), torso_anchor, ground_baseline))
    return frames


def build_profile(profile, spec, source_dir, output, metadata):
    monster = metadata["monsters"][profile]
    hit = monster["impact_frame"]
    frame_size = tuple(metadata["frame_size"])
    pivot = tuple(metadata["pivot"])
    columns, count = metadata["columns"], metadata["frame_count"]
    if any(value % 2 for value in (*frame_size, *pivot)) or count != 16 or not 5 <= hit <= 10:
        raise ValueError("expected an even frame size and pivot, 16 frames, and an impact frame in 5–10")
    native_size = tuple(value // 2 for value in frame_size)
    pivot_x, pivot_y = (value // 2 for value in pivot)
    width, height = spec.get("width", 112), spec.get("height", 96)
    baseline = spec.get("baseline", pivot_y - 5)
    reach = spec.get("reach", 7)
    if not (0 < width < native_size[0] and 0 < height < native_size[1]
            and 0 < baseline < native_size[1] and 0 <= reach <= 16):
        raise ValueError("invalid native width, height, baseline or reach")

    with Image.open(source_dir / spec["source"]) as sheet:
        drawings = read_drawings(sheet.convert("RGBA"), spec)
    poses, scale = register(drawings, width, height)
    origin = (pivot_x, baseline - (poses[NEUTRAL].image.height - poses[NEUTRAL].anchor[1]))
    torso_anchor = spec.get("anchors") is not None
    ground_baseline = baseline if monster.get("grounded_pose_atlas") else None
    walk_keys, attack_keys = keyframes(hit, reach)
    walk = motion_frames(poses, native_size, origin, walk_keys, torso_anchor, ground_baseline)
    attack = motion_frames(poses, native_size, origin, attack_keys, torso_anchor, ground_baseline)

    unique_walk, unique_attack = (len({frame.tobytes() for frame in sequence}) for sequence in (walk, attack))
    if min(unique_walk, unique_attack) < 12 or not (walk[0] == walk[-1] == attack[0] == attack[-1]):
        raise ValueError("expected at least twelve distinct frames per motion and a shared ready pose")
    for motion, frames, size in (("pose_atlas", walk + attack, native_size),
                                 ("walk_sheet", walk, frame_size), ("attack_sheet", attack, frame_size)):
        path = (output / monster[motion]).resolve()
        if not path.is_relative_to(output) or path.is_relative_to(GAME.resolve()):
            raise ValueError(f"the output must be outside the game's asset tree: {path}")
        path.parent.mkdir(parents=True, exist_ok=True)
        pack(frames, columns, size).save(path, optimize=True)

    print(f"{profile}: {scale:.3f}x, baseline {baseline}, impact frame {hit}, "
          f"{unique_walk}/{unique_attack} distinct walk/attack frames")
    print("  " + ", ".join(f"{name} {pose.image.width}x{pose.image.height}"
                          for name, pose in zip(POSE_NAMES, poses, strict=True)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True, help="JSON map of profiles and source poses")
    parser.add_argument("--output", type=Path, required=True, help="candidate output root outside game assets")
    args = parser.parse_args()
    metadata = json.loads(METADATA.read_text(encoding="utf-8"))
    manifest = json.loads(args.manifest.read_text(encoding="utf-8-sig"))
    output = args.output.resolve()
    overrides = manifest.get("runtime_overrides", {})
    for profile, spec in manifest["profiles"].items():
        try:
            for field in ("pose_atlas", "walk_sheet", "attack_sheet"):
                if field in overrides.get(profile, {}):
                    metadata["monsters"][profile][field] = overrides[profile][field]
            build_profile(profile, spec, args.manifest.parent, output, metadata)
        except (OSError, ValueError, KeyError, TypeError) as error:
            parser.exit(1, f"{profile}: {error}\n")


if __name__ == "__main__":
    main()
