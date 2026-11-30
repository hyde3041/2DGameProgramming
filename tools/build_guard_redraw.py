"""Register the painted Guard poses and rebuild all battle sheets and card artwork.

Use --guides to export native cels for measuring weapon sockets and tracing parts.
The active silhouette adjustments use the registered guard-redraw artwork.
Use --edition to rebuild either earlier set of drawings.
"""

import argparse
import json
import re
from hashlib import sha256
from math import sin, tau
from pathlib import Path

from PIL import Image, ImageChops

from build_arcane_mage import motion_record, save_json
from build_caster_sprites import IDLE_ORDER, idle_breath, register_pose, save_idle_parts, sole_center, unify_palette
from build_defender_sprites import connected_components, install, pack
from build_guard_sprites import GAME, GRID, GUARDS, NATIVE_HEIGHT, PIVOT, PLAYER, ROOT, card, spans, split_poses, write_png
from build_pixel_attack_motion import rooted_pose
from guard_boot_fit import fit_boots


LEGACY = "guard-redraw"
TEXT = "guard-text-redraw"
FIT = "guard-silhouette-fit"
VIEWS = ("front", "side", "back")
POSES = ("idle", "start", "windup", "impact", "follow-through", "settle")
EXTRA_POSES = ("passing", "return-strike")
EXTENDED_ROSTER = ("swordsman", "whitehair", "dawnblade")
ROSTER = {
    "swordsman": ("0-swordsman", "검사", "#93b5d7"),
    "whitehair": ("9-whitehair", "백발 검사", "#edacbc"),
    **{slug: details[:3] for slug, details in GUARDS.items()},
}
ATTACK = (0, 0, 1, 1, 2, 2, 2, 3, 3, 4, 4, 4, 5, 5, 0, 0)
SWORD = (0, 0, 1, 1, 1, 2, 2, 2, 2, 2, 3, 3, 4, 4, 5, 0)
EXTENDED = (0, 0, 1, 1, 2, 2, 6, 3, 3, 7, 7, 4, 4, 5, 5, 0)
DANCE = (0, 0, 1, 1, 2, 2, 2, 6, 6, 6, 3, 4, 7, 7, 5, 0)
# Fractional beats are drawn on the native pixel grid, with the sole row planted.
ATTACK_LEAN = (0, 1, 0, -1, 0, -1, -2, 0, 2, 0, 1, 2, 0, -1, -1, 0)
SWORD_LEAN = (0, 1, 0, -1, -2, 0, -1, -2, -3, -4, 0, 2, 0, 1, 0, 0)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def strip(poses):
    result = Image.new("RGBA", (GRID * len(poses), GRID))
    for index, cel in enumerate(poses):
        result.paste(cel, (GRID * index, 0))
    return result


def addon_poses(views, atlas, cutoff, options):
    """Keep the measured originals and transfer their palette to the additional action cels."""
    with Image.open(atlas) as raw:
        rows = split_poses(raw.convert("RGBA"), 2, cutoff)
    # Use the row with the lowest weapon silhouette to estimate the body size.
    height = options.get("addon_body_height", min(row[0].height for row in rows))
    scale = NATIVE_HEIGHT / height
    colors = sorted({rgb[:3] for frames in views.values() for frame in frames
                     for rgb in frame.get_flattened_data() if rgb[3]})
    palette = Image.new("P", (1, 1))
    palette.putpalette(bytes(c for color in colors + [colors[0]] * (256 - len(colors)) for c in color))
    for i, view in enumerate(VIEWS):
        for row in rows:
            sample = row[i]
            cel = register_pose(sample, scale, sole_center(sample))
            alpha = cel.getchannel("A")
            toned = cel.convert("RGB").quantize(palette=palette, dither=Image.Dither.NONE).convert("RGBA")
            toned.putalpha(alpha)
            cel = Image.new("RGBA", cel.size)
            cel.alpha_composite(toned)
            views[view].append(cel)
    return scale


def split_by_facing(image, count, cutoff):
    """A raised weapon in one column can share a row with another column's boots."""
    alpha = image.getchannel("A").point(lambda n: 255 if n >= cutoff else 0)
    rows = [[] for _ in range(count)]
    for left, right in spans(alpha.getprojection()[0], len(VIEWS)):
        column = alpha.crop((left, 0, right, image.height))
        gaps = [m.span() for m in re.finditer(b"\0{2,}", bytes(column.getprojection()[1]))]
        cuts = [0]
        for i in range(1, count):
            ideal = image.height * i / count
            candidates = [(a, b) for a, b in gaps if abs((a + b) / 2 - ideal) < image.height / count * .28]
            if not candidates:
                raise ValueError("Overlapping poses in the same atlas column")
            a, b = min(candidates, key=lambda pair: abs(sum(pair) / 2 - ideal))
            cuts.append((a + b) // 2)
        cuts.append(image.height)
        for row, (top, bottom) in zip(rows, zip(cuts, cuts[1:]), strict=True):
            mask = column.crop((0, top, column.width, bottom))
            box = mask.getbbox()
            if not box or box[3] - box[1] < image.height / count * .35:
                raise ValueError("Missing whole figure in an atlas column")
            x, y, end_x, end_y = box
            sample = image.crop((left + x, top + y, left + end_x, top + end_y))
            sample.putalpha(mask.crop(box))
            row.append(sample)
    return rows


def fit_contours(frame, edits, allowed=None, *, result=None):
    """Narrow individually traced torso/leg spans while retaining the adjoining occluder."""
    fitted = frame.copy() if result is None else result
    src, dst = frame.load(), fitted.load()
    for y, left, right, trim_left, trim_right in edits:
        start, end = left + trim_left, right - trim_right
        if not (0 <= y < GRID and 0 < left <= start < end <= right < GRID - 1
                and trim_left in (0, 1, 2) and trim_right in (0, 1, 2)):
            raise ValueError(f"Invalid native contour span {y, left, right, trim_left, trim_right}")
        for x in range(left, right + 1):
            if allowed is not None and not allowed.getpixel((x, y)):
                continue
            if start <= x <= end:
                sample = left + round((x - start) * (right - left) / (end - start))
                if src[x, y][3] and src[sample, y][3]:
                    dst[x, y] = src[sample, y]
            elif not src[left - 1 if x < start else right + 1, y][3]:
                dst[x, y] = (0, 0, 0, 0)
    return fitted


def fitted_views(slug):
    source = PLAYER / "icon/source" / slug
    base = source / LEGACY / "registered"
    fit = source / FIT
    legs, torso = (read_json(GAME / fit / filename) for filename in ("legs.json", "torso.json"))
    rig_path = Path("metadata/character/layers") / f"{slug}-{LEGACY}.json"
    rig = read_json(ROOT / rig_path)
    views = {}
    for view in VIEWS:
        with Image.open(GAME / base / f"{view}.png") as sheet:
            atlas = sheet.convert("RGBA")
        parts = rig["views"][view]["visible_idle_parts"]
        with Image.open(GAME / parts["legs"]) as lower, Image.open(GAME / parts["body"]) as upper:
            allowed = ImageChops.lighter(lower.getchannel("A"), upper.getchannel("A"))
        torso_allowed = allowed
        if slug == "ash-reaper":
            # The overlapping waist plates and upper-arm armor occupy separate idle layers.
            for part, path in parts.items():
                if part in {"cloth-hem", "weapon-arm", "free-arm"}:
                    with Image.open(GAME / path) as armor:
                        torso_allowed = ImageChops.lighter(torso_allowed, armor.getchannel("A"))
        cels = []
        count = atlas.width // GRID
        if atlas.size != (GRID * count, GRID) or count != len(legs[view]) or count != len(torso[view]):
            raise ValueError(f"{slug} {view}: contour specifications must match every registered cel")
        for i in range(count):
            cel = atlas.crop((i * GRID, 0, (i + 1) * GRID, GRID))
            fitted = fit_contours(cel, torso[view][i], torso_allowed if i == 0 else None)
            cels.append(fit_contours(cel, legs[view][i], allowed if i == 0 else None, result=fitted))
        views[view] = cels
    return views, {"base_rig": rig_path.as_posix(), "native_cell": [GRID, GRID], "native_pivot": list(PIVOT),
                   "torso_fit": (fit / "torso.json").as_posix(), "leg_fit": (fit / "legs.json").as_posix()}


def registered(slug, edition, added_soles=None):
    if edition == FIT:
        return fitted_views(slug)
    folder = GAME / PLAYER / "icon/source" / slug / edition
    atlas = folder / "pose-atlas.png"
    options_file = folder / "registration.json"
    options = read_json(options_file) if options_file.exists() else {}
    cutoff = options.get("alpha_cutoff", 150)
    poses = POSES + EXTRA_POSES if edition == TEXT and slug in EXTENDED_ROSTER else POSES
    with Image.open(atlas) as source:
        raw = source.convert("RGBA")
        try:
            rows = split_poses(raw, len(poses), cutoff)
        except ValueError:
            if edition != TEXT:
                raise
            rows = split_by_facing(raw, len(poses), cutoff)
    # Height and sole overrides refer to the opaque trimmed source in each cell.
    height = options.get("source_height", rows[0][0].height)
    scale = NATIVE_HEIGHT / height
    views = {}
    for column, view in enumerate(VIEWS):
        cels = []
        transforms = options.get("poses", {}).get(view, {})
        for name, row in zip(poses, rows, strict=True):
            sample = row[column]
            config = transforms.get(name, {})
            sole_x = config["sole_x"] if "sole_x" in config else sole_center(sample)
            pose_scale = scale * config.get("size_correction", 1)
            try:
                cel = register_pose(sample, pose_scale, sole_x, config.get("strokes", ()),
                                    keep_floating=edition == TEXT and slug == "ash-reaper")
            except ValueError as error:
                raise ValueError(f"{slug} {view} {name}: {error}") from error
            cels.append(cel)
        views[view] = cels
    unify_palette(views)
    boot_file = folder / "boots.json"
    if boot_file.is_file():
        boots = read_json(boot_file)
        for view, cels in views.items():
            views[view] = [fit_boots(cel, rows) for cel, rows in zip(cels, boots[view], strict=True)]
            if added_soles is not None:
                added_soles[view] = ImageChops.subtract(views[view][0].getchannel("A"), cels[0].getchannel("A"))
    for view, cels in views.items():
        transforms = options.get("poses", {}).get(view, {})
        for i, (name, cel) in enumerate(zip(poses, cels, strict=True)):
            config = transforms.get(name, {})
            dx, dy = config.get("shift_x", 0), config.get("shift_y", 0)
            if dx or dy:
                shifted = Image.new("RGBA", cel.size)
                left, top, right, bottom = cel.getbbox()
                if min(left + dx, top + dy) <= 0 or max(right + dx, bottom + dy) >= GRID:
                    raise ValueError(f"{slug} {view} {name}: sole correction clips the pose")
                shifted.paste(cel, (dx, dy))
                cels[i] = shifted
                if i == 0 and added_soles is not None and view in added_soles:
                    additions = Image.new("L", cel.size)
                    additions.paste(added_soles[view], (dx, dy))
                    added_soles[view] = additions
    source = {"original_atlas": atlas.relative_to(GAME).as_posix(), "sha256": sha256(atlas.read_bytes()).hexdigest(),
              "native_cell": [GRID, GRID], "native_pivot": list(PIVOT), "scale": scale, "alpha_cutoff": cutoff}
    if boot_file.is_file():
        source["boot_fit"] = boot_file.relative_to(GAME).as_posix()
    extra = folder / "addon-atlas.png"
    if edition == LEGACY and extra.exists():
        source["addon_scale"] = addon_poses(views, extra, cutoff, options)
        source["addon_atlas"] = extra.relative_to(GAME).as_posix()
        source["addon_sha256"] = sha256(extra.read_bytes()).hexdigest()
    return views, source


def guides(slug, views, work):
    folder = work / "model" / slug
    for view, poses in views.items():
        write_png(folder / (view + ".png"), poses[0])
        write_png(folder / (view + "-strip.png"), strip(poses[:6] if work.name == LEGACY else poses))
        if len(poses) > 6:
            write_png(folder / (view + "-extra.png"), strip(poses[6:]))


def nearest_ink(cel, point, limit=8):
    """Anchor a traced edge point to its closest opaque native pixel."""
    x, y = point
    alpha = cel.getchannel("A")
    near = [(xx, yy) for yy in range(max(0, y - limit), min(GRID, y + limit + 1))
            for xx in range(max(0, x - limit), min(GRID, x + limit + 1)) if alpha.getpixel((xx, yy))]
    if not near:
        raise ValueError(f"Socket {point} is outside the painted pose")
    return min(near, key=lambda pt: (pt[0] - x) ** 2 + (pt[1] - y) ** 2)


def attack_frames(view, cels, sockets, order, leans):
    frames, anchors = [], []
    for key, lean in zip(order, leans, strict=True):
        dx = -lean if view == "back" else lean
        frame = rooted_pose(cels[key], dx, 0, PIVOT[1])
        anchors_now = []
        for point in sockets[key]:
            x, y = nearest_ink(cels[key], point)
            weight = min(1, max(0, (PIVOT[1] - 6 - y) / 10))
            anchors_now.append(nearest_ink(frame, (x + round(dx * weight), y)))
        frames.append(frame)
        anchors.append(anchors_now)
    return frames, anchors


def swordsman_cape_idle(neutral, cape):
    """Ripple the free, trailing end of the blue scarf under the breathing shoulders."""
    breathing = idle_breath(neutral)
    left, top, right, bottom = cape.getchannel("A").getbbox()
    frames = []
    for index, breath in enumerate(IDLE_ORDER):
        standing = breathing if breath else neutral
        frame = standing.copy()
        source, dest = standing.load(), frame.load()
        phase = tau * index / len(IDLE_ORDER)
        for y in range(top, min(GRID, bottom + 3)):
            height = min(1, (y - top) / (bottom - top))
            weight = height * min(1, (bottom + 3 - y) / 3)
            delay = 2.5 * height
            wave = sin(phase - delay) - sin(-delay)
            for x in range(left - 4, right):
                freedom = min(1, (right - x) / (right - left))
                dx = round(2.8 * weight * freedom * wave)
                dest[x, y] = source[x - dx, y]
        frames.append(frame)
    return frames


def write_sheet(path, frames, *, floating=False, overhang=0):
    if len(frames) != 16:
        raise ValueError(f"{path} requires sixteen animation frames")
    for i, frame in enumerate(frames):
        bounds = frame.getbbox()
        if (not bounds or not PIVOT[1] <= bounds[3] <= PIVOT[1] + overhang
                or (not floating and len(connected_components(frame.getchannel("A"))) != 1)):
            raise ValueError(f"{path} frame {i} has a drifting foot or detached pixels")
    return write_png(path, pack([(frame,) for frame in frames]))


def stage(slug, views, source, edition, work, added_soles=None):
    profile, name, accent = ROSTER[slug]
    if edition == LEGACY and slug == "chainbreaker":
        name, accent = "쇄도 전사", "#8dcbb5"
    artist = PLAYER / "icon/source" / slug / edition
    model = PLAYER / "icon/source" / slug / (LEGACY if edition == FIT else edition)
    spec = read_json(GAME / model / "sockets.json")
    boundaries = read_json(GAME / model / "idle-parts.json")
    meta = Path("metadata/character")
    stage_root = work / "staged"
    runtime = PLAYER / "main" / profile
    rig_path = meta / "layers" / f"{slug}-{edition}.json"
    idle_id = f"{slug}-{edition}"
    old_attack = read_json(ROOT / meta / "sprites" / f"{slug}.json")
    label = {"chainbreaker": "쌍검 베기", "ash-reaper": "산탄 사격"}.get(slug) if edition == TEXT else None
    if edition in (LEGACY, FIT):
        label = {"chainbreaker": "양손 클로 교차 할퀴기", "ash-reaper": "낫 베기"}.get(slug)
    common = dict(id=slug, name=name, cell_size=[2 * GRID, 2 * GRID], pivot=[2 * p for p in PIVOT],
                  fps=16, frames_per_direction=16, layer_rig=rig_path.as_posix())
    idle = dict(common, cycle_ms=1000, animations={})
    hit = 10 if slug == "swordsman" else 7
    order = {"swordsman": SWORD, "whitehair": EXTENDED, "dawnblade": EXTENDED}.get(slug, ATTACK)
    leans = SWORD_LEAN if slug == "swordsman" else ATTACK_LEAN
    attack = dict(common, action_label=label or old_attack.get("action_label", "베기"), native_pixel_art=True,
                  idle_animation_id=idle_id, side_facing="right", hit_frame=hit,
                  direction_aliases={"right": "side"}, directional_attack_sheets={}, weapon_socket_frames={},
                  release_points={})
    rig = dict(source, id=slug, authoring_tool="tools/build_guard_redraw.py", pose_order=list(POSES),
               frame_order={"idle": IDLE_ORDER, "attack": order}, views={})
    if len(views["front"]) > len(POSES):
        rig["pose_order"].extend(EXTRA_POSES)
    files = []
    for view, cels in views.items():
        sockets = spec[view]
        if len(cels) != len(sockets):
            raise ValueError(f"{slug} {view} has {len(cels)} cels and {len(sockets)} socket pairs")
        if max(order) >= len(cels) or (slug == "swordsman" and max(DANCE) >= len(cels)):
            raise ValueError(f"{slug} requires the two additional poses and their sockets")
        src = artist / "registered" / (view + ".png")
        files.append(write_png(stage_root / "game" / src, strip(cels)))
        polygons = {name: [tuple(p) for p in polygon] for name, polygon in boundaries[view].items()}
        layer_dir = PLAYER / "icon/layers" / slug / view / edition
        parts, layers = save_idle_parts(cels[0], polygons, stage_root, layer_dir,
                                       added_soles=added_soles.get(view) if added_soles else None)
        files.extend(layers)
        rig["views"][view] = {"source": src.as_posix(), "visible_idle_parts": parts}
        poses, sockets_by_frame = attack_frames(view, cels, sockets, order, leans)
        attack["weapon_socket_frames"][view] = sockets_by_frame
        attack["release_points"][view] = [2 * p for p in sockets_by_frame[hit][1]]
        breathing = (cels[0], idle_breath(cels[0]))
        idle_frames = [breathing[i] for i in IDLE_ORDER]
        if slug == "swordsman" and view == "side":
            with Image.open(stage_root / "game" / parts["cape"]) as cape:
                idle_frames = swordsman_cape_idle(cels[0], cape)
            rig["side_idle"] = "foot-planted breathing and a 16-frame scarf ripple"
        for state, frames, target in (("idle", idle_frames, idle["animations"]),
                                      ("attack", poses, attack["directional_attack_sheets"])):
            path = runtime / edition / view / (state + "-sheet.png")
            files.append(write_sheet(stage_root / "game" / path, frames,
                                     floating=edition == TEXT and slug == "ash-reaper",
                                     overhang=2 if edition == TEXT else 0))
            target[view] = motion_record(path, loop=state == "idle")
        if slug == "swordsman":
            extra, dance_anchors = attack_frames(view, cels, sockets, DANCE, leans)
            path = runtime / edition / view / "attack-motion-sheet-sword-dance.png"
            files.append(write_sheet(stage_root / "game" / path, extra))
            attack["weapon_socket_frames"]["sword_dance_" + view] = dance_anchors
            attack.setdefault("sword_dance_sheets", {})[view] = path.as_posix()
            rig["frame_order"]["sword_dance"] = DANCE
    cards = {"deployment-square.png": card(views["front"][0], accent, deployment=True)}
    if edition != FIT:
        with Image.open(GAME / model / "portrait-original.png") as original:
            cards["shop-portrait.png"] = original.convert("RGB").resize((128, 128), Image.Resampling.LANCZOS)
    for filename, artwork in cards.items():
        portrait = runtime / "skill/profile" / filename
        files.append(write_png(stage_root / "game" / portrait, artwork))
        override = Path("asset/pixel") / portrait.relative_to("asset")
        if (GAME / override).exists():
            files.append(write_png(stage_root / "game" / override, artwork))
    for path, data in ((rig_path, rig), (meta / "idle" / f"{idle_id}.json", idle),
                       (meta / "sprites" / f"{slug}.json", attack)):
        save_json(stage_root / path, data)
        files.append(stage_root / path)
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=ROSTER, action="append", help="only build this character (repeatable)")
    parser.add_argument("--edition", choices=(FIT, TEXT, LEGACY), default=FIT)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--guides", action="store_true", help="export native-size tracing guides")
    mode.add_argument("--apply", action="store_true", help="back up edited originals and install the new assets")
    args = parser.parse_args()
    work = ROOT / ".build" / args.edition
    outputs = []
    for slug in args.profile or ROSTER:
        added_soles = {}
        views, source = registered(slug, args.edition, added_soles)
        if args.guides:
            guides(slug, views, work)
        else:
            outputs.extend(stage(slug, views, source, args.edition, work, added_soles))
    if args.apply:
        changed = []
        for path in outputs:
            target = ROOT / path.relative_to(work / "staged")
            if not target.is_file() or target.read_bytes() != path.read_bytes():
                changed.append(path)
        install(changed, work)
    elif not args.guides:
        print(f"Staged {len(outputs)} files in {work / 'staged'}")


if __name__ == "__main__":
    main()
