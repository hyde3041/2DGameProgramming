"""Sample the original whole-character drawings directly onto the combat pixel grid."""

from math import floor
from pathlib import Path
from statistics import mean

from PIL import Image, ImageChops

from build_fine_combat_sprites import calm_whitehair_side_idle
from build_pixel_attack_motion import moving_pose


PROFILES = ("swordsman", "archer", "crossbowman", "cleric", "herbalist",
            "frost-mage", "shadow-thief", "whitehair")
GRID = 160


def cel(atlas, frame):
    x, y, width, height = frame["rect"]
    return atlas.crop((x, y, x + width, y + height))


def native(image, size=(GRID, GRID)):
    result = image.resize(size, Image.Resampling.LANCZOS)
    alpha = result.getchannel("A").point(lambda a: 255 if a >= 120 else 0)
    # Transparent texels have no painted pigment, including at an antialiased edge.
    blank = Image.new("RGBA", size)
    blank.paste(result, mask=alpha)
    blank.putalpha(alpha)
    return blank


def drawing_rows(path):
    """The stored master uses four columns, with eight front and eight rear poses."""
    with Image.open(path) as opened:
        image = opened.convert("RGBA")
    cols = [round(i * image.width / 4) for i in range(5)]
    rows = [round(i * image.height / 4) for i in range(5)]
    drawings = []
    for row in range(4):
        for col in range(4):
            pose = image.crop((cols[col], rows[row], cols[col + 1], rows[row + 1]))
            box = pose.getchannel("A").point(lambda a: 255 if a >= 142 else 0).getbbox()
            drawings.append(pose.crop(box))
    return {"front": drawings[:8], "back": drawings[8:]}


def registered(drawing, template, scale):
    """Recover the original placement from its already registered low-resolution cel."""
    size = tuple(max(1, round(n * scale)) for n in drawing.size)
    source = native(drawing, size)
    mask = template.getchannel("A").point(lambda a: 255 if a >= 120 else 0)
    left, _, right, bottom = mask.getbbox()
    sl, _, sr, sb = source.getbbox()
    x0 = round((left + right - sl - sr) / 2)
    y0 = bottom - sb
    best = None
    for dx in range(-2, 3):
        candidate = Image.new("L", template.size)
        candidate.paste(source.getchannel("A"), (x0 + dx, y0))
        miss = ImageChops.difference(candidate, mask).histogram()[255]
        score = (miss, abs(dx))
        if best is None or score < best[0]:
            best = score, (x0 + dx, y0)
    fitted = Image.new("RGBA", template.size)
    fitted.paste(source, best[1])
    return fitted


def target_frames(root, motion):
    with Image.open(root / Path(motion["file"]).relative_to("asset")) as image:
        return [cel(image, frame).convert("RGBA").resize((GRID, GRID), Image.Resampling.NEAREST)
                for frame in motion["frames"]]


def front_rear(root, slug, idle, attack, hit):
    draws = drawing_rows(root / "character/player/icon/source" / slug / "pose-atlas.png")
    templates = {view: target_frames(root, idle["animations"][view]) for view in draws}
    scale = mean((templates[view][0].getbbox()[3] - templates[view][0].getbbox()[1]) /
                 drawings[0].height for view, drawings in draws.items())
    # The original packing tool uses JavaScript's round-half-up for its holds.
    starts = (0, floor(hit * .22 + .5), floor(hit * .45 + .5), floor(hit * .73 + .5),
              hit, hit + 2, (hit + 18) // 2, 15)
    views = {}
    for view, drawings in draws.items():
        body = target_frames(root, attack["directional_attack_sheets"][view])
        poses = [registered(drawing, body[index], scale) for drawing, index in zip(drawings[:7], starts[:7])]
        resting = [poses[0]] * 16
        breath = registered(drawings[7], templates[view][6], scale)
        resting[5:12] = [breath] * 7
        poses.append(poses[0])
        striking = [poses[max(i for i, start in enumerate(starts) if start <= frame)] for frame in range(16)]
        views[view] = resting, striking
    return views


def side_frames(game, motion):
    with Image.open(game / motion["file"]) as atlas:
        return [native(cel(atlas, frame).convert("RGBA")) for frame in motion["frames"]]


def pack(poses, motion, game):
    with Image.open(game / motion["file"]) as source:
        atlas = Image.new("RGBA", source.size)
    for pose, frame in zip(poses, motion["frames"], strict=True):
        x, y, w, h = frame["rect"]
        atlas.paste(pose.resize((w, h), Image.Resampling.NEAREST), (x, y))
    return atlas


def legacy_atlases(game, slug, idle, attack, hit):
    root = game / "asset/pixel"
    views = front_rear(root, slug, idle, attack, hit)
    side = attack.get("direction_aliases", {}).get("right", "right")
    motions = attack["directional_attack_sheets"]
    resting, striking = side_frames(game, idle["animations"][side]), side_frames(game, motions[side])
    striking[0] = striking[-1] = resting[0]
    views[side] = resting, striking
    for view, (resting, striking) in views.items():
        direction = "side" if view == side else view
        striking = [moving_pose(striking, slug, direction, attack.get("side_facing", "right"),
                                i, hit, idle["pivot"][1] // 2, density=2) for i in range(len(striking))]
        for action, frames, definition in (("idle", resting, idle["animations"][view]),
                                          ("attack", striking, motions[view])):
            image = pack(frames, definition, game)
            if slug == "whitehair" and direction == "side" and action == "idle":
                calm_whitehair_side_idle(image, [record["rect"] for record in definition["frames"]], idle["pivot"])
            yield direction, action, definition, image
