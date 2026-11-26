"""Build the arcane mage's registered turnaround rig.

Run for a staged preview. Use --register-only for contour guides or --apply
to back up and install the rendered sheets and their transparent sources.
"""

import argparse
import hashlib
import json
from datetime import datetime
from math import atan2, cos, degrees, hypot, sin, sqrt
from pathlib import Path
from shutil import copy2

from PIL import Image, ImageChops, ImageDraw

from build_arcane_mage import ART, HIT_FRAME, ID, NAME, PARTS, ROOT, VIEWS, motion_record, save_json


WORK = ROOT / ".build/arcane-mage-proportions"
SOURCE_ART = Path(f"asset/character/player/icon/source/{ID}/redesign/turnaround.png")
SOURCE_GUIDE = SOURCE_ART.with_name("rig-guides.json")
GRID = 160
CEL = 320
PIVOT = (80, 144)
NATIVE_HEIGHT = 82
HEAD_WIDTH = 49
HEAD_HEIGHT = 41
HEAD_PARTS = ("back-hair", "face", "fringe")
PIXEL = Image.Resampling.NEAREST
INK = (22, 29, 44, 255)
WIND = (0, .10, .31, .64, .90, 1, .47, 0, 0, 0, 0, 0, 0, 0, 0, 0)
THRUST = (0, 0, 0, 0, 0, 0, .35, 1, 1, .88, .60, .40, .22, .09, 0, 0)


def transparent():
    return Image.new("RGBA", (GRID, GRID))


def split_turnaround(path, *, view_columns=None):
    with Image.open(path) as source:
        image = source.convert("RGBA")
    alpha = image.getchannel("A").point(lambda value: 255 if value >= 128 else 0)
    area = alpha.getbbox()
    if not area or area == (0, 0, image.width, image.height):
        raise ValueError("The turnaround must isolate three silhouettes on transparent pixels")
    populated = alpha.resize((image.width, 1), Image.Resampling.BOX).tobytes()
    runs = []
    start = None
    for x, visible in enumerate((*populated, 0)):
        if visible and start is None:
            start = x
        elif not visible and start is not None:
            if runs and start - runs[-1][1] < image.width / 60:
                runs[-1] = (runs[-1][0], x)
            else:
                runs.append((start, x))
            start = None
    if view_columns is not None:
        if len(view_columns) != len(VIEWS) or len(set(view_columns)) != len(VIEWS) or any(
                type(column) is not int or not 0 <= column < len(runs) for column in view_columns):
            raise ValueError(f"Invalid source columns {view_columns} for {runs}")
        runs = [runs[column] for column in view_columns]
    elif len(runs) != len(VIEWS):
        raise ValueError(f"Expected three separated views, found {runs}")
    sprites = []
    for left, right in runs:
        cropped = image.crop((left, 0, right, image.height))
        bounds = cropped.getchannel("A").point(lambda value: 255 if value >= 128 else 0).getbbox()
        sprites.append(cropped.crop(bounds))
    return sprites


def register_silhouette(sample):
    scale = NATIVE_HEIGHT / sample.height
    sample = sample.resize((round(sample.width * scale), NATIVE_HEIGHT), Image.Resampling.LANCZOS)
    sample.putalpha(sample.getchannel("A").point(lambda value: 255 if value >= 127 else 0))
    sample = sample.crop(sample.getbbox())
    lower = sample.getchannel("A").crop((0, sample.height - 7, sample.width, sample.height)).getbbox()
    shoe_center = (lower[0] + lower[2]) // 2
    canvas = transparent()
    canvas.alpha_composite(sample, (PIVOT[0] - shoe_center, PIVOT[1] - sample.height))
    return canvas


def register_turnaround(path, *, palette_colors=76, view_columns=None):
    poses = {view: register_silhouette(sample)
             for view, sample in zip(VIEWS, split_turnaround(path, view_columns=view_columns), strict=True)}
    if palette_colors is None:
        return poses
    palette_source = [pixel[:3] for sprite in poses.values() for pixel in sprite.get_flattened_data() if pixel[3]]
    palette_strip = Image.new("RGB", (len(palette_source), 1))
    palette_strip.putdata(palette_source)
    palette = palette_strip.quantize(colors=palette_colors, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    for view, pose in poses.items():
        color = pose.convert("RGB").quantize(palette=palette, dither=Image.Dither.NONE).convert("RGBA")
        color.putalpha(pose.getchannel("A"))
        poses[view] = color
    return poses


def mask(polygons):
    result = Image.new("L", (GRID, GRID))
    pen = ImageDraw.Draw(result)
    for polygon in polygons:
        pen.polygon([tuple(point) for point in polygon], fill=255)
    return result


def with_alpha(image, alpha):
    result = transparent()
    result.paste(image, mask=alpha)
    return result


def cut_parts(image, guides):
    remaining = image.getchannel("A")
    parts = {}
    for name, polygons in guides["cuts"].items():
        alpha = ImageChops.multiply(remaining, mask(polygons))
        parts[name] = with_alpha(image, alpha)
        remaining = ImageChops.subtract(remaining, alpha)
    parts["torso"] = with_alpha(image, remaining)
    reconstructed = merge(parts, parts)
    if reconstructed.tobytes() != with_alpha(image, image.getchannel("A")).tobytes():
        raise ValueError("Separated parts changed the neutral pose")
    if any(part.getbbox() is None for part in parts.values()):
        raise ValueError("At least one part contour is empty")
    return parts


def resize_about(image, scale, origin, destination):
    sx, sy = scale
    ox, oy = origin
    dx, dy = destination
    return image.transform((GRID, GRID), Image.Transform.AFFINE,
                           (1 / sx, 0, ox - dx / sx, 0, 1 / sy, oy - dy / sy), PIXEL)


def painter_proportions(parts, guide):
    """Author one larger head and shorter body before generating any motion poses."""
    old_head = merge(parts, HEAD_PARTS).getbbox()
    left, top, right, bottom = old_head
    face_peg = ((left + right) / 2, top)
    head_scale = (HEAD_WIDTH / (right - left), HEAD_HEIGHT / (bottom - top))
    bare_torso = parts["torso"].getbbox()
    neck = top + HEAD_HEIGHT - 2
    body_height_scale = (PIVOT[1] - neck) / (PIVOT[1] - bare_torso[1])
    result = {}
    for role, image in parts.items():
        if role in HEAD_PARTS:
            result[role] = resize_about(image, head_scale, face_peg, face_peg)
        else:
            result[role] = resize_about(image, (1, body_height_scale), PIVOT, PIVOT)

    def remap(point):
        x, y = point
        return [x, round(PIVOT[1] + (y - PIVOT[1]) * body_height_scale)]

    updated = {**guide, **{key: remap(guide[key]) for key in ("shoulder", "elbow", "wrist", "release")}}
    updated["repair"] = [[remap(point) for point in polygon] for polygon in guide["repair"]]
    for key in ("windup", "thrust"):
        x, y = guide[key]
        updated[key] = [x, round(y * body_height_scale)]
    return result, updated


def merge(parts, order):
    result = transparent()
    for name in order:
        result.alpha_composite(parts[name])
    return result


def translate(image, offset):
    result = transparent()
    result.alpha_composite(image, tuple(offset))
    return result


def transform(original, anchor, destination, angle):
    rotated = original.rotate(degrees(angle), PIXEL, center=tuple(anchor))
    return translate(rotated, (destination[0] - anchor[0], destination[1] - anchor[1]))


def angle_between(first, last):
    return atan2(last[1] - first[1], last[0] - first[0])


def reach_joints(guide, requested, shift):
    shoulder, elbow, wrist = (guide[key] for key in ("shoulder", "elbow", "wrist"))
    upper = hypot(elbow[0] - shoulder[0], elbow[1] - shoulder[1])
    fore = hypot(wrist[0] - elbow[0], wrist[1] - elbow[1])
    dx, dy = requested[0] - shoulder[0], requested[1] - shoulder[1]
    original_distance = hypot(dx, dy)
    length = max(abs(upper - fore) + .4, min(upper + fore - .5, original_distance))
    if original_distance < 0.1:
        dx, dy, original_distance = 0, 1, 1
    unit_x, unit_y = dx / original_distance, dy / original_distance
    projected = (upper * upper - fore * fore + length * length) / (2 * length)
    rise = sqrt(max(0, upper * upper - projected * projected))
    sign = 1 if ((wrist[0] - shoulder[0]) * (elbow[1] - shoulder[1])
                 - (wrist[1] - shoulder[1]) * (elbow[0] - shoulder[0])) > 0 else -1
    start = (shoulder[0] + shift[0], shoulder[1] + shift[1])
    joint = (round(start[0] + unit_x * projected - unit_y * rise * sign),
             round(start[1] + unit_y * projected + unit_x * rise * sign))
    end = (round(start[0] + unit_x * length), round(start[1] + unit_y * length))
    return start, joint, end


def repair_pixels(pose, guide, shade):
    repaired = transparent()
    repaired.paste(shade, (0, 0, GRID, GRID), mask(guide["repair"]))
    repaired.putalpha(ImageChops.multiply(repaired.getchannel("A"), pose.getchannel("A")))
    return repaired


def sleeve_shade(upper):
    shades = [pixel for pixel in upper.get_flattened_data()
              if pixel[3] and 65 < sum(pixel[:3]) < 280 and max(pixel[:3]) - min(pixel[:3]) < 67]
    shades.sort(key=lambda color: sum(color[:3]))
    return shades[len(shades) // 2] if shades else (44, 40, 59, 255)


def move_arms(parts, guide, joints, shade):
    start, elbow, wrist = joints
    upper_turn = angle_between(guide["shoulder"], guide["elbow"]) - angle_between(start, elbow)
    fore_turn = angle_between(guide["elbow"], guide["wrist"]) - angle_between(elbow, wrist)
    under = transparent()
    pen = ImageDraw.Draw(under)
    pen.line(joints, fill=INK, width=6, joint="curve")
    pen.line(joints, fill=shade, width=4, joint="curve")
    pen.ellipse((elbow[0]-2, elbow[1]-2, elbow[0]+2, elbow[1]+2), fill=shade)
    moving = {
        "joint-support": under,
        "casting-upper-arm": transform(parts["casting-upper-arm"], guide["shoulder"], start, upper_turn),
        "casting-forearm": transform(parts["casting-forearm"], guide["elbow"], elbow, fore_turn),
        "catalyst-glove": transform(parts["catalyst-glove"], guide["wrist"], wrist, fore_turn),
    }
    x, y = (guide["release"][i] - guide["wrist"][i] for i in range(2))
    release = (round(wrist[0] + cos(fore_turn) * x + sin(fore_turn) * y),
               round(wrist[1] - sin(fore_turn) * x + cos(fore_turn) * y))
    return moving, release


def render_pose(view, source, parts, guide, motion, frame):
    arm = ["casting-upper-arm", "casting-forearm", "catalyst-glove"]
    order = ["boots", "cloak", "torso", "other-arm", "other-hand", *arm, "back-hair", "face", "fringe"]
    active = motion == "attack" and (WIND[frame] or THRUST[frame])
    moved = dict(parts)
    if not active:
        if motion == "idle" and 5 <= frame <= 11:
            moved = {key: translate(part, (0, -1)) if key != "boots" else part for key, part in parts.items()}
        return merge(moved, order), moved, order, tuple(guide["release"]), tuple(guide[key] for key in ("shoulder", "elbow", "wrist"))

    dx = round(2 * THRUST[frame] - WIND[frame]) if view == "side" else 0
    dy = round(THRUST[frame] * (1 if view == "front" else -1))
    requested = [guide["wrist"][i] + WIND[frame] * guide["windup"][i] + THRUST[frame] * guide["thrust"][i]
                 for i in range(2)]
    joints = reach_joints(guide, requested, (dx, dy))
    shade = sleeve_shade(parts["casting-upper-arm"])
    moved = {name: translate(part, (dx, dy)) if name != "boots" else part for name, part in parts.items()}
    moved["torso-repair"] = translate(repair_pixels(source, guide, shade), (dx, dy))
    animated, release = move_arms(parts, guide, joints, shade)
    moved.update(animated)
    arms = ["joint-support", *arm]
    if view == "back":
        order = ["boots", *arms, "torso-repair", "cloak", "torso", "other-arm", "other-hand", "back-hair", "face", "fringe"]
    else:
        order = ["boots", "cloak", "torso-repair", "torso", "other-arm", "other-hand", *arms, "back-hair", "face", "fringe"]
    painted = merge(moved, order)
    glove = moved["catalyst-glove"]
    visible = [(x, y) for y in range(release[1]-7, release[1]+8) for x in range(release[0]-7, release[0]+8)
               if glove.getpixel((x, y))[-1] and glove.getpixel((x, y)) == painted.getpixel((x, y))]
    if visible:
        release = min(visible, key=lambda p: (p[0]-release[0])**2 + (p[1]-release[1])**2)
    return painted, moved, order, release, joints


def make_atlas(frames):
    sheet = Image.new("RGBA", (GRID * 4, GRID * 4))
    for index, pose in enumerate(frames):
        sheet.paste(pose[0], (index % 4 * GRID, index // 4 * GRID))
    return sheet.resize((CEL * 4, CEL * 4), PIXEL)


def record_parts(folder, pose):
    image, parts, order, release, joints = pose
    folder.mkdir(parents=True, exist_ok=True)
    for name, part in {**parts, "composite": image}.items():
        part.resize((CEL, CEL), PIXEL).save(folder / f"{name}.png", optimize=True)
    return {"order": order, "release": [2 * value for value in release],
            "joints": {name: [2 * value for value in point] for name, point in zip(("shoulder", "elbow", "wrist"), joints)}}


def sprite_reference(role, view):
    path = ROOT / "game/asset/pixel/character/player/main" / role / view / "idle-sheet-fine.png"
    return Image.open(path).convert("RGBA").crop((0, 0, CEL, CEL)).resize((GRID, GRID), PIXEL)


def motion_previews(poses, source_poses):
    roles = ("2-archer", "4-cleric", "6-frost-mage")
    background = "#405564"
    lineup = Image.new("RGB", (6 * 112, 3 * 113), background)
    pen = ImageDraw.Draw(lineup)
    for row, view in enumerate(VIEWS):
        images = [sprite_reference(role, view) for role in roles]
        images += [source_poses[view], poses["idle", view][0][0], poses["attack", view][HIT_FRAME][0]]
        labels = ("Archer", "Cleric", "Frost mage", "Previous mage", "New mage", "New cast")
        for column, image in enumerate(images):
            cropped = image.crop((26, 49, 138, 148))
            x, y = column * 112, row * 113 + 9
            lineup.paste(cropped, (x, y), cropped)
            pen.text((x + 6, y), labels[column] if not row else view, fill="#f0e1c7")
    lineup.save(WORK / "roster-comparison.png")

    samples = (0, 3, 5, 6, 7, 8, 10, 12, 15)
    phases = Image.new("RGB", (112 * len(samples), 3 * 112), background)
    pen = ImageDraw.Draw(phases)
    for row, view in enumerate(VIEWS):
        for column, frame in enumerate(samples):
            image = poses["attack", view][frame][0].crop((26, 49, 138, 148))
            x, y = column * 112, row * 112 + 7
            phases.paste(image, (x, y), image)
            pen.text((x + 5, y), f"{view} {frame:02}", fill="#f0e1c7")
    phases.save(WORK / "casting-poses.png")

    gif = []
    for index in range(32):
        canvas = Image.new("RGB", (336, 110), background)
        for column, view in enumerate(VIEWS):
            motion = "idle" if index < 16 else "attack"
            image = poses[motion, view][index % 16][0].crop((26, 49, 138, 148))
            canvas.paste(image, (column * 112, 6), image)
        gif.append(canvas)
    gif[0].save(WORK / "casting-motion.gif", save_all=True, append_images=gif[1:], duration=[60, 60, 60, 70] * 8, loop=0)


def build(source, guide_path, poses):
    guides = json.loads(guide_path.read_text(encoding="utf-8-sig"))
    stage = WORK / "staged"
    base = stage / "game"
    metadata = stage / "metadata/character"
    rig_file = "metadata/character/arcane-mage-rig.json"
    common = {"id": ID, "name": NAME, "cell_size": [CEL, CEL], "pivot": [2 * value for value in PIVOT],
              "fps": 16, "frames_per_direction": 16}
    idle = dict(common, cycle_ms=1000, layer_rig=rig_file, animations={})
    attack = dict(common, native_pixel_art=True, native_fine_art=True, layer_rig=rig_file, action_label="마력탄 시전",
                  hit_frame=HIT_FRAME, side_facing="right", direction_aliases={"right": "side"},
                  release_points={}, directional_attack_sheets={})
    rig = dict(common, authoring_tool="tools/build_arcane_mage_turnaround.py", source=SOURCE_ART.as_posix(),
               source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(), guides=SOURCE_GUIDE.as_posix(),
               standing_size={"height": NATIVE_HEIGHT, "head": [HEAD_WIDTH, HEAD_HEIGHT]}, views={})
    (base / SOURCE_ART).parent.mkdir(parents=True, exist_ok=True)
    copy2(source, base / SOURCE_ART)
    copy2(guide_path, base / SOURCE_GUIDE)
    frames = {}
    for view, source_pose in poses.items():
        original, spec = painter_proportions(cut_parts(source_pose, guides[view]), guides[view])
        proportions = merge(original, original)
        detail = {"layers_directory": (PARTS / view).as_posix(), "poses": {}}
        for motion in ("idle", "attack"):
            animation = [render_pose(view, proportions, original, spec, motion, frame) for frame in range(16)]
            frames[motion, view] = animation
            relative = ART / view / f"{motion}-sheet.png"
            live = base / relative
            fine = base / "asset/pixel" / relative.relative_to("asset").with_name(f"{motion}-sheet-fine.png")
            live.parent.mkdir(parents=True, exist_ok=True)
            fine.parent.mkdir(parents=True, exist_ok=True)
            make_atlas(animation).save(live, optimize=True)
            copy2(live, fine)
            descriptions = idle["animations"] if motion == "idle" else attack["directional_attack_sheets"]
            descriptions[view] = motion_record(relative, loop=motion == "idle")
            index = 0 if motion == "idle" else HIT_FRAME
            directory = PARTS / view / f"sd-{motion}-{index:02}"
            detail["poses"][motion] = {"directory": directory.as_posix(), **record_parts(base / directory, animation[index])}
        rig["views"][view] = detail
        attack["release_points"][view] = detail["poses"]["attack"]["release"]
    save_json(metadata / "arcane-mage-rig.json", rig)
    save_json(metadata / "idle/arcane-mage.json", idle)
    save_json(metadata / "sprites/arcane-mage.json", attack)
    motion_previews(frames, poses)
    print(f"Built six staged sheets and matching fine overrides. Atlas release points {attack['release_points']}")
    return stage


def install(stage):
    backup = WORK / datetime.now().strftime("before-apply-%Y%m%d-%H%M%S-%f")
    sources = sorted(path for path in stage.rglob("*") if path.is_file())
    relatives = [path.relative_to(stage) for path in sources]
    originals = [relative for relative in relatives if (ROOT / relative).is_file()]
    for relative in originals:
        saved = backup / relative
        saved.parent.mkdir(parents=True, exist_ok=True)
        copy2(ROOT / relative, saved)
    if any((backup / name).read_bytes() != (ROOT / name).read_bytes() for name in originals):
        raise OSError("The original mage asset backup could not be verified")

    for path, relative in zip(sources, relatives, strict=True):
        target = ROOT / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        pending = target.with_suffix(target.suffix + ".pending")
        copy2(path, pending)
        pending.replace(target)
    print(f"Backed up {len(originals)} existing files to {backup} and installed {len(sources)} new files.")


def initial_preview(poses):
    sheet = Image.new("RGB", (510, 174), "#344856")
    coordinates = Image.new("RGB", (1176, 480), "#344856")
    for index, (view, pose) in enumerate(poses.items()):
        sheet.paste(pose, (index * 170, 0), pose)
        ImageDraw.Draw(sheet).text((index * 170 + 14, 155), view, fill="#efd9c5")
        crop = pose.crop((30, 50, 128, 147)).resize((392, 388), PIXEL)
        coordinates.paste(crop, (index * 392, 40), crop)
        pen = ImageDraw.Draw(coordinates)
        pen.text((index * 392 + 7, 4), view, fill="#efd9c5")
        for x in range(30, 128, 5):
            left = index * 392 + (x - 30) * 4
            pen.text((left, 22), str(x), fill="#dbc8be")
            pen.line((left, 40, left, 427), fill="#63757b")
        for y in range(50, 147, 5):
            top = 40 + (y - 50) * 4
            pen.text((index * 392 + 3, top), str(y), fill="#dbc8be")
            pen.line((index * 392 + 23, top, index * 392 + 390, top), fill="#63757b")
    sheet.save(WORK / "neutral-turnaround.png")
    coordinates.save(WORK / "guides-preview.png")
    for view, pose in poses.items():
        pose.save(WORK / f"neutral-{view}.png")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT / "game" / SOURCE_ART)
    parser.add_argument("--guides", type=Path)
    parser.add_argument("--register-only", action="store_true")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    WORK.mkdir(parents=True, exist_ok=True)
    poses = register_turnaround(args.source, palette_colors=None)
    initial_preview(poses)
    print("Registered transparent front, back and right-facing views at the roster's native size.")
    if not args.register_only:
        guides = args.guides or ROOT / "game" / SOURCE_GUIDE
        if not guides.is_file() and args.guides is None:
            guides = WORK / "rig-guides.json"
        stage = build(args.source, guides, poses)
        if args.apply:
            install(stage)


if __name__ == "__main__":
    main()
