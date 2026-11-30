"""Register caster pose atlases on the shared battle pixel grid."""

import argparse
import json
from hashlib import sha256
from pathlib import Path
from statistics import median

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from build_arcane_mage import ROOT, motion_record, save_json
from build_arcane_mage_turnaround import CEL, GRID, NATIVE_HEIGHT, PIVOT
from build_defender_sprites import connected_components, install, pack, validate_poses
from build_guard_sprites import card, split_poses, write_png


WORK = ROOT / ".build/caster-art"
PLAYER = Path("asset/character/player")
SOURCE_VIEWS = ("front", "side", "back")
POSE_NAMES = ("idle", "prepare", "cast", "recover")
ATTACK_ORDER = (0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 0, 0)
IDLE_ORDER = (0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0)
ALPHA_CUTOFF = 180

CASTERS = {
    "ripple-mage": ("24-ripple-mage", "잔향술사", "#8bbce3", "시계 지팡이 시전"),
    "dream-mage": ("25-dream-mage", "몽화술사", "#d7afd6", "꿈의 등불 시전"),
    "oracle-mage": ("26-oracle-mage", "별점술사", "#c6aecf", "별자리 카드 전개"),
    "cinder-mage": ("27-cinder-mage", "화로술사", "#f48a63", "화로 발사"),
    "tempest-mage": ("28-tempest-mage", "뇌운술사", "#80cfc3", "뇌운 방전"),
    "beacon-mage": ("29-beacon-mage", "극광술사", "#f2abbf", "정찰 드론 전개"),
    "elegy-mage": ("30-elegy-mage", "만가술사", "#baa6d0", "깃펜 지휘"),
}


def sole_center(sample):
    """Use the width of both soles across a band, even if one boot ends higher."""
    alpha = sample.getchannel("A")
    width, height = sample.size
    band = alpha.crop((0, round(height * .955), width, height))
    projection = list(band.getprojection()[0]) + [0]
    start, runs = None, []
    for x, occupied in enumerate(projection):
        if occupied and start is None:
            start = x
        elif not occupied and start is not None:
            if x - start >= height * .052:
                runs.append((start, x))
            start = None
    if not runs:
        raise ValueError("No boot sole within the ground band")
    return round((runs[0][0] + runs[-1][1]) / 2)


def register_pose(sample, scale, sole_x, strokes=(), *, keep_floating=False):
    size = tuple(round(length * scale) for length in sample.size)
    reduced = sample.resize(size, Image.Resampling.LANCZOS)
    alpha = reduced.getchannel("A").point(lambda a: 255 if a >= 128 else 0)
    reduced = reduced.convert("RGB").filter(ImageFilter.UnsharpMask(radius=.7, percent=85, threshold=4))
    # A one-native-pixel rim keeps silver hair, pale skin and dark equipment
    # equally legible against both bright and shaded battlefield tiles.
    rim = ImageChops.subtract(alpha, alpha.filter(ImageFilter.MinFilter(3)))
    reduced.paste(Image.blend(reduced, Image.new("RGB", size, "#191827"), .45), mask=rim)
    for x0, y0, x1, y1 in strokes:
        # Preserve fine connected thread or shaft outlines dropped by downsampling.
        path = ((x0, y0), (x1, y1))
        ImageDraw.Draw(reduced).line(path, fill=reduced.getpixel((x0, y0)))
        ImageDraw.Draw(alpha).line(path, fill=255)
    reduced.putalpha(alpha)
    main, *specks = connected_components(alpha)
    if not keep_floating and any(len(speck) > 5 for speck in specks):
        raise ValueError("A source pose has a separated stroke after pixel registration")
    if specks:
        cleaned = Image.new("L", reduced.size)
        ImageDraw.Draw(cleaned).point(main, fill=255)
        if keep_floating:
            for island in specks:
                if len(island) > 5:
                    ImageDraw.Draw(cleaned).point(island, fill=255)
        reduced.putalpha(cleaned)
    foot = reduced.getbbox()[3]
    x, y = PIVOT[0] - round(sole_x * scale), PIVOT[1] - foot
    left, top, right, _ = reduced.getbbox()
    if min(x + left, y + top) < 0 or x + right > GRID:
        raise ValueError("A caster pose would clip its cell")
    frame = Image.new("RGBA", (GRID, GRID))
    frame.alpha_composite(reduced, (x, y))
    return frame


def unify_palette(views):
    """Derive one palette from visible pixels in all poses to avoid flickering ramps."""
    frames = [frame for poses in views.values() for frame in poses]
    colors = [rgb[:3] for frame in frames for rgb in frame.get_flattened_data() if rgb[3]]
    sample = Image.new("RGB", (len(colors), 1))
    sample.putdata(colors)
    palette = sample.quantize(colors=96, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    for frame in frames:
        alpha = frame.getchannel("A")
        rgb = frame.convert("RGB").quantize(palette=palette, dither=Image.Dither.NONE).convert("RGB")
        frame.paste((0, 0, 0, 0), (0, 0, GRID, GRID))
        frame.paste(rgb, mask=alpha)


def preserve_iris_colors(frame, sample, scale, sole_x, centers, tones):
    """Retain small islands of original iris pigment lost when reducing the face to pixels."""
    width, height = (round(length * scale) for length in sample.size)
    ox, oy = PIVOT[0] - round(sole_x * scale), PIVOT[1] - height
    for cx, cy in centers:
        for y in range(cy - 2, cy + 3):
            for x in range(cx - 2, cx + 3):
                left, right = [round((px - ox) * sample.width / width) for px in (x, x + 1)]
                top, bottom = [round((py - oy) * sample.height / height) for py in (y, y + 1)]
                source = sample.crop((left, top, right, bottom))
                pigments = [p[:3] for p in source.get_flattened_data() if p[3] and any(
                    sum((a - b) ** 2 for a, b in zip(p, tone)) < 34 ** 2 for tone in tones)]
                if pigments and len(pigments) >= source.width * source.height * .25:
                    color = tuple(round(median(channel)) for channel in zip(*pigments))
                    frame.putpixel((x, y), (*color, 255))


def idle_breath(neutral):
    waist = 119
    standing = Image.new("RGBA", neutral.size)
    standing.paste(neutral.crop((0, waist, GRID, GRID)), (0, waist))
    standing.alpha_composite(neutral.crop((0, 0, GRID, waist)), (0, 1))
    return standing


def save_idle_parts(neutral, boundaries, stage, destination, *, added_soles=None):
    remaining = neutral.getchannel("A")
    if added_soles is not None:
        remaining = ImageChops.subtract(remaining, added_soles)
    masks = {}
    for name, polygon in boundaries.items():
        mask = Image.new("L", neutral.size)
        ImageDraw.Draw(mask).polygon(polygon, fill=255)
        masks[name] = ImageChops.multiply(remaining, mask)
        remaining = ImageChops.subtract(remaining, masks[name])
    if added_soles is not None:
        masks["legs"] = ImageChops.lighter(masks["legs"], added_soles)
    masks["body"] = remaining

    composite = Image.new("RGBA", neutral.size)
    paths, files = {}, []
    for name, mask in masks.items():
        if not mask.getbbox():
            raise ValueError(f"{destination} has no pixels for {name}")
        part = Image.new("RGBA", neutral.size)
        part.paste(neutral, mask=mask)
        composite.alpha_composite(part)
        path = destination / f"{name}.png"
        paths[name] = path.as_posix()
        files.append(write_png(stage / "game" / path, part))
    if composite.tobytes() != neutral.tobytes():
        raise ValueError(f"{destination} parts do not reproduce the registered idle")
    return paths, files


def stage_profile(slug, entry, stage, *, authoring_tool="tools/build_caster_sprites.py"):
    profile, name, accent, attack_label = entry
    source = PLAYER / "icon/source" / slug
    raw_path = ROOT / "game" / source / "pose-atlas.png"
    with Image.open(raw_path) as raw:
        poses = split_poses(raw.convert("RGBA"), len(POSE_NAMES), ALPHA_CUTOFF)
    layout = json.loads((ROOT / "game" / source / "registration.json").read_text(encoding="utf-8"))
    sole_centers = layout.get("sole_centers") or [
        [sole_center(cel) for cel in row] for row in poses
    ]
    scale = NATIVE_HEIGHT / median(cell.height for cell in poses[0])
    repairs = layout.get("native_strokes", {})
    components = layout.get("silhouette_components", {})
    views = {view: tuple(register_pose(row[index], scale, centers[index],
                                      repairs.get(pose_name, {}).get(view, ()),
                                      keep_floating=components.get(view, {}).get(pose_name, 1) > 1)
                         for row, centers, pose_name in zip(poses, sole_centers, POSE_NAMES, strict=True))
             for index, view in enumerate(SOURCE_VIEWS)}
    unify_palette(views)
    for view_index, view in enumerate(("front", "side")):
        for pose_index, frame in enumerate(views[view]):
            preserve_iris_colors(frame, poses[pose_index][view_index], scale, sole_centers[pose_index][view_index],
                                 layout["iris_centers"][view][pose_index], layout["iris_tones"])

    meta = Path("metadata/character")
    rig_path = meta / "layers" / f"{slug}.json"
    common = {"id": slug, "name": name, "cell_size": [CEL, CEL], "pivot": [2 * p for p in PIVOT],
              "fps": 16, "frames_per_direction": 16, "layer_rig": rig_path.as_posix()}
    idle = dict(common, cycle_ms=1000, animations={})
    attack = dict(common, native_pixel_art=True, action_label=attack_label, hit_frame=7,
                  side_facing="right", direction_aliases={"right": "side"}, release_points={},
                  directional_attack_sheets={}, native_socket_poses=layout["socket_poses"])
    provenance = {
        "id": slug, "name": name, "method": "whole_pixel_poses", "authoring_tool": authoring_tool,
        "original_atlas": (source / "pose-atlas.png").as_posix(), "original_sha256": sha256(raw_path.read_bytes()).hexdigest(),
        "native_cell": [GRID, GRID], "native_pivot": list(PIVOT), "authoring_scale": scale,
        "alpha_cutoff": ALPHA_CUTOFF, "source_views": list(SOURCE_VIEWS), "pose_order": list(POSE_NAMES),
        "source_sole_centers": sole_centers, "frame_order": {"idle": IDLE_ORDER, "attack": ATTACK_ORDER}, "views": {},
    }
    outputs = []
    main = PLAYER / "main" / profile
    for view, cels in views.items():
        strip = Image.new("RGBA", (len(cels) * GRID, GRID))
        for index, cel in enumerate(cels):
            strip.paste(cel, (index * GRID, 0))
        strip_path = source / "registered" / f"{view}.png"
        written = write_png(stage / "game" / strip_path, strip)
        outputs.append(written)
        layer_path = PLAYER / "icon/layers" / slug / view / "visible"
        parts, part_files = save_idle_parts(cels[0], layout["idle_parts"][view], stage, layer_path)
        outputs.extend(part_files)
        provenance["views"][view] = {"source": strip_path.as_posix(), "sha256": sha256(written.read_bytes()).hexdigest(),
                                     "visible_idle_parts": parts}
        attack["release_points"][view] = [2 * n for n in layout["release_points"][view]]

        for motion, frames, order, records in (
            ("idle", (cels[0], idle_breath(cels[0])), IDLE_ORDER, idle["animations"]),
            ("attack", cels, ATTACK_ORDER, attack["directional_attack_sheets"]),
        ):
            sequence = [(frames[index], {"composite": frames[index]}, ["composite"], None, None) for index in order]
            # Floating equipment may separate from its owner in a specific painted keyframe.
            expected = [components.get(view, {}).get(POSE_NAMES[i] if motion == "attack" else "idle", 1) for i in order]
            validate_poses(profile, view, motion, sequence, cels[0], component_counts=expected)
            path = main / view / f"{motion}-sheet.png"
            outputs.append(write_png(stage / "game" / path, pack(sequence)))
            records[view] = motion_record(path, loop=motion == "idle")

    portrait = main / "skill/profile/deployment-square.png"
    if layout.get("use_deployment_card"):
        attack["deployment_card"] = portrait.as_posix()
    outputs.append(write_png(stage / "game" / portrait, card(views["front"][0], accent, deployment=True)))
    original_portrait = ROOT / "game" / source / "portrait-original.png"
    with Image.open(original_portrait) as original:
        face = original.convert("RGB").resize((128, 128), Image.Resampling.LANCZOS)
    outputs.append(write_png(stage / "game" / main / "skill/profile/shop-portrait.png", face))
    for path, value in ((rig_path, provenance), (meta / "idle" / f"{slug}.json", idle),
                        (meta / "sprites" / f"{slug}.json", attack)):
        save_json(stage / path, value)
        outputs.append(stage / path)
    return outputs, views


def build_registered_roster(roster, work, tool, description):
    """Stage a whole profession or selected profiles using the same source registration."""
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--profile", choices=roster, action="append")
    args = parser.parse_args()
    stage = work / "staged"
    outputs = []
    for slug in args.profile or roster:
        files, _ = stage_profile(slug, roster[slug], stage, authoring_tool=tool)
        outputs.extend(files)
    if args.apply:
        changed = [p for p in outputs if not (ROOT / p.relative_to(stage)).is_file()
                   or p.read_bytes() != (ROOT / p.relative_to(stage)).read_bytes()]
        install(changed, work)
    else:
        print(f"Staged {len(outputs)} files in {stage}")


def save_preview(all_views, path):
    overview = Image.new("RGB", (GRID * 4, GRID * 3 * len(all_views)), "#344854")
    for actor, views in enumerate(all_views):
        for view, tiles in enumerate(views.values()):
            for pose, tile in enumerate(tiles):
                overview.paste(tile, (pose * GRID, (actor * 3 + view) * GRID - 35), tile)
    write_png(path, overview)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="install the staged sheets and metadata")
    parser.add_argument("--profile", choices=CASTERS, action="append", help="stage only these profiles")
    args = parser.parse_args()
    stage = WORK / "staged"
    outputs, all_views = [], []
    for slug in args.profile or CASTERS:
        files, views = stage_profile(slug, CASTERS[slug], stage)
        outputs.extend(files)
        all_views.append(views)
    save_preview(all_views, WORK / "registered-poses.png")
    if args.apply:
        changed = [path for path in outputs if not (ROOT / path.relative_to(stage)).is_file()
                   or path.read_bytes() != (ROOT / path.relative_to(stage)).read_bytes()]
        install(changed, WORK)
    else:
        print(f"Staged {len(outputs)} caster outputs in {stage}")


if __name__ == "__main__":
    main()
