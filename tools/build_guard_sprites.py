"""Register and stage whole-pose pixel art for the six new Guards.

Raw inputs are `<slug>.png` in a 3-column grid: front, back, and right side.
Six rows provide idle, start, windup, impact, follow-through, and settle.
Eight-row sources insert a lift and a passing pose on the way to impact.
Legacy two- and three-row sources remain available for the original motion.
Pre-registered strips can also be supplied as `<slug>/<view>.png`.
With no inputs, rebuild from the latest installed registered 160px source strips.
"""

import argparse
import json
from hashlib import sha256
from pathlib import Path
from shutil import copy2
from statistics import median

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from build_arcane_mage import ROOT, motion_record, save_json
from build_arcane_mage_turnaround import CEL, GRID, NATIVE_HEIGHT, PIVOT, VIEWS
from build_defender_sprites import connected_components, install, pack, validate_poses


GAME = ROOT / "game"
WORK = ROOT / ".build/guard-art"
PLAYER = Path("asset/character/player")
HIT = 7
EQUIPMENT_OVERHANG = 1
# Uniform whole-cel fits about the boot pivot, measured at the eye and jaw.
BODY_FITS = {"chainbreaker": 1.04, "ash-reaper": .97, "flameblade": .98, "dawnblade": .92}
POSE_NAMES = {
    1: ("idle", "anticipation", "impact"),
    2: ("idle", "start", "windup", "impact", "follow-through", "settle"),
    3: ("idle", "start", "lift", "windup", "passing", "impact", "follow-through", "settle"),
}
ATTACK_CELS = {
    1: (0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 1, 1, 0, 0, 0, 0),
    2: (0, 0, 1, 1, 2, 2, 2, 3, 3, 4, 4, 4, 5, 5, 0, 0),
    3: (0, 0, 1, 2, 3, 3, 4, 5, 5, 6, 6, 7, 7, 7, 0, 0),
}

# Profile, name, card accent, skill icons, and basic-attack label.
GUARDS = {
    "sun-hammer": ("18-sun-hammer", "해무리 망치병", "#e9b970",
                   ("hammer-tempo", "sun-wheel"), "망치 휘두르기"),
    "chainbreaker": ("19-chainbreaker", "텍사스", "#e7b762",
                     ("rush-readiness", "sword-rain"), "쌍검 교차 베기"),
    "ash-reaper": ("20-ash-reaper", "회색 집행자", "#9fb7db",
                   ("reaper-tempo", "ash-judgment"), "낫 베기"),
    "flameblade": ("21-flameblade", "홍염 검사", "#fb8e70",
                   ("flame-focus", "flame-twilight"), "불꽃 검 베기"),
    "dawnblade": ("22-dawnblade", "새벽 검객", "#efca83",
                  ("dawn-focus", "dawn-cleave"), "장검 베기"),
    "thunder-fist": ("23-thunder-fist", "벽력 권사", "#9cdef3",
                     ("fist-tempo", "thunder-forms"), "권갑 타격"),
}


def spans(projection, count):
    """Find islands separated by empty gutters before reducing pixel density."""
    occupied = [index for index, pixel in enumerate(projection) if pixel]
    breaks = [(right - left - 1, left, right)
              for left, right in zip(occupied, occupied[1:]) if right - left >= 5]
    cuts = sorted(sorted(breaks, reverse=True)[:count - 1], key=lambda gap: gap[1])
    if not occupied or len(cuts) != count - 1:
        raise ValueError("Cannot separate the whole poses into the requested grid")
    starts = [occupied[0], *(right for _, _, right in cuts)]
    stops = [*(left + 1 for _, left, _ in cuts), occupied[-1] + 1]
    slices = list(zip(starts, stops, strict=True))
    if min(end - start for start, end in slices) < len(occupied) / (count * 4):
        raise ValueError("A separated island is too small to be a pose")
    return slices


def split_poses(image, rows, cutoff):
    alpha = image.getchannel("A").point(lambda value: 255 if value >= cutoff else 0)
    poses = []
    for top, bottom in spans(alpha.getprojection()[1], rows):
        row = alpha.crop((0, top, image.width, bottom))
        parts = []
        for left, right in spans(row.getprojection()[0], len(VIEWS)):
            region = row.crop((left, 0, right, row.height))
            trim = region.getbbox()
            if not trim or trim[3] - trim[1] < image.height / (rows * 3):
                raise ValueError("A grid cell does not contain a complete figure")
            x, y, end_x, end_y = trim
            sample = image.crop((left + x, top + y, left + end_x, top + end_y))
            sample.putalpha(region.crop(trim))
            parts.append(sample)
        poses.append(parts)
    return poses


def boot_anchor(alpha, *, use_silhouette_bottom=True):
    left, top, right, bottom = alpha.getbbox()
    height = bottom - top
    threshold = max(3, round(height * .065))
    head = alpha.crop((0, top + round(height * .14), alpha.width, top + round(height * .35))).getbbox()
    center = (head[0] + head[2]) / 2 if head else (left + right) / 2
    for row in range(bottom - 1, bottom - max(4, round(height * .14)), -1):
        pixels = list(alpha.crop((left, row, right, row + 1)).get_flattened_data())
        ends = [index for index, value in enumerate(pixels) if value and (not index or not pixels[index - 1])]
        stops = [index + 1 for index, value in enumerate(pixels)
                 if value and (index + 1 == len(pixels) or not pixels[index + 1])]
        runs = [(start, end) for start, end in zip(ends, stops, strict=True)
                if end - start >= threshold and abs(left + (start + end) / 2 - center) < height * .32]
        if runs:
            sole_y = bottom if use_silhouette_bottom else row + 1
            return left + round((runs[0][0] + runs[-1][1]) / 2), sole_y
    raise ValueError("No planted boot sole found")


def register_pose(sample, scale, *, equipment_overhang=0):
    size = tuple(round(dimension * scale) for dimension in sample.size)
    scaled = sample.resize(size, Image.Resampling.LANCZOS)
    alpha = scaled.getchannel("A").point(lambda value: 255 if value >= 128 else 0)
    scaled.putalpha(alpha)
    foot_x, sole_y = boot_anchor(alpha, use_silhouette_bottom=equipment_overhang == 0)
    offset_x, offset_y = PIVOT[0] - foot_x, PIVOT[1] - sole_y
    left, top, right, bottom = alpha.getbbox()
    if (min(left + offset_x, top + offset_y) < 0 or right + offset_x > GRID
            or bottom + offset_y > PIVOT[1] + equipment_overhang or len(connected_components(alpha)) != 1):
        raise ValueError("A pose clips its cell, drifts at its sole, or has disconnected pixels")
    cel = Image.new("RGBA", (GRID, GRID))
    cel.alpha_composite(scaled, (offset_x, offset_y))
    return cel


def register_sheet(path, version=None):
    with Image.open(path) as raw:
        image = raw.convert("RGBA")
    error = None
    row_counts = {None: (8, 6, 3, 2), 1: (3, 2), 2: (6,), 3: (8,)}[version]
    for count in row_counts:
        for cutoff in (128, 160, 192, 224, 240, 248):
            try:
                poses = split_poses(image, count, cutoff)
                heights = [boot_anchor(sample.getchannel("A"))[1] for sample in poses[0]]
                if max(heights) > 1.27 * min(heights):
                    raise ValueError("The neutral views differ too much in size")
                scale = NATIVE_HEIGHT / median(heights)
                if count == 2:
                    poses.insert(1, poses[0])
                overhang = EQUIPMENT_OVERHANG if count >= 6 else 0
                views = {view: tuple(register_pose(row[index], scale, equipment_overhang=overhang) for row in poses)
                         for index, view in enumerate(VIEWS)}
                return views, {"rows": count, "alpha_cutoff": cutoff, "authoring_scale": scale,
                               "raw_sha256": sha256(path.read_bytes()).hexdigest()}
            except ValueError as exc:
                error = exc
    raise ValueError(f"{path}: {error}")


def read_strip(path, count):
    with Image.open(path) as strip:
        if strip.size != (count * GRID, GRID) or strip.mode != "RGBA":
            raise ValueError(f"{path} must be a registered {count * GRID}×{GRID} RGBA strip")
        return tuple(strip.crop((index * GRID, 0, (index + 1) * GRID, GRID)) for index in range(count))


def native_sources(slug, version):
    return PLAYER / "icon/source" / slug / f"pixel-standard-v{version}"


def validate_v2_poses(profile, view, poses, pose_names=POSE_NAMES[2]):
    if len({pose.tobytes() for pose in poses}) != len(pose_names):
        raise ValueError(f"{profile} {view} has duplicate source poses")
    for name, pose in zip(pose_names, poses, strict=True):
        alpha = pose.getchannel("A")
        bounds = alpha.getbbox()
        if (not bounds or bounds[3] > PIVOT[1] + EQUIPMENT_OVERHANG
                or boot_anchor(alpha, use_silhouette_bottom=False)[1] != PIVOT[1]
                or len(connected_components(alpha)) != 1):
            raise ValueError(f"{profile} {view} {name} has a detached part or drifting sole")


def source_poses(slug, raw_dir, registered_dir, version):
    if raw_dir is not None:
        poses, registration = register_sheet(raw_dir / f"{slug}.png", version)
        return poses, registration, {2: 1, 3: 1, 6: 2, 8: 3}[registration["rows"]]

    if registered_dir is not None:
        version = version or 2
        folder = registered_dir / slug
        registration = {"method": "registered_strips", "rows": len(POSE_NAMES[version])}
    else:
        if version is None:
            version = next(
                (v for v in (3, 2) if all((GAME / native_sources(slug, v) / f"{view}.png").is_file()
                                          for view in VIEWS)), 1)
        folder = GAME / native_sources(slug, version)
        registration = None

    poses = {view: read_strip(folder / f"{view}.png", len(POSE_NAMES[version])) for view in VIEWS}
    return poses, registration, version


def write_png(path, image):
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, optimize=True)
    return path


def fit_battle_pose(pose, factor):
    if factor != 1:
        inverse = 1 / factor
        pose = pose.transform(pose.size, Image.Transform.AFFINE,
                              (inverse, 0, PIVOT[0] * (1 - inverse), 0, inverse, PIVOT[1] * (1 - inverse)),
                              Image.Resampling.NEAREST)
    alpha = pose.getchannel("A")
    color = pose.convert("RGB")
    # Sharpen the interior color breaks; a transparent neighbor isn't a shadow.
    interior = alpha.filter(ImageFilter.MinFilter(3))
    color.paste(color.filter(ImageFilter.UnsharpMask(radius=1, percent=40, threshold=6)), mask=interior)
    # Snap nearby tones on a common ramp while retaining small, rare colors such as irises.
    tone = [min(255, round((v - 12 * max(0, 1 - abs(v - 90) / 90)) / 4) * 4)
            for v in range(256)]
    color = color.point(tone * 3)
    core = alpha
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        core = ImageChops.darker(core, ImageChops.offset(alpha, dx, dy))
    outline = ImageChops.subtract(alpha, core)
    ink = Image.blend(Image.new("RGB", pose.size, (27, 30, 45)), color, .27)
    color.paste(ink, mask=outline)
    color.putalpha(alpha)
    return color


def card(sprite, color, *, deployment=False):
    background = Image.new("RGBA", (64, 64), "#222e44")
    pen = ImageDraw.Draw(background)
    pen.polygon(((0, 2), (30, 7), (63, 41), (63, 0)), fill="#2e4054")
    pen.polygon(((0, 40), (22, 18), (49, 54), (63, 38), (63, 63), (0, 63)), fill="#1b273a")
    pen.line(((43, 11), (51, 8), (63, 21)), fill=color)
    alpha = sprite.getchannel("A")
    top = alpha.getbbox()[1]
    head = alpha.crop((0, top, GRID, top + 22)).getbbox()
    x = (head[0] + head[2]) // 2 - 32
    y = top - 2 if deployment else top - 5
    background.alpha_composite(sprite.crop((x, y, x + 64, y + 64)))
    return background.resize((128, 128), Image.Resampling.NEAREST)


def sword(pen, color, *, dx=0):
    pen.polygon(((9 + dx, 24), (20 + dx, 9), (26 + dx, 5), (24 + dx, 13), (13 + dx, 25)), fill=color)
    pen.line(((7 + dx, 20), (16 + dx, 27)), fill="#fff0cb", width=2)


def skill_icon(skill, color):
    image = Image.new("RGBA", (32, 32), "#182437")
    pen = ImageDraw.Draw(image)
    pen.polygon(((4, 9), (10, 4), (22, 4), (27, 9), (27, 23), (22, 28), (10, 28), (4, 23)),
                fill="#29394d", outline="#60748b")
    light = "#fff0cb"
    if skill.endswith("tempo"):
        for x in (7, 14):
            pen.line(((x, 10), (x + 8, 16), (x, 22)), fill=color, width=3)
        pen.line(((10, 7), (16, 7)), fill=light)
    elif skill.endswith("focus"):
        sword(pen, color)
        pen.line((9, 9, 9, 14), fill=light)
        pen.line((7, 11, 11, 11), fill=light)
    elif skill == "rush-readiness":
        for x, y in ((6, 22), (13, 24)):
            pen.line((x, y + 3, x + 3, y - 1), fill=color, width=2)
            pen.line((x - 1, y - 2, x + 6, y), fill="#e1ae69", width=2)
            pen.polygon(((x + 1, y - 3), (x + 9, y - 15), (x + 10, y - 17),
                         (x + 10, y - 12), (x + 4, y - 2)), fill="#e0edf0")
    elif skill == "sun-wheel":
        pen.ellipse((7, 7, 25, 25), fill=color)
        pen.ellipse((10, 10, 22, 22), fill="#4d3844", outline=light)
        pen.line((16, 10, 16, 22), fill=light, width=2)
        pen.line((10, 16, 22, 16), fill=light, width=2)
    elif skill == "sword-rain":
        for x, y, length in ((10, 9, 11), (23, 7, 12), (17, 11, 16)):
            pen.line((x, y - 3, x, y), fill=light)
            pen.line(((x - 3, y - 1), (x, y + 1), (x + 3, y - 1)), fill=color, width=2)
            pen.polygon(((x - 1, y + 2), (x + 2, y + 2), (x, y + length),
                         (x - 1, y + length - 3)), fill=color)
            pen.line((x, y + 2, x, y + length - 2), fill=light)
    elif skill == "ash-judgment":
        pen.arc((8, 6, 27, 23), 200, 318, fill=light, width=4)
        pen.line(((18, 9), (19, 16), (11, 26)), fill=color, width=2)
        pen.point((23, 19), fill=light)
    elif skill == "flame-twilight":
        pen.polygon(((7, 23), (11, 12), (14, 16), (22, 6), (22, 15), (26, 20), (22, 26), (11, 26)), fill=color)
        pen.polygon(((11, 24), (17, 16), (17, 20), (23, 14), (21, 23), (18, 25)), fill=light)
    elif skill == "dawn-cleave":
        # A rising sun behind the sweep, readable in the small skill slot.
        pen.chord((9, 10, 17, 18), 180, 360, fill=color)
        pen.line((7, 15, 19, 15), fill="#b77947")
        pen.line((13, 6, 13, 8), fill=light)
        pen.line((8, 8, 9, 9), fill=color)
        pen.polygon(((4, 25), (11, 21), (18, 17), (23, 13), (28, 7),
                     (26, 15), (22, 20), (15, 24), (8, 26)), fill="#ad653c")
        pen.polygon(((4, 25), (12, 20), (18, 16), (24, 11), (28, 7),
                     (25, 14), (21, 19), (14, 23)), fill=color)
        pen.line(((6, 24), (14, 21), (20, 17), (26, 11)), fill=light)
    elif skill == "thunder-forms":
        pen.polygon(((8, 13), (13, 8), (16, 9), (19, 7), (22, 9), (25, 8), (25, 18), (17, 25), (9, 21)), fill=color)
        pen.line(((10, 13), (19, 13), (23, 10)), fill=light, width=2)
        pen.line(((10, 18), (16, 17), (20, 19)), fill="#49657a", width=2)
    else:  # Whitehair's rapid slash sequence.
        for x in (-4, 0, 4):
            pen.line(((11 + x, 23), (21 + x, 8)), fill=color if x else light, width=2)
        pen.line(((8, 18), (16, 21), (23, 15)), fill=light)
    return image.resize((128, 128), Image.Resampling.NEAREST)


def skill_asset(stage, profile, skill, color):
    path = stage / "game" / PLAYER / "main" / profile / "skill/icon" / f"{skill}.png"
    return write_png(path, skill_icon(skill, color))


def stage_profile(slug, raw_dir, stage, *, registered_dir=None, version=None):
    profile, name, color, skills, label = GUARDS[slug]
    cels, registration, version = source_poses(slug, raw_dir, registered_dir, version)
    source = native_sources(slug, version)
    pose_order = POSE_NAMES[version]
    attack_order = ATTACK_CELS[version]

    main = PLAYER / "main" / profile
    rig_path = Path("metadata/character/layers") / f"{slug}.json"
    common = {"id": slug, "name": name, "cell_size": [CEL, CEL], "pivot": [2 * x for x in PIVOT],
              "fps": 16, "frames_per_direction": 16, "layer_rig": rig_path.as_posix()}
    idle = dict(common, cycle_ms=1000, animations={})
    attack = dict(common, native_pixel_art=True, native_fine_art=True, action_label=label, hit_frame=HIT,
                  side_facing="right", direction_aliases={"right": "side"}, directional_attack_sheets={})
    rig = {"id": slug, "name": name, "authoring_tool": "tools/build_guard_sprites.py", "method": "whole_cels",
           "native_cell": [GRID, GRID], "native_pivot": list(PIVOT), "pose_order": list(pose_order),
           "cel_order": {"idle": [0] * 16, "attack": list(attack_order)}, "views": {}}
    if registration is not None:
        rig["registration"] = registration
    else:
        installed_rig = ROOT / rig_path
        if installed_rig.is_file():
            previous = json.loads(installed_rig.read_text(encoding="utf-8"))
            if previous.get("pose_order") == list(pose_order) and "registration" in previous:
                rig["registration"] = previous["registration"]

    outputs = []
    for view, poses in cels.items():
        png = source / f"{view}.png"
        if version >= 2:
            validate_v2_poses(profile, view, poses, pose_order)
        strip = Image.new("RGBA", (len(pose_order) * GRID, GRID))
        for index, pose in enumerate(poses):
            strip.paste(pose, (index * GRID, 0))
        registered = write_png(stage / "game" / png, strip)
        outputs.append(registered)
        rig["views"][view] = {"source": png.as_posix(), "sha256": sha256(registered.read_bytes()).hexdigest()}
        if version >= 2:
            poses = tuple(fit_battle_pose(pose, BODY_FITS.get(slug, 1)) for pose in poses)
            validate_v2_poses(profile, view, poses, pose_order)
        motions = (("idle", idle["animations"], (0,) * 16),
                   ("attack", attack["directional_attack_sheets"], attack_order))
        for motion, records, order in motions:
            frames = [(poses[index], {"composite": poses[index]}, ["composite"], None, None) for index in order]
            if version == 1:
                validate_poses(profile, view, motion, frames, poses[0])
            path = main / view / f"{motion}-sheet.png"
            primary = write_png(stage / "game" / path, pack(frames))
            fine = stage / "game/asset/pixel" / path.relative_to("asset").with_name(f"{path.stem}-fine.png")
            fine.parent.mkdir(parents=True, exist_ok=True)
            copy2(primary, fine)
            outputs.extend((primary, fine))
            records[view] = motion_record(path, loop=motion == "idle")

    for deployment, filename in ((False, "shop-portrait.png"), (True, "deployment-square.png")):
        portrait = card(cels["front"][0], color, deployment=deployment)
        outputs.append(write_png(stage / "game" / main / "skill/profile" / filename, portrait))
    for skill in skills:
        if version == 1 or skill == "dawn-cleave" or not (GAME / main / "skill/icon" / f"{skill}.png").is_file():
            outputs.append(skill_asset(stage, profile, skill, color))
    for relative, definition in ((rig_path, rig), (rig_path.parent.parent / "idle" / f"{slug}.json", idle),
                                 (rig_path.parent.parent / "sprites" / f"{slug}.json", attack)):
        path = stage / relative
        save_json(path, definition)
        outputs.append(path)
    return outputs


def preview(stage, slugs, path):
    row_height = GRID + 22
    canvas = Image.new("RGB", (6 * GRID + 16, row_height * len(slugs)), "#24364a")
    pen = ImageDraw.Draw(canvas)
    for row, slug in enumerate(slugs):
        rig = json.loads((stage / "metadata/character/layers" / f"{slug}.json").read_text(encoding="utf-8"))
        pose_order = rig["pose_order"]
        y = row * row_height
        pen.text((8, y + 10), slug, fill="#f3ead6")
        for column, view in enumerate(VIEWS):
            poses = read_strip(stage / "game" / rig["views"][view]["source"], len(pose_order))
            neutral, impact = poses[0], poses[pose_order.index("impact")]
            for index, pose in enumerate((neutral, impact)):
                canvas.paste(pose, (8 + (2 * column + index) * GRID, y + 19), pose)
    canvas.save(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sources = parser.add_mutually_exclusive_group()
    sources.add_argument("--raw-dir", type=Path, help="Directory containing raw turnaround images")
    sources.add_argument("--registered-dir", type=Path, help="Directory containing registered source strips by profile")
    parser.add_argument("--pose-version", type=int, choices=POSE_NAMES, help="Require the specified set of poses")
    parser.add_argument("--work-dir", type=Path, default=WORK, help="Directory for staging, previews, and backups")
    parser.add_argument("--profiles", nargs="+", choices=GUARDS, default=list(GUARDS))
    parser.add_argument("--apply", action="store_true", help="Back up and install the staged assets")
    options = parser.parse_args()
    slugs = tuple(dict.fromkeys(options.profiles))
    work = options.work_dir.resolve()
    stage = work / "staged"
    outputs = [path for slug in slugs for path in stage_profile(slug, options.raw_dir, stage,
               registered_dir=options.registered_dir, version=options.pose_version)]
    if not (GAME / PLAYER / "main/9-whitehair/skill/icon/white-storm.png").is_file():
        outputs.append(skill_asset(stage, "9-whitehair", "white-storm", "#edacbc"))
    preview(stage, slugs, work / "guard-pixel-preview.png")
    if options.apply:
        changed = [path for path in outputs if not (ROOT / path.relative_to(stage)).is_file()
                   or path.read_bytes() != (ROOT / path.relative_to(stage)).read_bytes()]
        install(changed, work)
    else:
        print(f"Staged {len(outputs)} Guard outputs in {stage}")


if __name__ == "__main__":
    main()
