"""Compile original defender turnarounds into layered 16-frame battle atlases.

`--prepare` publishes registration grids for measuring the source contours.
Use `--reference --profiles ...` for wardrobe-source staging and promotion.
Use `--side-profile --profiles ...` for an independent right-facing source.
Use `--side-sd --profiles ...` for drawn SD side art and weapon-specific attacks.
Use `--side-redraw --profiles ...` to stage and install connected side poses only.
Use `--unified-sd --profiles ...` for the SD turnarounds and current side redraws.
The default reproducibly stages the artwork named by each active layer rig.
`--apply` installs the staged art and backs up any overwritten files first.
"""

import argparse
import hashlib
import json
from dataclasses import dataclass
from datetime import datetime
from math import atan2, copysign, cos, pi, radians, sin
from pathlib import Path
from shutil import copy2

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from build_arcane_mage import ROOT, VIEWS, motion_record, save_json
from build_arcane_mage_turnaround import (
    CEL, GRID, PIXEL, PIVOT, mask, merge, register_silhouette, register_turnaround, transform, translate, with_alpha,
)
from build_reprisal_full_attack import CEL_ORDER, full_attack_strips, read_full_attack, read_registered_cels
from draw_reprisal_attack import draw_reprisal_swing


WORK = ROOT / ".build/defender-sprites"
REFERENCE_WORK = ROOT / ".build/defender-reference-art"
SIDE_WORK = ROOT / ".build/defender-side-profile"
SIDE_SD_WORK = ROOT / ".build/defender-side-sd-redraw"
SIDE_REDRAW_WORK = ROOT / ".build/defender-side-redraw-v2"
UNIFIED_SD_WORK = ROOT / ".build/defender-unified-sd"
UNIFIED_SD_SOURCE = "turnaround-unified-sd.png"
REPRISAL_ACTIVE_REVISION = "-v3"
UNIFIED_SD_REVISIONS = {
    UNIFIED_SD_SOURCE: "",
    "turnaround-unified-sd-v2.png": "-v2",
    "turnaround-unified-sd-v3.png": "-v3",
}
GAME = ROOT / "game"
PLAYER = Path("asset/character/player")
SOURCE = PLAYER / "icon/source"
HIT = 7
SIDE_REDRAW_ART = "side-redraw-v2.png"
SIDE_REDRAW_IDLE = (0,) * 16
# A whole idle pose, gather, high guard, contact, follow-through, and settle.
SIDE_REDRAW_ATTACK = (0, 0, 1, 1, 1, 2, 2, 3, 4, 4, 4, 5, 5, 0, 0, 0)
INK = (19, 28, 44, 255)
WIND = (0, .16, .40, .65, .89, 1, .33, 0, 0, 0, 0, 0, 0, 0, 0, 0)
HIT_MOTION = (0, 0, 0, 0, 0, 0, .36, 1, .88, .70, .49, .31, .18, .07, 0, 0)
ROLES = {
    "field-medic": (11, "야전 방패병", 9, 4),
    "bastion": (12, "철벽 수문장", 12, 6),
    "ember-bulwark": (13, "잿불 파수꾼", 13, 5),
    "gravity-warden": (14, "중력 수호자", 11, 5),
    "stone-shell": (15, "현무 방벽", 9, 6),
    "reprisal-guard": (16, "천둥 방패기사", 14, 4),
    "rune-bastion": (17, "결계 대장", 11, 5),
}
ORNATE_TURNAROUNDS = {"gravity-warden", "stone-shell", "reprisal-guard", "rune-bastion"}
REFERENCE_COLUMNS = {"field-medic": (0, 1, 3), "bastion": (0, 1, 3)}
WEAPON_SWINGS = {
    # Label, side reach, side impact height, side tip angle, anticipation angle.
    "ember-bulwark": ("화로 곤봉 휘두르기", 10, 2, 27, 23),
    "gravity-warden": ("갈고리 지팡이 휘두르기", 12, -3, -8, 16),
    "stone-shell": ("채석 망치 내려치기", 9, 4, 31, 24),
    "reprisal-guard": ("군도 베기", 14, -2, -11, 12),
    "rune-bastion": ("의식검 베기", 11, 1, -20, 20),
}
# Frame, body offset, gripping hand offset, and weapon-tip bearing in screen coordinates.
# None keeps the original bearing of the held equipment. Frames 0 and 15 restore neutral.
WEAPON_ATTACKS = {
    "ember-bulwark": (
        (0, (0, 0), (0, 0), None), (2, (-1, 0), (-3, -7), -25),
        (4, (-2, -1), (-5, -18), -84), (5, (-3, -1), (-5, -23), -108),
        (6, (0, -1), (2, -15), -40), (7, (3, 0), (12, 0), 29),
        (9, (2, 1), (8, 4), 61), (11, (1, 0), (4, 1), 39),
        (15, (0, 0), (0, 0), None),
    ),
    "gravity-warden": (
        (0, (0, 0), (0, 0), None), (3, (-2, 0), (-4, -3), -76),
        (5, (-2, -1), (-3, -6), -49), (6, (1, -1), (6, -8), -23),
        (7, (3, -1), (16, -9), -7), (8, (3, -1), (15, -9), -11),
        (10, (-2, 0), (-5, -5), -57), (11, (-3, 0), (-6, -4), -70),
        (13, (-1, 0), (-2, -1), -76), (15, (0, 0), (0, 0), None),
    ),
    "stone-shell": (
        (0, (0, 0), (0, 0), None), (2, (-1, 0), (-3, -9), -23),
        (4, (-2, -1), (-5, -28), -85), (5, (-2, -2), (-4, -32), -106),
        (6, (0, -1), (3, -19), -45), (7, (3, 2), (10, 4), 53),
        (9, (2, 2), (8, 6), 63), (11, (1, 1), (4, 4), 45),
        (15, (0, 0), (0, 0), None),
    ),
    "reprisal-guard": (
        (0, (0, 0), (0, 0), None), (3, (-1, 1), (-3, 1), 74),
        (5, (-3, 1), (-7, 1), 128), (6, (-1, 0), (-2, -1), 53),
        (7, (4, -1), (13, -5), -12), (8, (3, 0), (11, -4), 9),
        (10, (1, 0), (3, -1), 39), (12, (0, 0), (0, 0), None),
        (15, (0, 0), (0, 0), None),
    ),
    "rune-bastion": (
        (0, (0, 0), (0, 0), None), (2, (0, 0), (-2, -4), -54),
        (4, (-1, -1), (-4, -8), -83), (5, (-1, -1), (-5, -7), -75),
        (6, (1, -1), (4, -5), -22), (7, (3, -1), (16, -4), -5),
        (9, (3, -1), (14, -4), -5), (11, (1, 0), (7, -3), -11),
        (13, (0, 0), (2, -2), -39), (15, (0, 0), (0, 0), None),
    ),
}
REPRISAL_REDRAW_ATTACK = (
    (0, (0, 0), (0, 0), None), (2, (-2, 1), (1, -1), 46),
    (3, (-3, 1), (6, -6), 0), (4, (-4, 0), (11, -13), -43),
    (5, (-4, -2), (12, -23), -67), (6, (0, -2), (15, -16), -28),
    (7, (5, 1), (17, -2), 31), (8, (5, 2), (15, 5), 58),
    (9, (4, 2), (9, 6), 72), (10, (2, 1), (5, 3), 63),
    (12, (0, 0), (0, 0), None), (15, (0, 0), (0, 0), None),
)
REPRISAL_REDRAW_LEAN = (0, -1, -2, -3, -5, -6, 1, 6, 8, 6, 4, 2, 0, 0, 0, 0)
# Each view has its own wrist path and blade bearing in native screen coordinates.
REPRISAL_SABER_ATTACKS = {
    "front": (
        (0, (0, 0), (0, 0), None), (2, (0, 0), (-1, -2), 19),
        (5, (0, -1), (-2, -10), -55), (6, (0, -1), (3, -8), -21),
        (7, (0, 0), (8, -5), 18), (8, (1, 0), (8, -2), 36),
        (10, (0, 0), (4, 0), 45), (13, (0, 0), (0, 0), None),
        (15, (0, 0), (0, 0), None),
    ),
    "back": (
        (0, (0, 0), (0, 0), None), (2, (0, 0), (1, -2), 162),
        (5, (0, -1), (1, -9), 235), (6, (0, -1), (-2, -8), 218),
        (7, (0, 0), (-4, -6), 199), (8, (-1, 0), (-5, -3), 180),
        (10, (0, 0), (-2, -1), 152), (13, (0, 0), (0, 0), None),
        (15, (0, 0), (0, 0), None),
    ),
    "side": (
        (0, (0, 0), (0, 0), None), (2, (0, 0), (-2, -2), 13),
        (5, (-1, -1), (-4, -10), -60), (6, (0, -1), (2, -8), -25),
        (7, (1, 0), (9, -4), 18), (8, (1, 0), (9, -2), 33),
        (10, (0, 0), (5, 0), 44), (13, (0, 0), (0, 0), None),
        (15, (0, 0), (0, 0), None),
    ),
}
# The idle trace groups the end of this cheek lock with the immobile sleeve.
REPRISAL_CHEEK_LOCK = {
    "front": [(86, 104), (88, 104), (88, 112), (87, 113), (86, 113), (85, 110), (85, 108)],
    "side": [(82, 104), (85, 104), (86, 106), (86, 110), (85, 111), (84, 112),
             (82, 113), (81, 112), (81, 110), (82, 108)],
}
STONE_SIDE_WINDUP = {4: ((6, -32), -67), 5: ((10, -50), -89), 6: ((17, -29), -45)}
EMBER_UNIFIED_WINDUP = {4: ((11, -23), -57), 5: ((18, -31), -75), 6: ((11, -16), -37)}
# The crook stays upright when it travels away from camera. Its long front and
# rear coats also need a steadier stance than the same attack in profile.
GRAVITY_DEPTH = {
    "front": {5: ((-1, 0), 0), 6: ((0, -1), 0), 7: ((0, 0), 0),
              8: ((0, 0), 0), 11: ((-1, 0), 0)},
    "back": {6: ((-1, 0), -4), 7: ((0, -1), -26),
             8: ((0, -1), -26), 9: ((0, -1), -2)},
}
WEAPON_ATTACK_LABELS = {"gravity-warden": "갈고리 걸어 당기기", "rune-bastion": "의식검 찌르기"}


@dataclass(frozen=True)
class ArtSource:
    image: Path
    guide: Path
    guide_asset: Path
    layer_prefix: str = ""
    view_columns: tuple[int, ...] | None = None


def live_rig(slug):
    path = ROOT / "metadata/character/layers" / f"{slug}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def source_path(slug, candidate=False):
    if not candidate and (rig := live_rig(slug)):
        return GAME / rig["source"]
    name = "turnaround-v2.png" if candidate or slug in ORNATE_TURNAROUNDS else "turnaround.png"
    return GAME / SOURCE / slug / name


def guide_path(slug):
    if rig := live_rig(slug):
        return GAME / rig["guides"]
    authored = WORK / "guides" / f"{slug}.json"
    return authored if authored.is_file() else GAME / SOURCE / slug / "rig-guides.json"


def art_source(slug, *, reference=False, candidate=False, unified_sd=False):
    if unified_sd:
        source = SOURCE / slug
        revision = REPRISAL_ACTIVE_REVISION if slug == "reprisal-guard" else ""
        source_name = f"turnaround-unified-sd{revision}.png"
        guide_asset = source / f"rig-guides-unified-sd{revision}.json"
        scratch = UNIFIED_SD_WORK / "guides" / f"{slug}{revision}.json"
        trace = scratch if scratch.is_file() else GAME / guide_asset
        return ArtSource(GAME / source / source_name, trace, guide_asset, f"unified-sd{revision}-")
    if reference:
        source = SOURCE / slug
        guide_asset = source / "rig-guides-reference.json"
        authored = REFERENCE_WORK / "guides" / f"{slug}.json"
        trace = authored if authored.is_file() else GAME / guide_asset
        return ArtSource(GAME / source / "turnaround-reference.png", trace, guide_asset, "reference-",
                         REFERENCE_COLUMNS.get(slug))
    image, trace = source_path(slug, candidate), guide_path(slug)
    installed = live_rig(slug)
    guide_asset = (Path(installed["guides"]) if installed else SOURCE / slug / "rig-guides.json")
    prefix = "reference-" if image.name == "turnaround-reference.png" else ""
    if image.name in UNIFIED_SD_REVISIONS:
        prefix = f"unified-sd{UNIFIED_SD_REVISIONS[image.name]}-"
    columns = installed.get("source_columns") if installed else None
    return ArtSource(image, trace, guide_asset, prefix, tuple(columns) if columns else None)


def side_art_source(slug, replacement=False, *, redrawn=False):
    if replacement:
        source = SOURCE / slug
        stem = "side-profile-sd" if redrawn else "side-profile"
        guide = source / f"{stem}-guide.json"
        scratch = (SIDE_SD_WORK if redrawn else SIDE_WORK) / "guides" / f"{slug}.json"
        return ArtSource(GAME / source / f"{stem}.png", scratch if scratch.is_file() else GAME / guide,
                         guide, "profile-sd-" if redrawn else "profile-")
    rig = live_rig(slug)
    saved = rig.get("side_profile") if rig else None
    if saved:
        guide = Path(saved["guides"])
        image = GAME / saved["source"]
        return ArtSource(image, GAME / guide, guide, "profile-sd-" if image.name == "side-profile-sd.png" else "profile-")
    return None


def register_side_profile(path):
    with Image.open(path) as raw:
        image = raw.convert("RGBA")
    alpha = image.getchannel("A").point(lambda value: 255 if value >= 128 else 0)
    bounds = alpha.getbbox()
    if not bounds or bounds == (0, 0, image.width, image.height):
        raise ValueError(f"Expected one isolated transparent side profile: {path}")
    return register_silhouette(image.crop(bounds))


def registration_grid(slug, poses, work, candidate=False):
    directory = work / ("registered-candidate" if candidate else "registered") / slug
    directory.mkdir(parents=True, exist_ok=True)
    grid = Image.new("RGB", (400 * len(poses), 455), "#344856")
    pen = ImageDraw.Draw(grid)
    for index, (view, pose) in enumerate(poses.items()):
        pose.save(directory / f"{view}.png")
        enlarged = pose.crop((25, 48, 125, 148)).resize((400, 400), PIXEL)
        x_origin = index * 400
        grid.paste(enlarged, (x_origin, 37), enlarged)
        pen.text((x_origin + 6, 7), f"{slug} {view}", fill="#f0e1c7")
        for x in range(30, 125, 5):
            left = x_origin + (x - 25) * 4
            pen.text((left, 22), str(x), fill="#ddcdbf")
            pen.line((left, 37, left, 436), fill="#687e85")
        for y in range(50, 148, 5):
            top = 37 + (y - 48) * 4
            pen.text((x_origin + 3, top), str(y), fill="#ddcdbf")
            pen.line((x_origin + 19, top, x_origin + 398, top), fill="#687e85")
    grid.save(directory / "contours.png")


def traced_parts(pose, guide):
    remaining = pose.getchannel("A")
    parts = {}
    for name, polygons in guide["cuts"].items():
        alpha = ImageChops.multiply(remaining, mask(polygons))
        if alpha.getbbox():
            parts[name] = with_alpha(pose, alpha)
            remaining = ImageChops.subtract(remaining, alpha)
    parts["torso"] = with_alpha(pose, remaining)
    held = "weapon" if "tip" in guide else "shield"
    for name in (held, "head", "boots", "torso"):
        if name not in parts or not parts[name].getbbox():
            raise ValueError(f"Missing measured defender part: {name}")
    preserve_shield_angle = guide.get("preserve_shield_angle", False)
    if preserve_shield_angle or held == "weapon":
        isolate_equipment(pose, parts, held)
    assign_equipment_rim(pose, parts, held, neighborhood=3 if preserve_shield_angle or held == "weapon" else 5)
    if merge(parts, parts).tobytes() != with_alpha(pose, pose.getchannel("A")).tobytes():
        raise ValueError("Measured contours changed the source's neutral appearance")
    return parts


def fit_sd_proportions(parts, guide, crown):
    """Register the head and body proportions once, before building the motion."""
    fit = guide["sd_proportions"]
    center, chin = fit["chin"]
    sole = PIVOT[1]
    source_rows = [crown, chin, sole]
    target_rows = [fit.get("target_crown", crown), fit.get("target_chin", chin + fit.get("chin_drop", 0)), sole]
    if "skull_crown" in fit:
        source_crown, target_crown = fit["skull_crown"]
        source_rows.insert(1, source_crown)
        target_rows.insert(1, target_crown)
    if "face_line" in fit:
        source_face, target_face = fit["face_line"]
        chin_index = source_rows.index(chin)
        source_rows.insert(chin_index, source_face)
        target_rows.insert(chin_index, target_face)
    if "target_shoulder" in fit:
        source_rows.insert(-1, guide["shoulder"][1])
        target_rows.insert(-1, fit["target_shoulder"])
    head_width = fit["head_width_scale"]
    body_width = fit.get("body_width_scale", 1)
    skull_width = fit.get("skull_width")
    x_splits = (0, *skull_width["span"], GRID) if skull_width else (0, GRID)

    for rows in (source_rows, target_rows):
        if any(first >= last for first, last in zip(rows, rows[1:])):
            raise ValueError(f"SD registration rows must increase from crown to sole: {rows}")

    def project_row(row, origins, destinations):
        for index in range(len(origins) - 1):
            first, last = origins[index:index + 2]
            if row <= last or index == len(origins) - 2:
                start, end = destinations[index:index + 2]
                return start + (row - first) * (end - start) / (last - first)

    def head_fraction(row):
        # Blend the head fit into the body's foot-centered fit at the collar.
        return min(1, max(0, (chin - row) / 6))

    def horizontal_fit(row):
        taper = head_fraction(row)
        scale = body_width + taper * (head_width - body_width)
        offset = taper * center * (1 - head_width) + (1 - taper) * PIVOT[0] * (1 - body_width)
        return scale, offset

    def row_edges(row):
        scale, offset = horizontal_fit(row)
        return -offset / scale, (GRID - offset) / scale

    def project_x(x, row):
        scale, offset = horizontal_fit(row)
        if skull_width:
            left, right = skull_width["span"]
            # Expand between the temples. Hair farther out keeps its own width.
            inside = (min(right, max(left, x)) - left) / (right - left) - .5
            offset += head_fraction(row) * skull_width["extra_pixels"] * inside
        return x * scale + offset

    def source_interval(start, end, projected, index):
        first, last = x_splits[index:index + 2]
        left, right = projected[index:index + 2]
        scale = (last - first) / (right - left)
        return first + (start - left) * scale, first + (end - left) * scale

    mesh = []
    for row in range(GRID):
        top = project_row(row, target_rows, source_rows)
        bottom = project_row(row + 1, target_rows, source_rows)
        if skull_width:
            upper = [project_x(x, top) for x in x_splits]
            lower = [project_x(x, bottom) for x in x_splits]
            boundaries = (0, *(round((a + b) / 2) for a, b in zip(upper[1:-1], lower[1:-1])), GRID)
            for index, (start, end) in enumerate(zip(boundaries, boundaries[1:])):
                left_top, right_top = source_interval(start, end, upper, index)
                left_bottom, right_bottom = source_interval(start, end, lower, index)
                mesh.append(((start, row, end, row + 1), (left_top, top, left_bottom, bottom,
                                                         right_bottom, bottom, right_top, top)))
            continue
        left_top, right_top = row_edges(top)
        left_bottom, right_bottom = row_edges(bottom)
        mesh.append(((0, row, GRID, row + 1), (left_top, top, left_bottom, bottom,
                                               right_bottom, bottom, right_top, top)))
    fitted = {name: image.transform(image.size, Image.Transform.MESH, mesh, PIXEL)
              for name, image in parts.items()}

    def remap(point):
        x, y = point
        return [round(project_x(x, y)), round(project_row(y, source_rows, target_rows))]

    updated = {
        **guide,
        **{key: remap(guide[key]) for key in ("shoulder", "sleeve_sample", "repair_sample") if key in guide},
    }
    updated["repair"] = [[remap(point) for point in polygon] for polygon in guide.get("repair", ())]
    grip = guide["grip"]
    new_grip = remap(grip)
    # Keep held equipment and the glove together, with room above the sole row.
    held = "weapon" if "tip" in guide else "shield"
    shift_x = new_grip[0] - grip[0]
    shift_y = min(new_grip[1] - grip[1], sole - parts[held].getbbox()[3])
    for name in (held, "hand"):
        if name in parts:
            fitted[name] = translate(parts[name], (shift_x, shift_y))
    for key in ("grip", "tip"):
        if key in guide:
            x, y = guide[key]
            updated[key] = [x + shift_x, y + shift_y]
    return fitted, updated


def connected_components(alpha):
    x0, y0, x1, y1 = alpha.getbbox()
    pixels = {(x, y) for y in range(y0, y1) for x in range(x0, x1) if alpha.getpixel((x, y))}
    components = []
    while pixels:
        work, component = [pixels.pop()], []
        while work:
            x, y = work.pop()
            component.append((x, y))
            for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0), (-1, -1), (1, -1), (-1, 1), (1, 1)):
                neighbor = x + dx, y + dy
                if neighbor in pixels:
                    pixels.remove(neighbor)
                    work.append(neighbor)
        components.append(component)
    return sorted(components, key=len, reverse=True)


def isolate_equipment(pose, parts, held):
    """Assign painting outside the main equipment outline back to the armor."""
    alpha = parts[held].getchannel("A")
    group = [name for name in (held, f"{held}-arm", "hand") if name in parts]
    support = merge(parts, group).getchannel("A") if held == "weapon" else alpha
    fragments = connected_components(support)[1:]
    if not fragments:
        return
    restored = Image.new("L", (GRID, GRID))
    pen = ImageDraw.Draw(restored)
    for region in fragments:
        pen.point(region, fill=255)
    restored = ImageChops.multiply(restored, alpha)
    parts["torso"].alpha_composite(with_alpha(pose, restored))
    parts[held] = with_alpha(pose, ImageChops.subtract(alpha, restored))


def assign_equipment_rim(pose, parts, held, neighborhood):
    """Keep equipment segments at traced diagonal boundaries with their owner."""
    gear = (held, f"{held}-arm", "hand")
    stationary = [name for name in parts if name not in gear]
    static_alpha = merge(parts, stationary).getchannel("A")
    nearby = parts[held].getchannel("A").filter(ImageFilter.MaxFilter(neighborhood))
    mask = Image.new("L", (GRID, GRID))
    pen = ImageDraw.Draw(mask)
    for group in connected_components(static_alpha)[1:]:
        if len(group) <= 40 and any(nearby.getpixel(point) for point in group):
            pen.point(group, fill=255)
    if mask.getbbox():
        parts[held].alpha_composite(with_alpha(pose, mask))
        for name in stationary:
            parts[name] = with_alpha(pose, ImageChops.subtract(parts[name].getchannel("A"), mask))


def boot_socket(boots):
    """Provide two hidden pixels of leather behind the moving lower coat."""
    canvas = Image.new("RGBA", (GRID, GRID))
    alpha = boots.getchannel("A")
    pen = ImageDraw.Draw(canvas)
    for section in connected_components(alpha):
        if max(y for _, y in section) < PIVOT[1] - 4 or len(section) < 32:
            continue
        top_by_x = {}
        for x, y in section:
            top_by_x[x] = min(y, top_by_x.get(x, GRID))
        for x, y in top_by_x.items():
            if x - 1 in top_by_x and x + 1 in top_by_x:
                pen.line((x, y - 2, x, y), fill=boots.getpixel((x, y)), width=1)
    return canvas


def opaque_color(pose, location):
    point = tuple(location)
    pixel = pose.getpixel(point)
    if pixel[-1]:
        return pixel
    return (53, 62, 76, 255)


def linked_arm(shoulder, grip, view, tone):
    canvas = Image.new("RGBA", (GRID, GRID))
    pen = ImageDraw.Draw(canvas)
    # The end of the supported sleeve meets the hand at the equipment handle.
    elbow = ((shoulder[0] + grip[0]) // 2,
             (shoulder[1] + grip[1]) // 2 + (4 if view != "back" else 3))
    pen.line((shoulder, elbow, grip), INK, width=7, joint="curve")
    pen.line((shoulder, elbow, grip), tone, width=5, joint="curve")
    x, y = grip
    pen.ellipse((x - 2, y - 2, x + 2, y + 2), fill=tone, outline=INK)
    return canvas


def gear_order(parts, view, attacking):
    head = ("back-hair", "head", "face")
    body = ("boot-socket", "boots", "repair", "cloak", "torso", "opposite-arm")
    held = "weapon" if "weapon" in parts else "shield"
    equipment = ("arm-underlay", f"{held}-arm", held, "hand")
    roles = (*equipment, *body, *head) if attacking and view == "back" else (*body, *equipment, *head)
    return [name for name in roles if name in parts]


def weapon_pose(view, guide, style, windup, strike):
    _, reach, height, tip_degrees, pullback = style
    grip = guide["grip"]
    tip = guide["tip"]
    initial = atan2(tip[1] - grip[1], tip[0] - grip[0])
    sign = 1 if grip[0] >= guide["shoulder"][0] else -1
    if view == "side":
        stance = (round(3 * strike - windup), -round(strike))
        offset = (round(reach * strike - 4 * windup), round(height * strike - 4 * windup))
        target = radians(tip_degrees)
    else:
        rear = view == "back"
        direction = -1 if rear else 1
        stance = (0, direction * round(strike))
        offset = (sign * round(.54 * reach * strike - 2 * windup), direction * round(6 * strike - 3 * windup))
        target = atan2(.62 * direction, sign)
    turn = (initial - target + pi) % (2 * pi) - pi
    turn = max(-radians(104), min(radians(104), turn))
    angle = turn * strike - copysign(radians(pullback), turn) * windup
    return stance, offset, angle


def authored_weapon_pose(view, guide, track, index, *, screen_space=False):
    grip, tip = guide["grip"], guide["tip"]
    initial_angle = atan2(tip[1] - grip[1], tip[0] - grip[0])
    hand_side = 1 if grip[0] >= guide["shoulder"][0] else -1
    depth = -1 if view == "back" else 1

    def bearing(degrees):
        if degrees is None:
            return initial_angle
        angle = radians(degrees)
        if view == "side" or screen_space:
            return angle
        x, y = cos(angle), sin(angle)
        return atan2(y + depth * .48 * max(0, x), hand_side * .66 * x)

    for first, second in zip(track, track[1:]):
        if index <= second[0]:
            start, body0, grip0, bearing0 = first
            end, body1, grip1, bearing1 = second
            phase = (index - start) / (end - start)
            bx, by = (a + (b - a) * phase for a, b in zip(body0, body1))
            hx, hy = (a + (b - a) * phase for a, b in zip(grip0, grip1))
            start_angle = bearing(bearing0)
            turn = (bearing(bearing1) - start_angle + pi) % (2 * pi) - pi
            turn = (initial_angle - start_angle - turn * phase + pi) % (2 * pi) - pi
            if view == "side" or screen_space:
                return (round(bx), round(by)), (round(hx), round(hy)), turn
            return ((round(.54 * hand_side * bx), round(by + depth * .18 * max(0, bx))),
                    (round(.61 * hand_side * hx), round(.82 * hy + depth * .44 * max(0, hx))), turn)
    return (0, 0), (0, 0), 0


def place_equipment(image, origin, destination, angle, *, fine_rotation=False):
    if not fine_rotation or not angle:
        return transform(image, origin, destination, angle)
    # Integer upsampling protects thin connected blade pixels during rigid rotation.
    scaled = image.resize((GRID * 2, GRID * 2), PIXEL)
    rotated = scaled.rotate(angle * 180 / pi, PIXEL, center=tuple(2 * value for value in origin))
    result = rotated.resize((GRID, GRID), Image.Resampling.BOX)
    result.putalpha(result.getchannel("A").point(lambda value: 255 if value >= 96 else 0))
    return translate(result, (destination[0] - origin[0], destination[1] - origin[1]))


def motion_pose(view, source, original, guide, role, attack, index, weapon_style=None, authored_track=None,
                depth_adjustment=None, body_lean=0):
    wind = WIND[index] if attack else 0
    shove = HIT_MOTION[index] if attack else 0
    grip = tuple(guide["grip"])
    shoulder = tuple(guide["shoulder"])
    authored = authored_weapon_pose(view, guide, authored_track, index) if authored_track and attack else None
    active = (authored[0] != (0, 0) or authored[1] != (0, 0) or abs(authored[2]) > 1e-9) if authored else wind or shove
    if not active:
        lift = -1 if not attack and 5 <= index <= 11 else 0
        parts = {name: translate(part, (0, lift)) if name != "boots" else part for name, part in original.items()}
        if lift:
            parts["boot-socket"] = guide["boot_socket"]
        order = gear_order(parts, view, False)
        return merge(parts, order), parts, order, shoulder, grip

    _, _, side_step, forward = role
    sign = 1 if grip[0] >= shoulder[0] else -1
    if authored:
        sway, offset, angle = authored
        if depth_adjustment:
            sway, rotation = depth_adjustment
            angle += radians(rotation)
        if sway[1] > 0:
            body_bottom = max(part.getbbox()[3] for name, part in original.items()
                              if name not in {"boots", "weapon", "weapon-arm", "hand"} and part.getbbox())
            sway = sway[0], min(sway[1], PIVOT[1] - body_bottom)
    elif weapon_style is not None:
        sway, offset, angle = weapon_pose(view, guide, weapon_style, wind, shove)
    elif view == "side":
        sway = (round(3 * shove - wind), -round(shove))
        offset = (round(side_step * shove - 3 * wind), -round(4 * shove + 2 * wind))
        angle = radians(4 * shove - 3 * wind)
    elif view == "back":
        sway = (0, -round(2 * shove))
        offset = (sign * round(4 * shove - wind), round(2 * wind - forward * shove))
        angle = radians(sign * (-4 * shove + 2 * wind))
    else:
        sway = (0, round(shove))
        offset = (sign * round(5 * shove - 2 * wind), round(forward * shove - 3 * wind))
        angle = radians(sign * (-5 * shove + 3 * wind))
    if guide.get("preserve_shield_angle"):
        angle = 0

    move_to = (grip[0] + offset[0], grip[1] + offset[1])
    held = "weapon" if weapon_style else "shield"
    equipment_names = [name for name in (held, f"{held}-arm", "hand") if name in original]
    equipment = {name: place_equipment(original[name], grip, move_to,
                                       angle * .55 if authored and name == "weapon-arm" else angle,
                                       fine_rotation=bool(weapon_style))
                 for name in equipment_names}
    overshoot = max(0, max(part.getbbox()[3] for part in equipment.values() if part.getbbox()) - PIVOT[1])
    if overshoot:
        move_to = (move_to[0], move_to[1] - overshoot)
        equipment = {name: translate(part, (0, -overshoot)) for name, part in equipment.items()}
    lean = radians(-body_lean * (1 if view == "side" else sign))
    waist = (PIVOT[0], PIVOT[1] - 15)
    body = {name: part for name, part in original.items() if name not in equipment_names and name != "boots"}
    if lean:
        body = {name: transform(part, waist, waist, lean) for name, part in body.items()}
        lowest = max(part.getbbox()[3] for part in body.values() if part.getbbox())
        sway = sway[0], min(sway[1], PIVOT[1] - lowest)
        x, y = shoulder[0] - waist[0], shoulder[1] - waist[1]
        shoulder = (waist[0] + round(cos(lean) * x + sin(lean) * y),
                    waist[1] + round(-sin(lean) * x + cos(lean) * y))
    parts = {name: translate(part, sway) for name, part in body.items()}
    parts["boots"] = original["boots"]
    if lean or sway[0] or sway[1] < 0:
        parts["boot-socket"] = guide["boot_socket"]
    parts.update(equipment)
    tone = opaque_color(source, guide["sleeve_sample"])
    root = shoulder[0] + sway[0], shoulder[1] + sway[1]
    parts["arm-underlay"] = linked_arm(root, move_to, view, tone)
    repair = guide.get("repair", ())
    if repair:
        painted = Image.new("RGBA", (GRID, GRID))
        painted.paste(opaque_color(source, guide["repair_sample"]), (0, 0, GRID, GRID), mask(repair))
        parts["repair"] = transform(painted, waist, (waist[0] + sway[0], waist[1] + sway[1]), lean)
    order = gear_order(parts, view, True)
    return merge(parts, order), parts, order, root, move_to


def painted_saber_pose(view, source, original, guide, index):
    """Paint the armed shoulder, glove and blade together on the native pixel grid."""
    track = REPRISAL_SABER_ATTACKS[view]
    sway, reach, angle = authored_weapon_pose(view, guide, track, index, screen_space=True)
    shoulder_x, shoulder_y = guide["shoulder"]
    grip_x, grip_y = guide["grip"]
    if sway == reach == (0, 0) and abs(angle) < 1e-9:
        order = gear_order(original, view, False)
        return merge(original, order), original, order, (shoulder_x, shoulder_y), (grip_x, grip_y)

    shoulder = shoulder_x + sway[0], shoulder_y + sway[1]
    grip = grip_x + reach[0], grip_y + reach[1]
    dx, dy = guide["tip"][0] - grip_x, guide["tip"][1] - grip_y
    tip = (grip[0] + round(dx * cos(angle) + dy * sin(angle)),
           grip[1] + round(dy * cos(angle) - dx * sin(angle)))
    armed_side = draw_reprisal_swing(view, shoulder, grip, tip)
    glove = armed_side["hand"].getchannel("A").filter(ImageFilter.MaxFilter(3))
    for name in ("weapon-arm", "weapon"):
        if not ImageChops.multiply(armed_side[name].getchannel("A"), glove).getbbox():
            raise ValueError(f"Reprisal {view} frame {index}: {name} must meet the glove")

    parts = {name: translate(part, sway) for name, part in original.items()
             if name not in armed_side and name != "boots"}
    if contour := REPRISAL_CHEEK_LOCK.get(view):
        resting_sleeve = original["weapon-arm"]
        lock_alpha = ImageChops.multiply(resting_sleeve.getchannel("A"), mask([contour]))
        lock = with_alpha(resting_sleeve, lock_alpha)
        parts["head"].alpha_composite(translate(lock, sway))
    if view == "front":
        # One pixel of the resting sleeve was traced onto the torso in v3.
        parts["torso"].putpixel((99 + sway[0], 114 + sway[1]), (0, 0, 0, 0))
    parts.update(armed_side)
    parts["boots"] = original["boots"]
    if sway != (0, 0):
        parts["boot-socket"] = guide["boot_socket"]
    if view != "side" and (repair := guide.get("repair")):
        repair_layer = Image.new("RGBA", (GRID, GRID))
        repair_layer.paste(opaque_color(source, guide["repair_sample"]), (0, 0, GRID, GRID), mask(repair))
        parts["repair"] = translate(repair_layer, sway)
    order = gear_order(parts, view, True)
    if view == "back" and "repair" in parts:
        order.remove("repair")
        order.insert(0, "repair")
    elif view == "side":
        order.remove("weapon-arm")
        order.insert(order.index("torso"), "weapon-arm")
    return merge(parts, order), parts, order, shoulder, grip


def pack(poses):
    sheet = Image.new("RGBA", (GRID * 4, GRID * 4))
    for index, pose in enumerate(poses):
        sheet.paste(pose[0], (index % 4 * GRID, index // 4 * GRID))
    return sheet.resize((CEL * 4, CEL * 4), PIXEL)


def validate_poses(profile, view, motion, sequence, neutral, *, component_counts=None):
    if any(sequence[index][0].tobytes() != neutral.tobytes() for index in (0, 15)):
        raise ValueError(f"{profile} {view} {motion} does not meet its neutral endpoints")
    for index, (image, parts, order, _, _) in enumerate(sequence):
        if set(order) != set(parts):
            raise ValueError(f"{profile} {view} {motion} {index} omits an authored layer")
        bounds = image.getbbox()
        expected = component_counts[index] if component_counts is not None else 1
        if not bounds or bounds[3] != PIVOT[1] or len(connected_components(image.getchannel("A"))) != expected:
            raise ValueError(f"{profile} {view} {motion} {index} has unexpected parts or drifting soles")
        if "arm-underlay" in parts:
            sleeve = parts["arm-underlay"].getchannel("A")
            held = "weapon" if "weapon" in parts else "shield"
            equipment = parts[held].getchannel("A")
            attached = ImageChops.multiply(sleeve, equipment).getbbox()
            if not attached and "hand" in parts:
                glove = parts["hand"].getchannel("A").filter(ImageFilter.MaxFilter(3))
                attached = (ImageChops.multiply(sleeve, glove).getbbox()
                            and ImageChops.multiply(equipment, glove).getbbox())
            if not attached:
                raise ValueError(f"{profile} {view} {motion} {index} loses its equipment grip")


def write_parts(base, relative, pose):
    frame, parts, order, shoulder, grip = pose
    path = base / relative
    path.mkdir(parents=True, exist_ok=True)
    outputs = []
    for name, image in {**parts, "composite": frame}.items():
        filename = path / f"{name}.png"
        image.resize((CEL, CEL), PIXEL).save(filename, optimize=True)
        outputs.append(filename)
    spec = {"directory": relative.as_posix(), "order": order}
    if shoulder is not None and grip is not None:
        spec.update(shoulder=[value * 2 for value in shoulder], grip=[value * 2 for value in grip])
    return spec, outputs


def compile_profile(slug, poses, render_previews, source, work, *, side_source=None, use_side_redraw=True):
    number, name, _, _ = ROLES[slug]
    profile = f"{number}-{slug}"
    guides = json.loads(source.guide.read_text(encoding="utf-8-sig"))
    unified_sd = source.image.name in UNIFIED_SD_REVISIONS
    reprisal_redraw = slug == "reprisal-guard" and bool(UNIFIED_SD_REVISIONS.get(source.image.name))
    painted_attack = reprisal_redraw and source.image.name == "turnaround-unified-sd-v3.png"
    full_attack = full_attack_strips(GAME) if painted_attack else None
    side_strip = GAME / SOURCE / slug / SIDE_REDRAW_ART
    side_cels = (read_registered_cels(side_strip)
                 if use_side_redraw and unified_sd and slug in WEAPON_SWINGS and side_strip.is_file() else None)
    side_source = None if unified_sd else side_source or side_art_source(slug)
    weapon_style = WEAPON_SWINGS.get(slug) if source.layer_prefix else None
    authored_track = WEAPON_ATTACKS.get(slug) if unified_sd or (
        side_source and side_source.layer_prefix == "profile-sd-") else None
    if reprisal_redraw:
        authored_track = REPRISAL_REDRAW_ATTACK
    art = PLAYER / "main" / profile
    stage = work / "staged"
    game = stage / "game"
    configured = {"id": slug, "name": name, "cell_size": [CEL, CEL], "pivot": [2 * x for x in PIVOT],
                  "fps": 16, "frames_per_direction": 16}
    rig_file = Path(f"metadata/character/layers/{slug}.json")
    atlas_file = source.image.relative_to(GAME)
    idle = dict(configured, cycle_ms=1000, layer_rig=rig_file.as_posix(), animations={})
    action = weapon_style[0] if weapon_style else "방패 강타"
    if authored_track:
        action = WEAPON_ATTACK_LABELS.get(slug, action)
    attack = dict(configured, action_label=action, hit_frame=HIT, layer_rig=rig_file.as_posix(),
                  native_pixel_art=True, native_fine_art=True, side_facing="right",
                  direction_aliases={"right": "side"}, directional_attack_sheets={})
    rig = dict(configured, authoring_tool="tools/build_defender_sprites.py", source=atlas_file.as_posix(),
               source_sha256=hashlib.sha256(source.image.read_bytes()).hexdigest(),
               guides=source.guide_asset.as_posix(), views={})
    if full_attack:
        rig["weapon_motion"] = "full_cels"
    elif authored_track:
        rig["weapon_motion"] = "painted_keyframes" if painted_attack else "authored_keyframes"
    if source.view_columns is not None:
        rig["source_columns"] = source.view_columns
    target_guide = game / source.guide_asset
    target_guide.parent.mkdir(parents=True, exist_ok=True)
    copy2(source.guide, target_guide)
    outputs = [target_guide]
    if side_source:
        side_pose = register_side_profile(side_source.image)
        side_guide = json.loads(side_source.guide.read_text(encoding="utf-8-sig"))
        if authored_track and "sd_proportions" in side_guide:
            raise ValueError(f"The hand-drawn SD side must keep its source proportions: {slug}")
        side_target = game / side_source.guide_asset
        side_target.parent.mkdir(parents=True, exist_ok=True)
        copy2(side_source.guide, side_target)
        outputs.append(side_target)
        rig["side_profile"] = {"source": side_source.image.relative_to(GAME).as_posix(),
                               "guides": side_source.guide_asset.as_posix(),
                               "source_sha256": hashlib.sha256(side_source.image.read_bytes()).hexdigest()}
    previews = {}
    for view in VIEWS:
        data = {}
        whole_side = view == "side" and side_cels is not None
        if whole_side:
            neutral, layer_prefix = side_cels[0], "side-redraw-v2-"
            side_provenance = {"source": side_strip.relative_to(GAME).as_posix(),
                               "source_sha256": hashlib.sha256(side_strip.read_bytes()).hexdigest()}
        else:
            if view == "side" and side_source:
                pose, guide, layer_prefix = side_pose, side_guide, side_source.layer_prefix
            else:
                pose, guide, layer_prefix = poses[view], guides[view], source.layer_prefix
            original = traced_parts(pose, guide)
            if "sd_proportions" in guide:
                if reprisal_redraw:
                    raise ValueError("The saber redraw uses its original drawn proportions")
                original, guide = fit_sd_proportions(original, guide, pose.getbbox()[1])
                pose = merge(original, gear_order(original, view, False))
            guide = {**guide, "boot_socket": boot_socket(original["boots"])}
            neutral = merge(original, gear_order(original, view, False))
            depth = GRAVITY_DEPTH.get(view, {}) if authored_track and slug == "gravity-warden" and not unified_sd else {}
            track = authored_track
            windup = {}
            if slug == "stone-shell" and view == "side":
                windup = STONE_SIDE_WINDUP
            elif slug == "ember-bulwark" and unified_sd:
                windup = EMBER_UNIFIED_WINDUP
            if track and windup:
                track = tuple((frame, body, *windup.get(frame, (hand, tip)))
                              for frame, body, hand, tip in track)
        for motion, is_attack in (("idle", False), ("attack", True)):
            if whole_side:
                cel_order = SIDE_REDRAW_ATTACK if is_attack else SIDE_REDRAW_IDLE
                sequence = [(frame, {"composite": frame}, ["composite"], None, None)
                            for frame in (side_cels[index] for index in cel_order)]
            elif full_attack and is_attack:
                sequence = [(frame, {"composite": frame}, ["composite"], None, None)
                            for frame in read_full_attack(full_attack[view], neutral)]
            elif painted_attack and is_attack:
                sequence = [painted_saber_pose(view, pose, original, guide, i) for i in range(16)]
            else:
                sequence = [motion_pose(view, pose, original, guide, ROLES[slug], is_attack, i,
                                        weapon_style, track, depth.get(i),
                                        REPRISAL_REDRAW_LEAN[i] if reprisal_redraw and is_attack else 0)
                            for i in range(16)]
            validate_poses(profile, view, motion, sequence, neutral)
            destination = art / view / f"{motion}-sheet.png"
            settings = attack["directional_attack_sheets"] if is_attack else idle["animations"]
            settings[view] = motion_record(destination, loop=not is_attack)
            main = game / destination
            fine = game / "asset/pixel" / destination.relative_to("asset").with_name(f"{motion}-sheet-fine.png")
            main.parent.mkdir(parents=True, exist_ok=True)
            fine.parent.mkdir(parents=True, exist_ok=True)
            pack(sequence).save(main, optimize=True)
            copy2(main, fine)
            outputs += [main, fine]
            index = HIT if is_attack else 0
            layer_motion = motion
            if is_attack and painted_attack and not whole_side:
                layer_motion = "full-attack" if full_attack else "painted-attack"
            prefix = PLAYER / "icon/layers" / slug / view / f"{layer_prefix}{layer_motion}-{index:02}"
            data[motion], layers = write_parts(game, prefix, sequence[index])
            if whole_side:
                data[motion].update(side_provenance, cel_order=cel_order)
            elif is_attack and full_attack:
                strip = full_attack[view]
                data[motion].update(source=strip.relative_to(GAME).as_posix(),
                                    source_sha256=hashlib.sha256(strip.read_bytes()).hexdigest(),
                                    cel_order=CEL_ORDER)
            outputs += layers
            previews[motion, view] = [frame[0] for frame in sequence]
        rig["views"][view] = data
    for destination, payload in ((rig_file, rig), (Path(f"metadata/character/idle/{slug}.json"), idle),
                                 (Path(f"metadata/character/sprites/{slug}.json"), attack)):
        output = stage / destination
        save_json(output, payload)
        outputs.append(output)
    render_previews[slug] = previews
    return outputs


def previews(animations, work):
    colors = ("#344856", "#3a4c59")
    crop = (16, 54, 152, 146)
    width, height = crop[2] - crop[0], 100
    overview = Image.new("RGB", (width * 6, height * len(animations)))
    pen = ImageDraw.Draw(overview)
    for row, (slug, motions) in enumerate(animations.items()):
        for column, (view, motion) in enumerate((view, motion) for view in VIEWS for motion in ("idle", "attack")):
            left, top = column * width, row * height
            pen.rectangle((left, top, left+width-1, top+height-1), colors[column % 2])
            frame = motions[motion, view][HIT if motion == "attack" else 0].crop(crop)
            overview.paste(frame, (left, top + 7), frame)
            pen.text((left+3, top+1), (slug if column == 0 else f"{view} {motion}"), fill="#ebdaca")
        stills = []
        for index in range(32):
            strip = Image.new("RGB", (width * 3, height), colors[0])
            for column, view in enumerate(VIEWS):
                motion = "idle" if index < 16 else "attack"
                frame = motions[motion, view][index % 16].crop(crop)
                strip.paste(frame, (column * width, 6), frame)
            stills.append(strip)
        stills[0].save(work / f"{slug}.gif", save_all=True, append_images=stills[1:], loop=0,
                       duration=[60, 60, 60, 70] * 8)
    overview.save(work / "defender-atlas-overview.png")


def install(outputs, work):
    stage = work / "staged"
    backup = work / datetime.now().strftime("before-%Y%m%d-%H%M%S-%f")
    relatives = [file.relative_to(stage) for file in outputs]
    previously_installed = [relative for relative in relatives if (ROOT / relative).is_file()]
    for relative in previously_installed:
        target = backup / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        copy2(ROOT / relative, target)
    if any((backup / path).read_bytes() != (ROOT / path).read_bytes() for path in previously_installed):
        raise OSError("An original defender asset backup did not match")
    for source, relative in zip(outputs, relatives, strict=True):
        target = ROOT / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        pending = target.with_suffix(target.suffix + ".pending")
        copy2(source, pending)
        pending.replace(target)
    print(f"Installed {len(outputs)} files. Backed up {len(previously_installed)} earlier outputs.")


def side_profile_changes(outputs, work, *, authored_attacks=False):
    """Protect neutral art and collect only approved, changed files."""
    changes = []
    for source in outputs:
        relative = source.relative_to(work / "staged")
        current = ROOT / relative
        if current.is_file() and source.read_bytes() == current.read_bytes():
            continue
        is_attack = any(part.startswith("attack-") or part.endswith("-attack-07") for part in relative.parts)
        if {"front", "back"}.intersection(relative.parts) and (not authored_attacks or not is_attack):
            raise ValueError(f"Side-profile build changed existing artwork: {relative}")
        changes.append(source)
    return changes


def side_redraw_changes(outputs, work):
    changes = side_profile_changes(outputs, work)
    for source in changes:
        relative = source.relative_to(work / "staged")
        if "side" in relative.parts:
            continue
        if relative.parts[:3] == ("metadata", "character", "layers"):
            old_rig = live_rig(relative.stem)
            new_rig = json.loads(source.read_text(encoding="utf-8"))
            if old_rig:
                del old_rig["views"]["side"], new_rig["views"]["side"]
                if old_rig == new_rig:
                    continue
        raise ValueError(f"Side redraw changed non-side data: {relative}")
    return changes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profiles", nargs="+", choices=("guardian", *ROLES))
    parser.add_argument("--prepare", action="store_true")
    art = parser.add_mutually_exclusive_group()
    art.add_argument("--healer-fit", action="store_true", help="Build the previous fitted Defender art")
    art.add_argument("--legacy", action="store_true", help="Build the original layered lineup")
    art.add_argument("--candidate", action="store_true", help="Register the previous high-tier alternatives for review")
    art.add_argument("--reference", action="store_true", help="Use the wardrobe-reference turnaround for selected profiles")
    art.add_argument("--side-profile", action="store_true", help="Use the isolated right-facing profile art")
    art.add_argument("--side-sd", action="store_true", help="Use the redrawn SD profile and new attacks")
    art.add_argument("--side-redraw", action="store_true", help="Use registered whole side cels only")
    art.add_argument("--unified-sd", action="store_true", help="Use one redrawn SD turnaround for all three views")
    parser.add_argument("--apply", action="store_true")
    options = parser.parse_args()
    if not any((options.prepare, options.legacy, options.candidate, options.reference, options.side_profile,
                options.side_sd, options.side_redraw, options.unified_sd)):
        from build_defender_redraw import INK_EDITION, ROSTER, build
        if options.healer_fit:
            from build_defender_healer_fit import build as build_fitted
            build_fitted(options.profiles or ROSTER, options.apply)
        else:
            build(options.profiles or ROSTER, options.apply, INK_EDITION)
        return
    if options.profiles and "guardian" in options.profiles:
        parser.error("The Guardian's earlier whole-pose artwork uses build_guardian_hd_pixel.py --legacy")
    if options.prepare and options.apply:
        parser.error("Registration previews do not install battle assets")
    if options.candidate and not options.prepare:
        parser.error("Use --candidate only while preparing trace previews")
    if options.side_redraw and options.prepare:
        parser.error("Whole side cels are already registered")
    side_update = options.side_profile or options.side_sd
    work = WORK
    for selected, directory in ((options.unified_sd, UNIFIED_SD_WORK), (options.side_sd, SIDE_SD_WORK),
                                (options.side_redraw, SIDE_REDRAW_WORK),
                                (options.side_profile, SIDE_WORK), (options.reference, REFERENCE_WORK)):
        if selected:
            work = directory
            break
    outputs, motion = [], {}
    slugs = options.profiles or tuple(WEAPON_SWINGS if side_update or options.side_redraw or options.unified_sd else ROLES)
    for slug in slugs:
        if options.side_redraw and (slug not in WEAPON_SWINGS or not (GAME / SOURCE / slug / SIDE_REDRAW_ART).is_file()):
            parser.error(f"No registered whole side cels for {slug}")
        side = side_art_source(slug, replacement=True, redrawn=options.side_sd) if side_update else None
        if side_update and options.prepare:
            if not side.image.is_file():
                print(f"Waiting for {slug} side profile")
                continue
            registration_grid(slug, {"side": register_side_profile(side.image)}, work)
            print(f"Registered {slug} side profile")
            continue
        source = art_source(slug, reference=options.reference, candidate=options.candidate, unified_sd=options.unified_sd)
        if not source.image.is_file():
            if options.prepare:
                print(f"Waiting for {slug} turnaround")
                continue
            parser.error(f"No turnaround for {slug}")
        palette_colors = None if source.layer_prefix else 76
        poses = register_turnaround(source.image, palette_colors=palette_colors, view_columns=source.view_columns)
        if options.prepare:
            registration_id = f"{slug}{UNIFIED_SD_REVISIONS.get(source.image.name, '')}"
            registration_grid(registration_id, poses, work, options.candidate)
            print(f"Registered {slug}")
        else:
            outputs.extend(compile_profile(slug, poses, motion, source, work, side_source=side,
                                           use_side_redraw=not (side_update or options.reference)))
    if motion:
        previews(motion, work)
        if side_update:
            outputs = side_profile_changes(outputs, work, authored_attacks=options.side_sd)
            protected = "front/back idle art" if options.side_sd else "front/back art"
            print(f"Protected {protected} is byte-identical.")
        elif options.side_redraw:
            outputs = side_redraw_changes(outputs, work)
            print("Protected non-side art and runtime metadata are byte-identical.")
        print(f"Staged {len(motion)} layered defenders")
        if options.apply:
            install(outputs, work)


if __name__ == "__main__":
    main()
