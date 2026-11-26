"""Build boss skill atlases from six native key poses or register new source art."""

import argparse
import json
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

from build_airborne_redraw import read_drawings, register
from build_cave_monster_sprites import METADATA, ROOT, pack


MANIFEST = Path("metadata/character/boss-special-art.json")
FRAME_SIZE = (320, 320)
NATIVE_SIZE = (160, 160)
PIVOT_X = 77
GROUND = (143,) * 6
FLIGHT = (137,) * 4 + (143,) * 2


@dataclass(frozen=True)
class ArtFit:
    width: int
    height: int
    anchors: tuple[int, ...]
    poses: tuple[str, ...]
    baselines: tuple[int, ...] = GROUND
    lower_cut: int = 512


ART_FIT = {
    "cave-drill-boss": ArtFit(130, 110, (253, 253, 246, 254, 256, 249),
                             ("ready", "retract", "heat", "puncture", "steam", "recover"), lower_cut=542),
    "cave-stalactite-bat-boss": ArtFit(123, 106, (266, 265, 250, 249, 250, 261),
                                     ("hover", "rise", "tuck", "dive", "land", "takeoff"), FLIGHT),
    "cave-lamplighter-boss": ArtFit(145, 124, (235, 232, 234, 260, 249, 239),
                                   ("ready", "gather", "lift", "aim", "discharge", "recover"), lower_cut=533),
    "castle-overlord": ArtFit(124, 124, (280, 275, 277, 274, 273, 273),
                              ("ready", "brace", "guard", "shatter", "recoil", "renew")),
}


def _source_layout(fit):
    boxes, anchors = [], []
    for index, x in enumerate(fit.anchors):
        row, column = divmod(index, 3)
        edges = (0, fit.lower_cut if row else 512, 1024, 1536)
        left, right = edges[column:column + 2]
        boxes.append((left / 1536, row / 2, right / 1536, (row + 1) / 2))
        anchors.append(((x + column * 512 - left) / (right - left), .5))
    return {"boxes": boxes, "anchors": anchors}


def _registered_poses(source, fit):
    with Image.open(source) as sheet:
        drawings = read_drawings(sheet.convert("RGBA"), _source_layout(fit))
    poses, _ = register(drawings, fit.width, fit.height)
    frames = []
    for pose, baseline in zip(poses, fit.baselines, strict=True):
        frame = Image.new("RGBA", NATIVE_SIZE)
        offset = (PIVOT_X - pose.anchor[0], baseline - pose.image.height)
        right = offset[0] + pose.image.width
        if min(offset) < 3 or right > NATIVE_SIZE[0] - 3:
            raise ValueError(f"Pose bounds {offset}, {right}, {baseline} exceed native cel")
        frame.paste(pose.image, offset)
        frames.append(frame)
    return frames


def _check_poses(profile, frames, baselines):
    if len({frame.tobytes() for frame in frames}) != 6:
        raise ValueError(f"{profile}: all six pose drawings must be different")
    for index, (frame, baseline) in enumerate(zip(frames, baselines, strict=True)):
        box = frame.getchannel("A").getbbox()
        if box is None or min(box[:2]) < 3 or box[2] > 157 or box[3] != baseline:
            raise ValueError(f"{profile}: invalid pose {index} at {box}, target baseline {baseline}")


def _save(image, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, optimize=True)


def _save_runtime_atlas(profile, frames, entry, output):
    _check_poses(profile, frames, entry["baselines"])
    atlas = pack(frames + [frames[0]] * 2, 4, FRAME_SIZE)
    _save(atlas, output / entry["skill_sheet"])


def _register_sources(sources, output):
    monsters = json.loads(METADATA.read_text(encoding="utf-8"))["monsters"]
    profiles = {}
    for profile, fit in ART_FIT.items():
        folder = monsters[profile]["folder"]
        sprite_root = Path("asset/pixel/character/monster")
        source = sprite_root / "icon/source" / folder / "boss-skill-keyposes.png"
        runtime = sprite_root / "main" / folder / "side/boss-skill-sheet.png"
        entry = {"keypose_source": source.as_posix(), "skill_sheet": runtime.as_posix(),
                 "poses": fit.poses, "baselines": fit.baselines}
        frames = _registered_poses(sources / f"{profile}.png", fit)
        _save_runtime_atlas(profile, frames, entry, output / "game")
        _save(pack(frames, 3, NATIVE_SIZE), output / "game" / source)
        profiles[profile] = entry
    destination = output / MANIFEST
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps({
        "description": "Native 160-pixel connected key poses; runtime 4 × 2 atlas with six active cels.",
        "profiles": profiles,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _rebuild(manifest, output):
    project = manifest.parents[2]
    profiles = json.loads(manifest.read_text(encoding="utf-8"))["profiles"]
    width, height = NATIVE_SIZE
    for profile, entry in profiles.items():
        with Image.open(project / "game" / entry["keypose_source"]) as sheet:
            sheet = sheet.convert("RGBA")
        if sheet.size != (3 * width, 2 * height):
            raise ValueError(f"{profile}: invalid keypose sheet size {sheet.size}")
        frames = [sheet.crop((x, y, x + width, y + height))
                  for y in range(0, sheet.height, height) for x in range(0, sheet.width, width)]
        _save_runtime_atlas(profile, frames, entry, output / "game")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--source-dir", type=Path, help="Register the four complete 3 × 2 originals")
    source.add_argument("--manifest", type=Path, default=ROOT / MANIFEST,
                        help="Rebuild from the native keypose assets in the given manifest's project")
    parser.add_argument("--output", type=Path, default=ROOT / ".build/boss-specials/staged")
    args = parser.parse_args()
    output = args.output.resolve()
    if output == ROOT or output.is_relative_to(ROOT / "game"):
        parser.error("use a staging directory outside the live game tree")
    if args.source_dir:
        _register_sources(args.source_dir, output)
    else:
        _rebuild(args.manifest.resolve(), output)


if __name__ == "__main__":
    main()
