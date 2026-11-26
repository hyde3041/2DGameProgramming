"""Paint and pack the seed splitters' connected animations on the native pixel grid."""

import argparse
import json
from math import cos, pi, sin
from pathlib import Path

from PIL import Image, ImageDraw

from build_cave_monster_sprites import pack


ROOT = Path(__file__).resolve().parents[1]
GAME = ROOT / "game"
OUT = ROOT / ".build/forest-monsters"
INK = "#17232c"
DEEP = "#25343a"
WOOD = "#584b40"
WOOD_LIGHT = "#97745a"
GOLD = "#edbd71"
FIRE = "#bd7357"
CREAM = "#fff0b3"
LEAF_DARK = "#294940"
LEAF = "#416b52"
LEAF_LIGHT = "#7f9f65"
LEAF_EDGE = "#b1be79"
VIOLET_DARK = "#3b425d"
VIOLET = "#666485"
VIOLET_LIGHT = "#9b8db0"
VIOLET_EDGE = "#c7aec4"


class Drawing:
    def __init__(self, image, offset=(0, 0)):
        self.image = image
        self.draw = ImageDraw.Draw(image)
        self.dx, self.dy = offset

    def polygon(self, color, points, *, edge=None):
        self.draw.polygon([(x + self.dx, y + self.dy) for x, y in points], fill=color, outline=edge)

    def line(self, color, points, width=1):
        self.draw.line([(x + self.dx, y + self.dy) for x, y in points], fill=color, width=width)


def leaf(draw, base, tip, width, *, pale=False):
    """Draw a cut-leaf outline and split the light around its central rib."""
    x, y = base
    along_x, along_y = tip[0] - x, tip[1] - y
    length = (along_x ** 2 + along_y ** 2) ** .5
    across_x, across_y = -along_y * width / length, along_x * width / length

    def path(coords):
        return [(round(x + t * along_x + s * across_x),
                 round(y + t * along_y + s * across_y)) for t, s in coords]

    draw.polygon(INK, path(((0, 0), (.23, -.67), (.48, -.97), (.58, -.70),
                            (.72, -.73), (1, 0), (.76, .59), (.59, .51),
                            (.45, .81), (.22, .57))))
    draw.polygon(LEAF_LIGHT if pale else LEAF, path((
        (.12, -.02), (.29, -.54), (.48, -.75), (.56, -.49), (.71, -.55), (.94, -.01),
        (.72, .25), (.56, .26), (.45, .52), (.29, .39))))
    draw.polygon(LEAF_EDGE if pale else LEAF_LIGHT, path((
        (.18, 0), (.42, -.64), (.53, -.43), (.72, -.46), (.93, -.02), (.60, -.17), (.43, -.12))))
    draw.line(LEAF_DARK, path(((.12, 0), (.44, -.06), (.73, -.08), (.87, -.03))), 2)
    draw.line(LEAF_EDGE if pale else LEAF_LIGHT, path(((.24, -.16), (.49, -.20), (.70, -.17))))
    for t in (.39, .62):
        draw.line(LEAF_DARK, path(((t, -.04), (t + .075, .30))))


def root_leg(draw, hip, foot, *, near, compact=False):
    hx, hy = hip
    fx, fy = foot
    thickness = (4 if compact else 6) if near else (3 if compact else 5)
    elbow_x = round((hx + fx) / 2) - (3 if near else 1)
    elbow_y = round((hy + fy) / 2)
    t = thickness
    draw.polygon(WOOD if near else LEAF_DARK, (
        (hx - t, hy), (hx + t, hy - 2), (elbow_x + t, elbow_y),
        (fx + t - 2, fy - 5), (fx + t + 5, fy - 3), (fx + t + 5, fy),
        (fx - t, fy), (fx - t - 2, fy - 3), (elbow_x - t, elbow_y + 2),
    ), edge=INK)
    if near:
        draw.line(WOOD_LIGHT, ((hx, hy + 2), (elbow_x + 1, elbow_y), (fx + 1, fy - 4)), 2)
        draw.line(LEAF, ((elbow_x - t + 2, elbow_y), (fx - t + 1, fy - 4)), 2)
        draw.line(GOLD, ((fx + 1, fy - 2), (fx + t + 2, fy - 2)))
    else:
        draw.line(LEAF, ((hx, hy + 2), (elbow_x + 1, elbow_y), (fx + 2, fy - 4)), 2)


def seed_pod(image, base, *, small=False, flex=0):
    """The purple shell opens just enough to expose one amber seed."""
    x, y = base
    draw = Drawing(image, base)
    if small:
        draw.line(INK, ((-2, 8), (-2, 0), (-6, -8), (flex - 2, -13)), 5)
        draw.line(LEAF_LIGHT, ((-2, 7), (-1, 0), (-5, -8), (flex - 2, -12)), 2)
        leaf(draw, (-3, -1), (-22, -14 + flex), 6)
        leaf(draw, (-4, 0), (12, -21), 6, pale=True)
    else:
        draw.line(INK, ((1, 16), (0, 8), (-2, -1), (flex, -14)), 7)
        draw.line(LEAF, ((1, 16), (0, 8), (-2, -1), (flex, -14)), 3)
        draw.line(LEAF_LIGHT, ((2, 13), (0, 7), (-1, -1), (flex + 1, -11)))
        leaf(draw, (-1, 4), (-23, -11 + flex), 6)
        leaf(draw, (0, 4), (19, -14), 7, pale=True)
    # The large shell seam and pale kernel repeat on the juvenile's one pod.
    shell = Drawing(image, (x + flex, y - (13 if small else 12)))
    shell.polygon(VIOLET_DARK, (
        (-13, 2), (-15, -4), (-14, -12), (-11, -17), (-6, -21), (-2, -24),
        (1, -29), (4, -22), (10, -19), (14, -14), (16, -7), (14, 2), (8, 8),
        (0, 11), (-8, 8)), edge=INK)
    shell.polygon(VIOLET, ((-12, 0), (-13, -9), (-9, -16), (-3, -21), (-1, -23),
                           (3, -20), (11, -15), (14, -7), (11, 3), (4, 8), (-5, 6)))
    shell.polygon(VIOLET_LIGHT, ((-11, -8), (-9, -14), (-4, -18), (-1, -19), (0, -13),
                                 (-3, -6), (-5, 2), (-9, -3)))
    shell.polygon(VIOLET_DARK, ((6, -17), (11, -12), (13, -5), (11, 2), (4, 7),
                                (3, 3), (7, -3), (8, -9)))
    shell.polygon(FIRE, ((0, -13), (4, -17), (7, -13), (7, -6), (3, 0), (-1, 3),
                         (-3, -3)), edge=VIOLET_DARK)
    shell.polygon(GOLD, ((1, -12), (4, -14), (6, -11), (5, -5), (1, 0), (-1, -2)))
    shell.line(CREAM, ((4, -12), (4, -8), (1, -4)), 2)
    shell.line(VIOLET_EDGE, ((-11, -9), (-7, -15), (-4, -17)), 2)
    shell.line(VIOLET_LIGHT, ((-7, 5), (-3, 7), (1, 7)))
    shell.line(VIOLET_EDGE, ((10, -11), (12, -8), (12, -5)))


def adult_body(draw):
    draw.polygon(DEEP, ((42, 93), (55, 86), (73, 84), (91, 86), (109, 94),
                        (117, 104), (115, 117), (101, 129), (78, 134), (55, 128),
                        (43, 119), (38, 106)), edge=INK)
    draw.polygon(LEAF, ((41, 103), (49, 94), (58, 90), (73, 89), (89, 91),
                        (105, 99), (113, 106), (103, 116), (90, 118), (83, 128),
                        (66, 127), (52, 121), (44, 114)))
    draw.polygon(WOOD, ((49, 116), (59, 119), (72, 120), (85, 115), (104, 111),
                        (102, 122), (90, 130), (73, 131), (56, 125)))
    draw.polygon(LEAF_DARK, ((48, 110), (58, 104), (70, 101), (79, 101), (88, 105),
                             (87, 110), (73, 114), (65, 121), (56, 118)))
    draw.polygon(LEAF_LIGHT, ((44, 102), (53, 95), (66, 92), (78, 93),
                              (66, 95), (57, 102), (50, 107)))
    draw.polygon(LEAF_LIGHT, ((71, 98), (80, 94), (88, 96), (98, 103),
                              (94, 106), (81, 101)))
    draw.line(LEAF_EDGE, ((52, 98), (60, 95), (66, 94)), 2)
    draw.line(WOOD_LIGHT, ((57, 122), (67, 126), (78, 126), (86, 122)), 2)
    draw.line(INK, ((54, 109), (64, 106), (72, 107), (77, 110)), 2)
    draw.line(GOLD, ((58, 106), (63, 104), (69, 104)), 2)
    draw.line(FIRE, ((70, 112), (75, 109), (78, 109)), 2)


def adult_face(draw, gape):
    jaw = Drawing(draw.image, (draw.dx, draw.dy + gape))
    jaw.polygon(WOOD, ((98, 105), (112, 104), (128, 109), (133, 113), (129, 120),
                       (119, 124), (107, 123), (98, 119)), edge=INK)
    jaw.polygon(WOOD_LIGHT, ((107, 113), (117, 115), (130, 112), (129, 117), (120, 121),
                             (110, 121)), edge=DEEP)
    jaw.line(GOLD, ((114, 118), (120, 119), (125, 116)))
    jaw.polygon(CREAM, ((121, 114), (123, 110), (126, 113)))
    if gape:
        draw.polygon(INK, ((102, 103), (131, 107), (129, 113 + gape), (116, 115 + gape), (101, 113)))
    draw.polygon(LEAF_DARK, ((87, 88), (103, 84), (114, 88), (122, 89), (132, 94),
                             (136, 99), (140, 103), (137, 110), (123, 114),
                             (110, 113), (100, 118), (91, 114), (86, 106)), edge=INK)
    draw.polygon(LEAF, ((91, 92), (104, 87), (113, 91), (122, 92), (130, 97),
                        (128, 100), (135, 103), (135, 107), (123, 110), (113, 108),
                        (101, 113), (93, 111), (90, 103)))
    draw.polygon(LEAF_LIGHT, ((92, 94), (102, 90), (111, 94), (119, 94), (128, 98),
                              (123, 102), (113, 99), (105, 101), (97, 102)))
    draw.line(LEAF_EDGE, ((95, 93), (102, 91), (109, 93)), 2)
    draw.polygon(INK, ((109, 101), (116, 98), (125, 100), (122, 106),
                       (117, 109), (112, 108), (109, 105)))
    draw.polygon(FIRE, ((113, 102), (119, 100), (124, 101), (121, 105),
                        (116, 107), (113, 106)))
    draw.polygon(GOLD, ((116, 102), (121, 101), (121, 103), (117, 106), (115, 105)))
    draw.line(CREAM, ((117, 103), (119, 102)), 2)
    draw.line(INK, ((127, 105), (132, 103), (136, 105)), 2)
    draw.polygon(CREAM, ((126, 110), (129, 109), (128, 115)))
    draw.polygon(GOLD, ((120, 111), (123, 110), (122, 114)))
    draw.line(LEAF_EDGE, ((94, 108), (97, 109), (101, 106)))


def split_bloom(size, motion, frame, pivot):
    image = Image.new("RGBA", size)
    phase = 2 * pi * frame / 16
    bite = strike(frame, 8) if motion == "attack" else 0.0
    windup = anticipation(frame, 8) if motion == "attack" else 0.0
    sway = round(2 * cos(phase)) if motion == "walk" else round(8 * bite - 5 * windup)
    bow = round(1.8 * cos(2 * phase)) if motion == "walk" else round(6 * bite + 4 * windup)
    ground = pivot[1] - 1

    for index, hip in enumerate((48, 76, 100)):
        step, lift = foot_motion(motion, phase, index, bite, windup)
        root_leg(Drawing(image), (hip + sway, 116 + bow), (hip + step + 3, ground - lift), near=False)
    body = Drawing(image, (sway, bow))
    leaf(body, (55, 105), (25, 95 - round(7 * bite)), 9)
    leaf(body, (53, 107), (27, 119), 8)
    bend = sin(phase) if motion == "walk" else sin(2 * pi * frame / 15)
    seed_pod(image, (55 + sway, 86 + bow), flex=round(-3 * bend - 5 * bite))
    adult_body(body)
    head = Drawing(image, (sway + round(2 * bite), bow))
    adult_face(head, round(7 * bite))
    seed_pod(image, (82 + sway, 78 + bow), flex=round(2 * bend + 6 * bite))
    for index, hip in enumerate((57, 88, 106)):
        step, lift = foot_motion(motion, phase, index + 1, bite, windup)
        root_leg(Drawing(image), (hip + sway, 119 + bow),
                 (hip + step - 2, ground - lift), near=True)
    leaf(body, (90, 118), (78, 129), 6)
    leaf(body, (53, 116), (42, 129), 5)
    return image


def sprout_body(draw, gape):
    draw.polygon(WOOD, ((59, 115), (70, 111), (82, 113), (91, 119), (90, 128),
                        (84, 136), (71, 137), (60, 133), (54, 126), (55, 119)), edge=INK)
    draw.polygon(LEAF, ((57, 120), (65, 115), (75, 114), (86, 119), (82, 127),
                        (75, 129), (65, 127), (59, 125)), edge=DEEP)
    draw.line(LEAF_LIGHT, ((59, 120), (65, 117), (73, 116)), 2)
    draw.line(WOOD_LIGHT, ((61, 130), (69, 133), (79, 132)), 2)
    jaw = Drawing(draw.image, (draw.dx, draw.dy + gape))
    jaw.polygon(WOOD_LIGHT, ((84, 124), (97, 121), (106, 124), (105, 130),
                             (99, 134), (87, 133)), edge=INK)
    draw.polygon(LEAF_DARK, ((69, 113), (78, 105), (93, 105), (101, 109), (106, 115),
                             (111, 118), (110, 124), (103, 128), (86, 130),
                             (76, 126), (69, 121)), edge=INK)
    draw.polygon(LEAF, ((75, 112), (81, 107), (93, 107), (101, 112), (105, 117),
                        (108, 119), (104, 125), (96, 126), (84, 126), (77, 121)))
    draw.polygon(LEAF_LIGHT, ((79, 112), (86, 108), (94, 109), (100, 112), (95, 113), (85, 116)))
    draw.line(LEAF_EDGE, ((78, 114), (84, 110), (89, 109)), 2)
    draw.polygon(INK, ((89, 115), (98, 113), (104, 116), (101, 121), (96, 123),
                       (91, 121)))
    draw.polygon(FIRE, ((92, 116), (98, 114), (102, 116), (99, 120), (94, 121)))
    draw.line(GOLD, ((95, 118), (98, 116), (100, 116)), 2)
    draw.line(CREAM, ((96, 117), (98, 116)))
    draw.polygon(CREAM, ((102, 125), (106, 123), (104, 128)))


def bloom_sprout(size, motion, frame, pivot):
    image = Image.new("RGBA", size)
    phase = 2 * pi * frame / 16
    bite = strike(frame, 7) if motion == "attack" else 0.0
    windup = anticipation(frame, 7) if motion == "attack" else 0.0
    sway = round(2 * cos(phase)) if motion == "walk" else round(11 * bite - 6 * windup)
    bow = -round(3 * abs(sin(phase))) if motion == "walk" else round(3 * windup - 4 * bite)
    ground = pivot[1] - 1
    body = Drawing(image, (sway, bow))
    leaf(body, (68, 118), (47, 103 + round(6 * bite)), 7)
    for index, hip in enumerate((65, 84)):
        step, lift = foot_motion(motion, phase, index, bite, windup, short=True)
        root_leg(Drawing(image), (hip + sway, 130 + bow),
                 (hip + step, ground - lift), near=False, compact=True)
    sprout_body(body, round(4 * bite))
    bend = sin(phase) if motion == "walk" else sin(2 * pi * frame / 15)
    seed_pod(image, (73 + sway, 117 + bow), small=True, flex=round(4 * bend + 5 * bite))
    for index, hip in enumerate((67, 90)):
        step, lift = foot_motion(motion, phase, index + 1, bite, windup, short=True)
        root_leg(Drawing(image), (hip + sway, 130 + bow),
                 (hip + step + 1, ground - lift), near=True, compact=True)
    return image


def strike(frame, impact):
    """Accelerate into contact and ease back over the remaining frames."""
    start, end = impact - 2, 15
    if not start <= frame <= end:
        return 0.0
    distance = (impact - frame) / (impact - start) if frame < impact else (frame - impact) / (end - impact)
    return cos(distance * pi / 2) ** 2


def anticipation(frame, impact):
    end = impact - 2
    return sin(frame * pi / end) if frame <= end else 0.0


def foot_motion(motion, phase, index, bite, windup, *, short=False):
    if motion == "attack":
        if index % 2:
            return round(9 * bite), round(2 * windup)
        return -round(3 * windup), 0
    cycle = phase + index * pi
    return round((6 if short else 8) * cos(cycle)), round(5 * max(0, sin(cycle)))


def make_preview(animations):
    panel = Image.new("RGBA", (912, 438), "#283947")
    draw = ImageDraw.Draw(panel)
    for row, (profile, (walk, attack)) in enumerate(animations.items()):
        top = row * 219
        draw.text((13, top + 12), profile, fill="#e1e8df")
        for column, (state, frame) in enumerate((
                ("walk", walk[0]), ("walk", walk[4]), ("walk", walk[8]),
                ("attack", attack[4]), ("attack", attack[7 if row else 8]), ("attack", attack[13]))):
            x = 150 * column + 8
            draw.rectangle((x, top + 36, x + 145, top + 191), fill="#354b53")
            panel.alpha_composite(frame, (x - 7, top + 33))
            draw.text((x + 6, top + 197), state, fill="#d1ded5")
    panel.convert("RGB").save(OUT / "forest-monster-preview.png")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="save the verified atlases in game assets")
    args = parser.parse_args()
    metadata = json.loads((ROOT / "metadata/character/monster-motion.json").read_text(encoding="utf8"))
    size = tuple(value // 2 for value in metadata["frame_size"])
    pivot = tuple(value // 2 for value in metadata["pivot"])
    columns, count = metadata["columns"], metadata["frame_count"]
    OUT.mkdir(parents=True, exist_ok=True)
    animations = {}
    for profile, painter in (("split-bloom", split_bloom), ("bloom-sprout", bloom_sprout)):
        monster = metadata["monsters"][profile]
        poses = []
        for motion in ("walk", "attack"):
            images = [painter(size, motion, frame, pivot) for frame in range(count)]
            bounds = [image.getchannel("A").getbbox() for image in images]
            if any(not box or box[0] < 4 or box[1] < 4 or box[2] > size[0] - 4
                   or box[3] != pivot[1] for box in bounds):
                raise ValueError(f"{profile}: {motion} frame crops or misses the foot line: {bounds}")
            if len({image.tobytes() for image in images}) < 12:
                raise ValueError(f"{profile}: {motion} needs at least 12 distinct poses")
            if motion == "attack" and images[0].tobytes() != images[-1].tobytes():
                raise ValueError(f"{profile}: {motion} does not return to the ready pose")
            target = (GAME if args.apply else OUT) / monster[f"{motion}_sheet"]
            target.parent.mkdir(parents=True, exist_ok=True)
            pack(images, columns, tuple(metadata["frame_size"])).save(target, optimize=True)
            poses.append(images)
        source = (GAME if args.apply else OUT) / monster["pose_atlas"]
        source.parent.mkdir(parents=True, exist_ok=True)
        pack(poses[0] + poses[1], columns, size).save(source, optimize=True)
        animations[profile] = poses
    make_preview(animations)


if __name__ == "__main__":
    main()
