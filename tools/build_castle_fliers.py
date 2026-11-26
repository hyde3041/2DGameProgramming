"""Paint and pack the two flying monsters unique to the castle."""

import argparse
import json
from math import atan2, cos, pi, sin
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from build_castle_monster_sprites import PixelPen
from build_cave_monster_sprites import pack
from build_forest_monster_sprites import anticipation, strike


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / ".build/castle-fliers"
INK = "#191a2b"
IVORY = "#ede2f5"
MAGENTA = "#ba86d9"
GOLD = "#ffdfaa"


def chain(image, centers):
    for index, (x, y) in enumerate(centers):
        other_x, other_y = centers[max(0, index - 1)]
        angle = 0 if index == 0 else atan2(y - other_y, x - other_x)
        pen = PixelPen(image, (x, y), angle)
        if index == 0:
            pen.fill(INK, ((-9, -4), (-4, -8), (4, -8), (9, -4), (9, 3), (3, 8), (-4, 8), (-9, 3)))
            pen.fill("#706079", ((-7, -3), (-3, -6), (3, -6), (7, -3), (7, 2),
                                (2, 6), (-3, 6), (-7, 2)))
            pen.fill("#35283f", ((-4, -2), (0, -4), (4, -2), (4, 2), (0, 4), (-4, 2)))
            pen.line("#d3a2b2", ((-6, -3), (-3, -5), (1, -5)))
            pen.line(MAGENTA, ((-2, 0), (0, -2), (2, 0), (0, 2), (-2, 0)))
        elif index % 2:
            pen.fill(INK, ((-7, -4), (6, -4), (9, 0), (5, 4), (-6, 4), (-9, 0)))
            pen.fill("#51455e", ((-6, -2), (5, -2), (6, 0), (4, 2), (-5, 2), (-6, 1)))
            pen.line("#8f788e", ((-5, -1), (4, -1)))
        else:
            pen.fill(INK, ((-8, -4), (-2, -7), (4, -7), (8, -4), (9, 3), (4, 6),
                          (-4, 6), (-8, 2)))
            pen.fill("#6d5c73", ((-6, -3), (-2, -5), (4, -5), (6, -3), (6, 2),
                                (3, 4), (-3, 4), (-6, 1)))
            pen.fill(INK, ((-4, -1), (-2, -3), (3, -3), (4, -1), (2, 2), (-3, 2)))
            pen.line("#b8a1b2", ((-5, -3), (-2, -5), (3, -5)))


def chain_eye(size, motion, frame, pivot):
    image = Image.new("RGBA", size)
    phase = 2 * pi * frame / 16
    hit = strike(frame, 8) if motion == "attack" else 0
    windup = anticipation(frame, 8) if motion == "attack" else 0
    hover = sin(phase) if motion == "walk" else sin(2 * pi * frame / 15)
    x = pivot[0] + 6 + round(3 * cos(phase)) if motion == "walk" else pivot[0] + 9 + round(12 * hit - 5 * windup)
    y = pivot[1] - 31 + round(4 * hover + 3 * hit - 5 * windup)
    tilt = .08 * hover + .19 * hit - .1 * windup
    marker = [(x - 25, y - 1), (x - 35, y + 5), (x - 44, y + 5 + round(4 * hover)),
              (x - 52, y + 1 + round(8 * hover)), (x - 59, y - 7 + round(9 * hover)),
              (x - 66, y - 17 + round(9 * hover))]
    chain(image, marker[::-1])
    pen = PixelPen(image, (x, y), tilt)

    # A spired iron casing frames the moving eyelid, with glass set into its crown.
    pen.fill(INK, ((-32, -7), (-28, -20), (-22, -24), (-19, -34), (-14, -29), (-12, -24),
                   (-7, -26), (-3, -35), (1, -42), (5, -36), (10, -24), (15, -24),
                   (20, -32), (23, -26), (27, -21), (32, -14), (35, -5), (33, 8),
                   (26, 17), (21, 23), (14, 24), (10, 33), (2, 38), (-3, 31),
                   (-10, 27), (-22, 23), (-31, 13), (-34, 3)))
    pen.fill("#3f3048", ((-28, -8), (-24, -18), (-19, -21), (-18, -30), (-14, -25), (-13, -21),
                         (-7, -24), (-1, -34), (1, -39), (4, -35), (8, -23), (15, -20),
                         (20, -28), (24, -21), (27, -18), (30, -12), (32, -5),
                         (30, 7), (23, 16), (19, 20), (11, 22), (7, 31), (2, 34),
                         (-2, 28), (-11, 24), (-21, 20), (-28, 12), (-31, 2)))
    pen.fill("#735c71", ((-26, -8), (-22, -18), (-18, -20), (-17, -25), (-13, -18),
                         (-16, -13), (-21, -4), (-23, 8), (-27, 11), (-29, 2)), edge=INK)
    pen.fill("#867086", ((-13, -20), (-6, -20), (1, -36), (6, -25), (9, -19),
                         (17, -20), (20, -25), (24, -19), (22, -11), (14, -10),
                         (7, -15), (-4, -17), (-12, -13)), edge=INK)
    pen.fill("#403b56", ((-28, 12), (-19, 11), (-12, 17), (1, 20), (8, 16), (16, 13),
                         (23, 12), (21, 19), (12, 23), (6, 25), (2, 33), (-3, 26),
                         (-11, 24), (-22, 20)), edge=INK)
    pen.line("#c69c9c", ((-24, -11), (-22, -16), (-18, -19)), 2)
    pen.line("#d9acaa", ((-4, -20), (1, -33), (4, -29)), 2)
    pen.line("#a487a2", ((-21, 16), (-14, 19), (-9, 21)), 2)
    pen.line("#aa759f", ((-7, 23), (-1, 25), (2, 30), (4, 28)))
    pen.fill("#5b345b", ((-5, -22), (1, -28), (6, -22), (1, -17)), edge=INK)
    pen.fill(MAGENTA, ((-2, -22), (1, -25), (4, -22), (1, -20)))

    opening = round(3 * windup - 2 * hit)
    pen.fill(INK, ((-24, 2), (-18, -9 + opening), (-6, -15 + opening), (8, -15 + opening),
                   (20, -12), (27, -4), (28, 1), (20, 10), (9, 14), (-7, 13), (-18, 9)))
    pen.fill("#926194", ((-21, 1), (-15, -7 + opening), (-5, -12 + opening), (8, -12 + opening),
                         (19, -10), (24, -3), (25, 1), (17, 8), (8, 12), (-7, 10), (-17, 7)))
    pen.fill("#e2a8ec", ((-18, 0), (-13, -5 + opening), (-4, -8 + opening), (7, -10 + opening),
                         (16, -7), (22, -3), (19, 2), (10, 7), (1, 8), (-12, 5)))
    pen.fill("#f2cee9", ((-17, -1), (-10, -5 + opening), (1, -8 + opening), (6, -7 + opening),
                         (4, -3), (-4, 2), (-11, 2)))
    pupil = 6 + round(4 * hit)
    pen.fill("#d974d7" if hit > .65 else "#9851bd",
             ((pupil - 7, -4 + opening), (pupil - 2, -9 + opening), (pupil + 5, -7),
              (pupil + 9, -3), (pupil + 8, 4), (pupil + 3, 8), (pupil - 4, 7), (pupil - 7, 3)), edge="#593461")
    pen.fill("#231a36", ((pupil + 1, -8 + opening), (pupil + 4, -4), (pupil + 4, 2),
                         (pupil, 8), (pupil - 2, 3), (pupil - 2, -3)))
    pen.line(IVORY, ((pupil - 5, -4), (pupil - 2, -6)), 2)
    pen.line("#e889df", ((pupil + 1, 6), (pupil + 4, 4)))
    pen.line("#a46882", ((-19, 8), (-8, 13), (0, 15), (11, 14), (18, 10)), 2)
    if hit > .5:
        pen.fill("#814b91", ((26, -11), (31, -20), (33, -14), (31, -7),
                             (40, -9), (35, -3), (38, 1), (32, 3), (29, 9), (27, 4)), edge=INK)
        pen.line("#f2b9f0", ((27, 4), (32, -3), (29, -5), (32, -14)), 2)
        pen.line(MAGENTA, ((33, 1), (37, -1), (36, -2)))
    return image


def wraith_claw(image, pivot, angle):
    pen = PixelPen(image, pivot, angle)
    pen.fill(INK, ((-11, -6), (-5, -13), (5, -13), (12, -8), (21, -11), (26, -8),
                   (22, -4), (14, -2), (23, -3), (25, 0), (22, 4), (13, 5), (10, 9),
                   (9, 14), (5, 17), (2, 14), (4, 8), (-2, 10), (-8, 6), (-12, 2)))
    pen.fill("#625165", ((-8, -6), (-4, -9), (4, -10), (9, -6), (11, -1),
                         (9, 5), (4, 7), (-2, 7), (-7, 3)))
    pen.fill("#95818a", ((-6, -6), (-3, -9), (4, -9), (7, -6), (3, -3), (-4, -3)))
    pen.line("#c0a0a3", ((-7, -4), (-2, -7), (3, -6)), 2)
    pen.line("#ce7961", ((6, -5), (10, -3), (13, -3)), 2)
    pen.fill("#ceac98", ((12, -6), (20, -9), (23, -8), (20, -6), (14, -4)), edge="#7a4c57")
    pen.fill("#ceac98", ((13, 0), (20, -2), (23, 0), (21, 2), (13, 3)), edge="#7a4c57")
    pen.fill("#d6ad93", ((9, 6), (9, 11), (5, 14), (6, 9)))
    pen.line(GOLD, ((18, -7), (21, -8)))


def scarlet_wraith(size, motion, frame, pivot):
    image = Image.new("RGBA", size)
    phase = 2 * pi * frame / 16
    hit = strike(frame, 7) if motion == "attack" else 0
    windup = anticipation(frame, 7) if motion == "attack" else 0
    hover = sin(phase) if motion == "walk" else sin(2 * pi * frame / 15)
    x = pivot[0] + round(2 * cos(phase)) if motion == "walk" else pivot[0] + 2 + round(12 * hit - 6 * windup)
    y = pivot[1] - 42 + round(4 * hover - 6 * windup + 6 * hit)
    sway = round(6 * sin(phase + .9)) if motion == "walk" else round(7 * hover - 9 * hit)
    pen = PixelPen(image, (x, y), -.05 * hover + .15 * hit - .14 * windup)

    # Draw the frayed mantle behind the cuirass so the clasp and metal panels stay solid.
    pen.fill(INK, ((-23, -17), (-9, -20), (9, -18), (19, -7), (16, 8), (6, 17), (-3, 23),
                   (-4 + sway, 32), (-19 + sway, 28), (-22 + sway, 38), (-32 + sway, 33),
                   (-46 + sway, 37), (-41 + sway, 28), (-58 + sway, 32), (-51 + sway, 21),
                   (-40 + sway, 17), (-35, 1)))
    pen.fill("#602b40", ((-21, -14), (-10, -17), (7, -14), (15, -6), (14, 6), (3, 17), (-6, 22),
                         (-7 + sway, 29), (-19 + sway, 25), (-23 + sway, 34), (-31 + sway, 30),
                         (-41 + sway, 33), (-38 + sway, 25), (-53 + sway, 28), (-48 + sway, 23),
                         (-38 + sway, 19), (-32, 0)))
    pen.fill("#963a51", ((-22, -13), (-11, -14), (6, -12), (4, -6), (-4, -2), (-13, 5),
                         (-19, 17), (-28 + sway, 24), (-35 + sway, 24), (-37 + sway, 30),
                         (-44 + sway, 26), (-39 + sway, 21), (-32, 11), (-25, -3)))
    pen.fill("#c4525c", ((-24, -9), (-15, -13), (-7, -10), (-11, -4), (-20, 1), (-25, 11),
                         (-34 + sway, 23), (-39 + sway, 24), (-34 + sway, 17), (-30, 8)))
    pen.line("#eb7a69", ((-29, 5), (-25, -4), (-16, -9)), 2)
    pen.line("#d86464", ((-41 + sway, 23), (-34 + sway, 20), (-31, 15)), 2)
    pen.line("#c35160", ((-25, 10), (-21 + sway, 18), (-24 + sway, 31)), 2)
    pen.line("#ac4657", ((-12, 11), (-10, 17), (-14 + sway, 23), (-9 + sway, 27)), 2)

    pen.fill(INK, ((-24, -15), (-16, -22), (-6, -21), (6, -23), (20, -17), (24, -7), (21, 9),
                   (12, 16), (2, 17), (-8, 12), (-13, 6), (-24, 2), (-20, -7)))
    pen.fill("#4e3f56", ((-19, -14), (-13, -19), (-5, -17), (5, -20), (17, -15), (21, -6),
                         (18, 7), (10, 13), (3, 14), (-5, 9), (-10, 2), (-21, 0)))
    pen.fill("#776275", ((-19, -13), (-13, -18), (-6, -16), (-9, -11), (-7, -5), (-15, -1),
                         (-20, -2), (-16, -8)))
    pen.fill("#64566c", ((-4, -14), (5, -17), (14, -14), (17, -9), (11, -3), (2, -4), (-3, -8)))
    pen.line("#bd938e", ((-18, -13), (-13, -16), (-9, -15)), 2)
    pen.fill("#9f4f5d", ((4, -1), (10, -7), (16, -6), (17, -1), (13, 4), (6, 7), (1, 4)), edge=INK)
    pen.line("#eb906a", ((6, 1), (10, -3), (13, -4)), 2)
    pen.line("#624659", ((-8, 4), (-3, 8), (1, 8), (6, 11), (10, 10)), 2)

    pen.fill(INK, ((-14, -21), (-15, -30), (-11, -37), (-12, -44), (-7, -41), (-2, -44),
                   (4, -49), (9, -52), (15, -46), (21, -44), (27, -36), (31, -31), (28, -27),
                   (32, -22), (28, -17), (26, -10), (17, -9), (12, -12), (6, -11),
                   (-2, -13), (-10, -17)))
    pen.fill("#722d45", ((-12, -22), (-12, -30), (-9, -36), (-10, -40), (-6, -38), (-2, -42),
                         (6, -46), (9, -49), (13, -45), (20, -41), (26, -34), (28, -31),
                         (21, -30), (13, -37), (6, -37), (-1, -31), (-2, -23), (-6, -16)))
    pen.fill("#ad4051", ((-10, -32), (-4, -39), (4, -44), (9, -46), (12, -43), (7, -42),
                         (-1, -37), (-5, -33), (-6, -25), (-10, -22)))
    pen.line("#e56a61", ((-6, -36), (-1, -41), (6, -44), (9, -46)), 2)
    pen.fill("#c2a19c", ((8, -36), (16, -36), (23, -32), (24, -28), (29, -24), (28, -21),
                         (24, -19), (24, -15), (19, -12), (13, -14), (10, -19), (4, -21),
                         (3, -28)), edge=INK)
    pen.fill("#e4c1a8", ((8, -34), (15, -34), (20, -31), (18, -28), (12, -28), (7, -25),
                         (5, -27)))
    pen.fill("#a17d83", ((11, -22), (16, -23), (20, -20), (23, -20), (22, -15), (18, -14),
                         (14, -16)))
    pen.fill(INK, ((11, -28), (15, -29), (22, -29), (23, -27), (20, -25), (15, -24), (12, -25)))
    pen.line("#ffc57a", ((15, -27), (20, -27), (22, -28)), 2)
    pen.line(INK, ((20, -22), (22, -21), (25, -21)), 2)
    pen.line("#e9bc9f", ((16, -20), (16, -18)))
    pen.line("#e9bc9f", ((19, -19), (19, -17)))
    pen.line("#e9bc9f", ((22, -19), (22, -17)))

    wrist_x, wrist_y = 27 + round(12 * hit - 8 * windup), 3 + round(3 * hit - 11 * windup)
    pen.line(INK, ((12, -5), (21, 1), (wrist_x, wrist_y)), 12)
    pen.line("#57465c", ((13, -5), (21, 2), (wrist_x, wrist_y)), 8)
    pen.line("#b36d6d", ((13, -6), (21, 0), (wrist_x, wrist_y - 2)), 2)
    pen.fill(INK, ((6, -11), (10, -18), (15, -21), (21, -15), (27, -12),
                   (27, -5), (20, 1), (12, 0), (7, -5)))
    pen.fill("#6e5668", ((8, -11), (12, -17), (15, -18), (19, -14), (24, -11),
                         (24, -6), (19, -2), (12, -2), (9, -6)))
    pen.fill("#a28288", ((10, -11), (13, -16), (16, -17), (20, -13), (16, -11), (12, -6)))
    pen.line("#d79988", ((12, -14), (15, -16), (18, -14)), 2)
    wraith_claw(image, pen.points(((wrist_x, wrist_y),))[0], -.29 * windup + .17 * hit)
    return image


MONSTERS = {
    "castle-eye": ("25-castle-eye", "사슬 눈알", "사슬 돌진", 13, 15, 8, chain_eye),
    "castle-wraith": ("26-castle-wraith", "붉은 망령", "발톱 할퀴기", 15, 16, 7, scarlet_wraith),
}


def profile_manifest(folder, name, action, walk_fps, attack_fps, impact):
    root = f"asset/pixel/character/monster"
    return {
        "name": name,
        "folder": folder,
        "action": action,
        "walk_fps": walk_fps,
        "attack_fps": attack_fps,
        "impact_frame": impact,
        "walk_loop": True,
        "attack_loop": False,
        "connected_pose_atlas": True,
        "pose_atlas": f"{root}/icon/source/{folder}/pose-atlas.png",
        "walk_sheet": f"{root}/main/{folder}/side/walk-sheet-fine.png",
        "attack_sheet": f"{root}/main/{folder}/side/attack-sheet-fine.png",
    }


def write_preview(animations, profiles):
    image = Image.new("RGBA", (986, 430), "#231c2d")
    pen = ImageDraw.Draw(image)
    font = ImageFont.truetype("C:/Windows/Fonts/malgunbd.ttf", 16)
    for index, (key, (walk, attack)) in enumerate(animations.items()):
        top = 214 * index
        info = profiles[key]
        impact = info["impact_frame"]
        pen.text((12, top + 9), info["name"], fill="#f4dac7", font=font)
        picks = (("비행", walk[0]), ("비행", walk[5]), ("비행", walk[10]),
                 ("준비", attack[impact - 4]), ("공격", attack[impact]), ("복귀", attack[13]))
        for column, (label, pose) in enumerate(picks):
            left = 11 + column * 162
            pen.rectangle((left, top + 33, left + 153, top + 184), fill="#393246", outline="#66526c")
            image.alpha_composite(pose, (left - 3, top + 29))
            pen.text((left + 3, top + 187), label, fill="#d8c2d4", font=font)
    image.convert("RGB").save(OUT / "castle-fliers-preview.png")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="install the generated atlases")
    args = parser.parse_args()
    metadata_path = ROOT / "metadata/character/monster-motion.json"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    target = ROOT / "game" if args.apply else OUT
    OUT.mkdir(parents=True, exist_ok=True)
    size = tuple(value // 2 for value in metadata["frame_size"])
    pivot = tuple(value // 2 for value in metadata["pivot"])
    columns, count = metadata["columns"], metadata["frame_count"]
    animations, entries = {}, {}
    for key, (*profile, painter) in MONSTERS.items():
        entry = profile_manifest(*profile)
        entries[key] = entry
        poses = []
        for motion in ("walk", "attack"):
            frames = [painter(size, motion, idx, pivot) for idx in range(count)]
            bounds = [pose.getchannel("A").getbbox() for pose in frames]
            if any(not box or box[0] < 3 or box[1] < 3 or box[2] > size[0] - 3 or box[3] > size[1] - 3
                   for box in bounds):
                raise ValueError(f"{key} {motion} artwork crops: {bounds}")
            if len({frame.tobytes() for frame in frames}) < 12:
                raise ValueError(f"{key} {motion} needs at least twelve distinct poses")
            if motion == "attack" and frames[0].tobytes() != frames[-1].tobytes():
                raise ValueError(f"{key} attack must return to its ready pose")
            path = target / entry[f"{motion}_sheet"]
            path.parent.mkdir(parents=True, exist_ok=True)
            pack(frames, columns, tuple(metadata["frame_size"])).save(path, optimize=True)
            poses.append(frames)
        path = target / entry["pose_atlas"]
        path.parent.mkdir(parents=True, exist_ok=True)
        pack(poses[0] + poses[1], columns, size).save(path, optimize=True)
        animations[key] = poses
    if args.apply:
        metadata["monsters"].update(entries)
        metadata_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_preview(animations, entries)


if __name__ == "__main__":
    main()
