"""Register connected cave monster drawings to a common game pixel and foot grid."""

import argparse
import json
from pathlib import Path
from shutil import copy2

from PIL import Image, ImageChops


ROOT = Path(__file__).resolve().parents[1]
GAME = ROOT / "game"
METADATA = ROOT / "metadata/character/monster-motion.json"
STAGING = ROOT / ".build/cave-monsters/staged"
ALPHA_CUTOFF = 130


def source_cels(sheet, registration):
    columns, rows = registration["source_grid"]
    size = sheet.size
    for index in range(columns * rows):
        row, column = divmod(index, columns)
        cuts = registration.get("column_cuts", {}).get(str(row))
        if cuts is None:
            cuts = [boundary * size[0] // columns for boundary in range(columns + 1)]
        bounds = (cuts[column], row * size[1] // rows, cuts[column + 1], (row + 1) * size[1] // rows)
        yield sheet.crop(bounds)


def register(cel, size, pivot, scale, source_x, shift):
    mask = cel.getchannel("A").point(lambda alpha: 255 if alpha >= ALPHA_CUTOFF else 0)
    bounds = mask.getbbox()
    if bounds is None:
        raise ValueError("Empty source pose")
    left, top, right, bottom = bounds
    if not left or not top or right == cel.width or bottom == cel.height:
        raise ValueError(f"Pose touches the source cell edge: {bounds} in {cel.size}")

    # Use one scale for all connected poses. Ground remains fixed at the last opaque row.
    art = cel.crop(bounds)
    width, height = (round(length * scale) for length in art.size)
    art = art.resize((width, height), Image.Resampling.BOX)
    mask = art.getchannel("A").point(lambda alpha: 255 if alpha >= ALPHA_CUTOFF else 0)
    x = pivot[0] + round((left - source_x) * scale) + shift
    y = pivot[1] - mask.getbbox()[3]
    if x < 0 or y < 0 or x + width > size[0] or y + height > size[1]:
        raise ValueError(f"Registered pose exceeds {size}: {(x, y, width, height)}")
    frame = Image.new("RGBA", size)
    frame.paste(art.convert("RGB"), (x, y), mask)
    return frame


def pack(frames, columns, frame_size):
    width, height = frame_size
    atlas = Image.new("RGBA", (columns * width, len(frames) // columns * height))
    for index, frame in enumerate(frames):
        row, column = divmod(index, columns)
        atlas.paste(frame.resize(frame_size, Image.Resampling.NEAREST), (column * width, row * height))
    return atlas


def build_monster(metadata, profile, monster):
    registration = monster["pose_registration"]
    if any(value % 2 for value in (*metadata["frame_size"], *metadata["pivot"])):
        raise ValueError("Monster frame and pivot must align to the 2x native pixel grid")
    native_size = tuple(value // 2 for value in metadata["frame_size"])
    pivot = tuple(value // 2 for value in metadata["pivot"])

    with Image.open(GAME / monster["pose_atlas"]) as source:
        drawings = source_cels(source.convert("RGBA"), registration)
        poses = [register(cel, native_size, pivot, registration["scale"], x, shift)
                 for cel, x, shift in zip(drawings, registration["source_x"], registration["shift_x"], strict=True)]

    sources = set()
    for motion in ("walk", "attack"):
        order = registration[f"{motion}_order"]
        if len(order) != metadata["frame_count"]:
            raise ValueError(f"{profile} {motion}: wrong frame count")
        if motion == "attack" and (order[monster["impact_frame"]] != 6 or order[0] != order[-1]):
            raise ValueError(f"{profile}: the attack must hit on the impact pose and return to neutral")
        frames = [poses[index] for index in order]
        if len({frame.tobytes() for frame in frames}) != 4:
            raise ValueError(f"{profile} {motion}: expected four distinct connected poses")
        if any(frame.getchannel("A").getbbox()[3] != pivot[1] for frame in frames):
            raise ValueError(f"{profile} {motion}: ground registration differs from this monster's pivot")

        atlas = pack(frames, metadata["columns"], metadata["frame_size"])
        roundtrip = atlas.resize((atlas.width // 2, atlas.height // 2), Image.Resampling.NEAREST)
        roundtrip = roundtrip.resize(atlas.size, Image.Resampling.NEAREST)
        if ImageChops.difference(atlas, roundtrip).getbbox(alpha_only=False) is not None:
            raise ValueError(f"{profile} {motion}: pixels are not stored as 2x2 blocks")

        relative = Path(monster[f"{motion}_sheet"])
        destination = STAGING / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        atlas.save(destination, optimize=True)
        sources.add(relative)
    return sources


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="install the verified atlases into the game")
    args = parser.parse_args()
    metadata = json.loads(METADATA.read_text(encoding="utf-8"))
    outputs = set()
    for profile, monster in metadata["monsters"].items():
        if "pose_registration" in monster:
            outputs.update(build_monster(metadata, profile, monster))
    for relative in sorted(outputs):
        if args.apply:
            (GAME / relative).parent.mkdir(parents=True, exist_ok=True)
            copy2(STAGING / relative, GAME / relative)
        print(relative.as_posix())


if __name__ == "__main__":
    main()
