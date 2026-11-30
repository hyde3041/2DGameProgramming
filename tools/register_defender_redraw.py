"""Register the eighteen painted Defender poses using their crown and planted boots.

Registration coordinates are measured on the tightly cropped, binary-alpha source
pose. The sole Y coordinate is exclusive, just like PIL's bottom crop coordinate.
"""

import argparse
import json
from hashlib import sha256

from PIL import Image, ImageChops, ImageDraw, ImageOps

from build_caster_sprites import register_pose, sole_center, unify_palette
from build_defender_sprites import GAME, ROLES, SOURCE, connected_components
from build_guard_redraw import POSES, VIEWS, split_by_facing, strip
from build_guard_sprites import GRID, NATIVE_HEIGHT, PIVOT, split_poses, write_png


PROFILES = ("guardian", *ROLES)
EDITION = "defender-redraw"


def remove_matte(source, white_cutoff):
    """Strip an opaque white studio matte while keeping enclosed white armor."""
    if white_cutoff is None:
        return source
    red, green, blue, alpha = source.split()
    light = ImageChops.darker(ImageChops.darker(red, green), blue)
    field = ImageOps.expand(light.point(lambda n: 255 if n >= white_cutoff else 0), 1, fill=255)
    ImageDraw.floodfill(field, (0, 0), 128)
    keep = field.crop((1, 1, source.width + 1, source.height + 1)).point(lambda n: 0 if n == 128 else 255)
    result = source.copy()
    result.putalpha(ImageChops.multiply(alpha, keep))
    return result


def split_atlas(source, options):
    cutoff = options.get("alpha_cutoff", 150)
    if "boxes" in options:
        poses = []
        for row in options["boxes"]:
            cells = []
            for bounds in row:
                cell = source.crop(bounds)
                cell.putalpha(cell.getchannel("A").point(lambda n: 255 if n >= cutoff else 0))
                cells.append(cell.crop(cell.getbbox()))
            poses.append(cells)
        return poses
    try:
        return split_poses(source, len(POSES), cutoff)
    except ValueError:
        return split_by_facing(source, len(POSES), cutoff)


def crown_y(sample, sole_x):
    """Ignore a thin upright weapon until the first broad run over the torso."""
    alpha = sample.getchannel("A")
    radius = round(sample.height * .24)
    x0, x1 = max(0, sole_x - radius), min(sample.width, sole_x + radius)
    band = alpha.crop((x0, 0, x1, sample.height))
    for y in range(sample.height // 2):
        row = band.crop((0, y, band.width, y + 1))
        if row.histogram()[255] >= max(3, round(sample.height * .055)):
            return y
    raise ValueError("Measure the crown and sole for this pose")


def registered_cel(sample, marks, target_height):
    sole_x = marks.get("sole_x")
    if sole_x is None:
        sole_x = sole_center(sample)
    sole_y = marks.get("sole_y", sample.height)
    top = marks.get("crown_y")
    if top is None:
        top = crown_y(sample, sole_x)
    height = marks.get("target_height", target_height)
    if not (0 <= top < sole_y <= sample.height and 0 <= sole_x < sample.width):
        raise ValueError("Crown or boot anchor outside source cell")
    scale = height / (sole_y - top)
    cel = register_pose(sample, scale, sole_x, marks.get("strokes", ()))
    # Brace tips may extend beyond the soles. The registered body is planted
    # independently of the equipment silhouette.
    dx = marks.get("shift_x", 0)
    dy = round((sample.height - sole_y) * scale)
    if dx or dy:
        left, upper, right, bottom = cel.getbbox()
        if not (0 < left + dx < right + dx < GRID and 0 < upper + dy < bottom + dy < GRID):
            raise ValueError("Registered sprite crosses the cell margin")
        shifted = Image.new("RGBA", cel.size)
        shifted.paste(cel, (dx, dy))
        cel = shifted
    if len(connected_components(cel.getchannel("A"))) != 1:
        raise ValueError("Disconnected equipment or field pixels")
    return cel, {**marks, "crown_y": top, "sole_x": sole_x, "sole_y": sole_y, "target_height": height}


def widen_rows(cel, spans, fitted):
    src, dst = cel.load(), fitted.load()
    for y, left, right, add_left, add_right in spans:
        start, end = left - add_left, right + add_right
        if not (0 <= y < GRID and 0 < start <= left < right <= end < GRID - 1
                and add_left in range(4) and add_right in range(4)):
            raise ValueError(f"Invalid Defender contour {y, left, right, add_left, add_right}")
        for x in range(start, end + 1):
            # A shield or second leg touching this edge occludes the added width.
            if x < left and any(src[xx, y][3] for xx in range(x, left)):
                continue
            if x > right and any(src[xx, y][3] for xx in range(right + 1, x + 1)):
                continue
            if left <= x <= right and not src[x, y][3]:
                continue
            sample = left + round((x - start) * (right - left) / (end - start))
            if src[sample, y][3]:
                dst[x, y] = src[sample, y]


def widen_body(cel, spans, anchors, columns=()):
    """Extend traced armor and limbs perpendicular to their painted edges."""
    fitted = cel.copy()
    widen_rows(cel, spans, fitted)
    if columns:
        transpose = Image.Transpose.TRANSPOSE
        upright = fitted.transpose(transpose)
        widen_rows(cel.transpose(transpose), columns, upright)
        fitted = upright.transpose(transpose)
    for x, y in anchors:
        box = (max(0, x - 1), max(0, y - 1), min(GRID, x + 2), min(GRID, y + 2))
        fitted.paste(cel.crop(box), box)
    return fitted


def apply_body_fit(views, folder):
    fit_file = folder / "body-fit.json"
    if not fit_file.is_file():
        return
    widths = json.loads(fit_file.read_text(encoding="utf-8"))
    sockets = json.loads((folder / "sockets.json").read_text(encoding="utf-8"))
    shield_file = folder / "shield-sockets.json"
    shield = json.loads(shield_file.read_text(encoding="utf-8")) if shield_file.is_file() else {}
    arm_columns = widths.get("arm_columns", {})
    for view, poses in views.items():
        for i, (cel, spans, anchors) in enumerate(zip(poses, widths[view], sockets[view], strict=True)):
            protected = [*anchors, shield[view][i]] if view in shield else anchors
            columns = arm_columns.get(view, {}).get(str(i), ())
            fitted = widen_body(cel, spans, protected, columns)
            if fitted.getbbox()[3] != cel.getbbox()[3] or len(connected_components(fitted.getchannel("A"))) != 1:
                raise ValueError(f"{folder.parent.name} {view} pose {i}: detached pixel or changed ground level")
            poses[i] = fitted


def register(slug, *, publish=True):
    folder = GAME / SOURCE / slug / EDITION
    source_path = folder / "pose-atlas.png"
    config_path = folder / "registration.json"
    options = json.loads(config_path.read_text(encoding="utf-8-sig")) if config_path.exists() else {}
    with Image.open(source_path) as raw:
        source = remove_matte(raw.convert("RGBA"), options.get("white_cutoff"))
    rows = split_atlas(source, options)
    if len(rows) != len(POSES) or any(len(row) != len(VIEWS) for row in rows):
        raise ValueError(f"{slug}: expected six complete poses in each of three directions")
    views, marks = {}, {}
    for col, view in enumerate(VIEWS):
        views[view], marks[view] = [], []
        for pose, row in zip(POSES, rows, strict=True):
            entry = options.get("poses", {}).get(view, {}).get(pose, {})
            try:
                cel, anchors = registered_cel(row[col], entry, options.get("target_height", NATIVE_HEIGHT))
            except ValueError as error:
                raise ValueError(f"{slug} {view} {pose}: {error}") from error
            views[view].append(cel)
            marks[view].append((pose, anchors))
    unify_palette(views)
    apply_body_fit(views, folder)
    options.update(original_atlas=source_path.relative_to(GAME).as_posix(),
                   sha256=sha256(source_path.read_bytes()).hexdigest(),
                   native_cell=[GRID, GRID], native_pivot=list(PIVOT),
                   poses={view: dict(items) for view, items in marks.items()})
    if publish:
        for view, cels in views.items():
            write_png(folder / "registered" / f"{view}.png", strip(cels))
        config_path.write_text(json.dumps(options, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return views, options


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profiles", choices=PROFILES, nargs="+")
    args = parser.parse_args()
    for profile in args.profiles:
        register(profile)
        print(profile, "registered")
