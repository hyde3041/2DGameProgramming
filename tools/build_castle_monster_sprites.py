"""Draw the castle encounters' connected pixel poses and pack their runtime atlases."""

import argparse
import json
from math import cos, pi, sin
from pathlib import Path

from PIL import Image, ImageDraw

from build_cave_monster_sprites import pack
from build_forest_monster_sprites import anticipation, strike


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / ".build/castle-enemies"
INK = "#191b2b"
DARK = "#252638"
PLUM = "#402e4a"
VIOLET = "#675478"
LILAC = "#a79ab4"
STEEL = "#555872"
METAL = "#838599"
ICE = "#b2eee2"
TEAL = "#6da6aa"
WINE = "#4e223d"
RED = "#852e48"
SCARLET = "#c64a55"
GOLD = "#df9d60"
AMBER = "#f2bf7b"
PALE = "#ffedb9"


class PixelPen:
    def __init__(self, image, offset=(0, 0), angle=0):
        self.draw = ImageDraw.Draw(image)
        self.x, self.y = offset
        self.cosine, self.sine = cos(angle), sin(angle)

    def points(self, coordinates):
        return [(round(self.x + x * self.cosine - y * self.sine),
                 round(self.y + x * self.sine + y * self.cosine)) for x, y in coordinates]

    def fill(self, color, coordinates, *, edge=None):
        self.draw.polygon(self.points(coordinates), fill=color, outline=edge)

    def line(self, color, coordinates, width=1):
        self.draw.line(self.points(coordinates), fill=color, width=width)


def imp_wing(image, joint, angle, *, far=False):
    wing = PixelPen(image, joint, angle)
    wing.fill(INK, ((4, 9), (-4, -5), (-19, -21), (-35, -29), (-46, -28), (-48, -21),
                    (-40, -16), (-43, -6), (-33, -10), (-38, 4), (-26, -1), (-23, 15),
                    (-13, 7), (-6, 18), (-1, 14), (5, 16)))
    wing.fill("#443347" if far else "#5e2f44",
              ((1, 7), (-6, -4), (-21, -21), (-36, -26), (-44, -25), (-38, -19),
               (-39, -11), (-30, -12), (-33, 0), (-24, -4), (-21, 11), (-12, 3),
               (-7, 13), (-1, 10), (3, 11)))
    wing.fill("#62384e" if far else "#a43e58",
              ((-34, -22), (-24, -19), (-13, -10), (-17, -6), (-28, -6),
               (-27, -14), (-34, -13)))
    wing.fill("#53324b" if far else "#82304a",
              ((-21, -2), (-16, -5), (-9, 3), (-13, 3), (-20, 10)))
    wing.fill("#724256" if far else "#c85060",
              ((-15, -8), (-12, -9), (-3, -1), (2, 8), (-4, 10), (-6, 4), (-10, 0)))
    wing.line("#272336", ((-44, -25), (-30, -19), (-16, -8), (-6, 4), (-1, 12)), 3)
    wing.line("#826b83" if far else "#bc8c9a",
              ((-45, -26), (-35, -25), (-22, -21), (-10, -11), (-4, -4)))
    if not far:
        wing.line("#ee826e", ((-36, -20), (-28, -18), (-24, -14)), 2)
        wing.line("#e37978", ((-22, 3), (-21, -1), (-18, -4)))
        wing.line("#b9606b", ((-13, -6), (-15, -3), (-12, 0), (-10, 0)))
    wing.fill("#777083" if not far else "#514760", ((-45, -27), (-44, -24), (-39, -22),
              (-38, -18), (-47, -21)), edge=INK)
    wing.line("#c4a2af" if not far else "#75617b", ((-45, -25), (-43, -24)))


def imp(size, motion, frame, pivot):
    image = Image.new("RGBA", size)
    phase = 2 * pi * frame / 16
    dive = strike(frame, 7) if motion == "attack" else 0
    retreat = anticipation(frame, 7) if motion == "attack" else 0
    dx = pivot[0] - 77 + (round(2 * cos(phase)) if motion == "walk" else round(13 * dive - 7 * retreat))
    dy = pivot[1] - 143 + (round(4 * sin(phase)) if motion == "walk" else round(9 * dive - 7 * retreat))
    angle = .43 * cos(phase) if motion == "walk" else .55 * retreat - .29 * dive + .08 * sin(2 * pi * frame / 15)
    pen = PixelPen(image, (dx, dy))

    imp_wing(image, (72 + dx, 94 + dy), .24 - angle, far=True)
    tail = ((65, 113), (55, 119), (44, 120), (31, 114), (26, 106))
    pen.line(INK, tail, 8)
    pen.line("#4f405c", tail, 5)
    pen.line("#90788d", ((42, 117), (34, 113), (29, 107)))
    pen.fill("#493b52", ((21, 98), (32, 101), (30, 107), (33, 111), (26, 112), (23, 108)),
             edge=INK)
    pen.fill("#ae5f6f", ((23, 100), (29, 102), (27, 105), (24, 105)))
    pen.fill(INK, ((57, 100), (63, 94), (71, 90), (86, 89), (99, 98), (98, 114),
                   (86, 125), (73, 128), (61, 123), (57, 115)))
    pen.fill("#423746", ((61, 102), (67, 96), (79, 92), (90, 94), (95, 100), (94, 111),
                        (83, 120), (71, 124), (62, 119)))
    pen.fill("#646074", ((65, 101), (69, 97), (78, 94), (83, 95), (82, 100), (72, 108), (65, 107)),
             edge=INK)
    pen.fill("#6a5467", ((74, 113), (83, 107), (94, 105), (92, 114), (84, 119), (78, 120)),
             edge=INK)
    pen.line("#b29aa6", ((83, 109), (89, 107), (93, 107)), 2)
    pen.line("#a08493", ((70, 99), (76, 95), (80, 95)))
    pen.line("#d3786b", ((72, 107), (76, 107), (77, 111)), 2)
    pen.fill(INK, ((68, 120), (75, 121), (81, 127), (79, 133), (72, 136), (66, 132)))
    pen.fill("#575266", ((70, 122), (74, 122), (78, 126), (75, 131), (70, 132)))
    pen.fill("#d49875", ((72, 132), (76, 129), (80, 130), (77, 135)), edge=INK)

    head = PixelPen(image, (92 + dx + round(4 * dive), 91 + dy), .16 * dive)
    head.fill(INK, ((-16, 3), (-18, -12), (-12, -21), (-2, -24), (11, -22), (17, -12),
                    (19, -6), (27, -2), (31, 5), (29, 11), (23, 16), (14, 20), (4, 20),
                    (-3, 14), (-12, 12)))
    head.fill("#645063", ((-14, 2), (-15, -10), (-9, -18), (-1, -21), (9, -19), (15, -11),
                         (17, -5), (25, 0), (28, 4), (27, 10), (20, 14), (13, 18), (5, 17),
                         (-1, 12), (-11, 10)))
    head.fill("#8f7988", ((-11, -8), (-8, -15), (-1, -19), (7, -18), (11, -14), (9, -10),
                         (-2, -9), (-7, -4)))
    head.fill("#3c3247", ((-10, 4), (-4, -2), (14, -9), (19, -5), (22, 0), (26, 1),
                         (28, 4), (24, 8), (17, 7), (9, 12), (-1, 11)))
    head.fill(INK, ((-1, 0), (8, -6), (18, -7), (17, 2), (13, 6), (4, 7), (0, 4)))
    head.fill("#fba05a", ((4, 1), (9, -2), (16, -4), (15, 1), (12, 4), (7, 5)))
    head.line("#ffdf95", ((9, 1), (14, -1)), 2)
    head.line("#d69079", ((19, 1), (22, 0), (26, 2)))
    head.fill("#5a4755", ((8, 12), (23, 8), (28, 7), (25, 11), (19, 16), (10, 17)), edge=INK)
    head.fill("#d4b79d", ((21, 10), (24, 10), (22, 14)), edge=INK)
    head.line("#ad8593", ((5, 13), (9, 15), (15, 15)))
    head.fill(INK, ((-13, -8), (-20, -16), (-25, -28), (-24, -35), (-19, -31), (-17, -22),
                    (-9, -19), (-5, -13)))
    head.fill("#64576b", ((-23, -31), (-20, -26), (-17, -19), (-10, -16), (-11, -12),
                         (-17, -15), (-20, -21)))
    head.line("#b89aa2", ((-23, -30), (-21, -25), (-17, -20)), 2)
    head.fill(INK, ((-1, -18), (0, -25), (5, -34), (10, -28), (10, -22), (16, -16), (6, -15)))
    head.fill("#9a7686", ((2, -23), (5, -30), (8, -27), (8, -22), (11, -18), (5, -17)))
    head.line("#d4a9ad", ((3, -24), (5, -28), (6, -26)))
    head.line("#997482", ((-11, -8), (-13, -3), (-11, 2)), 2)
    imp_wing(image, (65 + dx, 103 + dy), -angle, far=False)

    talon_shift = round(7 * dive - 3 * retreat)
    pen.fill(INK, ((81, 111), (92, 110), (97 + talon_shift, 116), (100 + talon_shift, 116),
                   (100 + talon_shift, 121), (96 + talon_shift, 125), (92 + talon_shift, 123),
                   (89, 129), (84, 125), (82, 120)))
    pen.fill("#66536a", ((85, 113), (91, 112), (96 + talon_shift, 117), (96 + talon_shift, 120),
                         (91, 122), (86, 120)))
    pen.line("#c195a6", ((87, 114), (91, 114), (94 + talon_shift, 116)), 2)
    pen.fill("#e6ab82", ((95 + talon_shift, 119), (99 + talon_shift, 117),
                         (98 + talon_shift, 122), (95 + talon_shift, 124)), edge=INK)
    return image


def boot(image, hip, foot, *, near, red=False):
    x, y = hip
    end, ground = foot
    knee = round((x + end) / 2) + 2
    pen = PixelPen(image)
    pen.fill(DARK if not near else PLUM if red else STEEL,
             ((x - 8, y), (x + 8, y), (knee + 7, y + 13), (end + 6, ground - 7),
              (end + 13, ground - 5), (end + 14, ground - 1), (end + 12, ground),
              (end - 9, ground), (end - 10, ground - 3), (knee - 9, y + 13)), edge=INK)
    pen.fill((RED if red else METAL) if near else PLUM,
             ((x - 6, y + 2), (x + 4, y + 2), (knee + 4, y + 12), (knee - 2, y + 20),
              (end - 5, ground - 5), (end - 7, ground - 9), (knee - 5, y + 12)))
    pen.line(WINE if red else DARK, ((knee - 6, y + 14), (knee + 4, y + 13)), 2)
    pen.line(GOLD if red and near else LILAC if near else VIOLET,
             ((end - 5, ground - 5), (end + 4, ground - 6), (end + 10, ground - 4)), 2)
    pen.line(INK, ((end - 8, ground - 2), (end + 12, ground - 2)))


def walk_feet(frame, motion, dive, retreat, *, stride):
    phase = 2 * pi * frame / 16
    if motion == "walk":
        step = round(stride * cos(phase))
        return (step, round(5 * max(0, sin(phase)))), (-step, round(5 * max(0, -sin(phase))))
    return (round(7 * dive), round(4 * retreat)), (-round(5 * retreat), 0)


def knight_helmet(pen):
    pen.fill(DARK, ((59, 80), (56, 70), (53, 57), (56, 46), (60, 51), (65, 56),
             (78, 51), (88, 53), (94, 59), (98, 71), (91, 86), (72, 88)), edge=INK)
    pen.fill(STEEL, ((56, 53), (62, 61), (68, 57), (78, 53), (87, 55), (91, 60),
             (95, 67), (92, 72), (78, 77), (61, 71)))
    pen.fill(METAL, ((59, 62), (68, 58), (79, 54), (86, 57), (83, 63), (76, 66), (65, 66)))
    pen.fill(VIOLET, ((65, 73), (78, 76), (94, 67), (95, 72), (88, 84), (74, 86), (67, 81)))
    pen.line(INK, ((73, 72), (82, 68), (92, 67), (95, 69)), 4)
    pen.line(ICE, ((76, 72), (83, 70), (91, 69)), 2)
    pen.line(TEAL, ((80, 73), (90, 71)))
    pen.line(LILAC, ((60, 60), (69, 56), (78, 53)), 2)
    pen.line(METAL, ((71, 82), (84, 83), (91, 77)), 2)
    pen.line(DARK, ((83, 77), (87, 80)), 2)


def knight_shield(image, arm, angle):
    shield = PixelPen(image, arm, angle)
    shield.fill(DARK, ((-18, -16), (-10, -25), (4, -28), (18, -20), (22, -8), (20, 8),
                (12, 24), (0, 32), (-11, 26), (-18, 16), (-21, 2)), edge=INK)
    shield.fill(METAL, ((-17, -15), (-8, -23), (4, -26), (16, -19), (20, -9), (18, 7),
                (11, 22), (0, 29), (-10, 23), (-17, 14), (-19, 1)), edge=INK)
    shield.fill(PLUM, ((-14, -14), (-8, -20), (4, -23), (13, -17), (17, -8), (15, 6),
              (10, 20), (0, 26), (-9, 20), (-15, 12), (-16, 2)), edge=DARK)
    shield.fill(STEEL, ((-13, -13), (-7, -19), (4, -21), (7, -16), (3, -10),
              (-2, -3), (-13, 4), (-15, 0)))
    shield.fill(VIOLET, ((4, -19), (10, -17), (15, -8), (13, 4), (6, 17), (0, 23), (-3, 18),
              (5, 6), (9, -7)))
    shield.line(LILAC, ((-14, -14), (-6, -21), (4, -24)), 2)
    shield.line(INK, ((9, 14), (13, 9), (14, 4)), 2)
    shield.fill(DARK, ((-8, -3), (0, -12), (10, -4), (9, 5), (0, 13), (-7, 6)), edge=INK)
    shield.fill(TEAL, ((-5, -2), (0, -8), (7, -3), (6, 4), (0, 9), (-4, 4)))
    shield.fill(ICE, ((-3, -1), (0, -6), (3, -2), (1, 4), (-1, 5)))
    for x, y in ((0, -22), (-15, 0), (15, -2), (0, 25)):
        shield.line(PALE, ((x, y), (x + 1, y + 1)))


def knight(size, motion, frame, pivot):
    image = Image.new("RGBA", size)
    phase = 2 * pi * frame / 16
    swing = strike(frame, 8) if motion == "attack" else 0
    windup = anticipation(frame, 8) if motion == "attack" else 0
    x = round(2 * sin(phase)) if motion == "walk" else round(8 * swing - 5 * windup)
    y = round(cos(2 * phase)) if motion == "walk" else round(3 * swing + 3 * windup)
    near, far = walk_feet(frame, motion, swing, windup, stride=9)
    ground = pivot[1] - 1
    boot(image, (64 + x, 114 + y), (61 + far[0], ground - far[1]), near=False)
    boot(image, (82 + x, 114 + y), (85 + near[0], ground - near[1]), near=True)
    pen = PixelPen(image, (x, y))
    pen.fill(PLUM, ((57, 75), (65, 72), (81, 74), (89, 83), (90, 109),
             (85, 121), (70, 125), (53, 119), (48, 105), (48, 89)), edge=INK)
    pen.fill(STEEL, ((51, 90), (59, 81), (73, 78), (84, 85), (86, 101), (79, 111),
             (66, 112), (53, 107)))
    pen.fill(METAL, ((53, 89), (61, 82), (73, 80), (79, 85), (74, 95), (62, 98), (54, 95)))
    pen.fill(DARK, ((56, 105), (68, 108), (82, 104), (89, 112), (85, 118), (68, 122), (54, 118)), edge=INK)
    pen.line(VIOLET, ((55, 115), (69, 117), (84, 113)), 2)
    pen.line(LILAC, ((58, 89), (67, 85), (74, 85)), 2)
    pen.fill(TEAL, ((64, 102), (68, 96), (75, 97), (76, 101), (70, 105)), edge=DARK)
    knight_helmet(pen)
    pen.fill(PLUM, ((53, 84), (59, 82), (63, 91), (60, 104), (53, 110), (45, 107), (47, 95)), edge=INK)
    pen.fill(METAL, ((50, 91), (54, 86), (60, 89), (60, 97), (56, 100), (48, 99)))
    pen.line(VIOLET, ((50, 103), (54, 105), (57, 102)), 2)

    hand = (95 + x + round(9 * swing), 103 + y - round(4 * windup))
    pen.line(INK, ((81, 87), (92, 96), (hand[0] - x, hand[1] - y)), 11)
    pen.line(STEEL, ((82, 87), (92, 97), (hand[0] - x, hand[1] - y)), 7)
    tilt = (-.13 * cos(phase) if motion == "walk" else .39 * swing - .45 * windup)
    knight_shield(image, hand, tilt)
    return image


def crown_mask(pen):
    # Paired horn tips read above the cape and the hanging jaw plates frame the ember visor.
    pen.fill(WINE, ((59, 59), (52, 52), (46, 38), (43, 30), (45, 23), (52, 34), (62, 41),
             (70, 44), (75, 49), (69, 58)), edge=INK)
    pen.fill(SCARLET, ((45, 26), (50, 35), (61, 43), (69, 45), (72, 50), (66, 53), (57, 50), (50, 40)))
    pen.line(AMBER, ((46, 29), (50, 37), (56, 42)), 2)
    pen.fill(RED, ((85, 47), (94, 39), (99, 27), (101, 20), (105, 29), (105, 39),
             (101, 50), (93, 56)), edge=INK)
    pen.fill(SCARLET, ((101, 24), (103, 30), (102, 42), (98, 49), (92, 52), (91, 49), (97, 41)))
    pen.line(GOLD, ((101, 25), (102, 33), (99, 39)), 2)
    pen.fill(PLUM, ((65, 52), (72, 42), (80, 46), (83, 37), (89, 43), (98, 46), (104, 53),
             (105, 64), (101, 76), (90, 83), (77, 80), (67, 70)), edge=INK)
    pen.fill(METAL, ((68, 54), (73, 46), (81, 50), (85, 41), (90, 46), (96, 49), (102, 55),
              (101, 60), (89, 63), (78, 60), (73, 67), (68, 63)))
    pen.fill(GOLD, ((73, 48), (79, 52), (83, 52), (85, 42), (90, 47), (96, 49),
             (99, 52), (92, 52), (87, 49), (85, 56), (79, 55)), edge=WINE)
    pen.fill(VIOLET, ((75, 69), (84, 65), (99, 59), (104, 59), (103, 66), (97, 75),
              (90, 79), (79, 77)), edge=INK)
    pen.line(INK, ((81, 67), (88, 64), (99, 61)), 4)
    pen.line(SCARLET, ((83, 68), (91, 64), (99, 62)), 2)
    pen.line(PALE, ((89, 65), (94, 63)), 2)
    pen.line(LILAC, ((78, 74), (85, 76), (93, 74), (99, 69)), 2)
    pen.line(GOLD, ((87, 75), (86, 80)), 2)


def overlord_blade(image, wrist, angle):
    blade = PixelPen(image, wrist, angle)
    blade.fill(DARK, ((-3, 16), (-5, 4), (-14, -1), (-15, -8), (-9, -11), (-7, -5),
                (-5, -14), (-12, -25), (-13, -36), (-7, -49), (5, -58), (9, -55),
                (8, -39), (3, -24), (7, -13), (11, -5), (16, -9), (18, -2), (14, 4),
                (4, 6), (4, 16), (1, 19)), edge=INK)
    blade.fill(RED, ((-4, -11), (-4, -17), (-10, -27), (-11, -36), (-6, -47), (5, -55),
               (7, -53), (6, -40), (1, -25), (4, -15), (8, -8), (2, -9)))
    blade.fill(SCARLET, ((-7, -26), (-8, -36), (-3, -46), (5, -52), (4, -38),
                   (-2, -26), (-1, -20)))
    blade.line(AMBER, ((5, -55), (6, -47), (4, -38), (0, -29)), 2)
    blade.line(GOLD, ((-10, -8), (-5, -3), (4, 0), (14, -3)), 3)
    blade.fill(WOOD_GOLD, ((-2, 3), (3, 4), (3, 15), (1, 17), (-2, 15)), edge=INK)


WOOD_GOLD = "#926044"


def overlord(size, motion, frame, pivot):
    image = Image.new("RGBA", size)
    phase = 2 * pi * frame / 16
    chop = strike(frame, 9) if motion == "attack" else 0
    windup = anticipation(frame, 9) if motion == "attack" else 0
    dx = round(2 * sin(phase)) if motion == "walk" else round(9 * chop - 4 * windup)
    dy = round(1.8 * cos(2 * phase)) if motion == "walk" else round(6 * chop - 2 * windup)
    flutter = round(5 * sin(phase)) if motion == "walk" else round(5 * windup - 8 * chop)
    near, far = walk_feet(frame, motion, chop, windup, stride=8)
    ground = pivot[1] - 1
    pen = PixelPen(image, (dx, dy))

    pen.fill(WINE, ((51, 75), (62, 69), (76, 73), (83, 88), (75, 107), (67, 125),
             (60, 139 - dy), (49, 134 - dy), (40 + flutter, 141 - dy), (33 + flutter, 130 - dy),
             (23 + flutter, 137 - dy), (31 + flutter, 122 - dy), (34, 109), (41, 90)), edge=INK)
    pen.fill(RED, ((53, 78), (66, 73), (69, 84), (57, 92), (47, 111),
             (40, 129 - dy), (35, 135 - dy), (35 + flutter, 127 - dy), (41, 107), (45, 91)))
    pen.fill(PLUM, ((53, 109), (63, 93), (73, 84), (68, 107),
             (60, 134 - dy), (52, 132 - dy), (54, 125)))
    pen.line(SCARLET, ((38, 123), (44, 109), (48, 101)), 2)
    pen.line(GOLD, ((51, 83), (59, 78), (69, 76)), 2)
    boot(image, (64 + dx, 111 + dy), (59 + far[0], ground - far[1]), near=False, red=True)
    boot(image, (86 + dx, 113 + dy), (86 + near[0], ground - near[1]), near=True, red=True)
    pen.fill(PLUM, ((50, 87), (62, 75), (78, 73), (96, 80), (104, 91), (100, 106),
             (93, 122), (81, 126), (63, 119), (56, 114), (48, 98)), edge=INK)
    pen.fill(VIOLET, ((53, 88), (63, 78), (77, 76), (92, 81), (100, 90), (94, 100),
              (87, 111), (70, 113), (57, 107), (53, 98)), edge=DARK)
    pen.fill(WINE, ((54, 105), (67, 110), (84, 111), (94, 106), (96, 116), (89, 124),
             (77, 125), (61, 119)), edge=INK)
    pen.fill(RED, ((64, 114), (75, 116), (90, 111), (94, 113), (89, 117), (76, 121), (66, 119)))
    pen.line(GOLD, ((58, 107), (73, 111), (85, 109), (94, 104)), 2)
    pen.fill(DARK, ((61, 85), (74, 81), (89, 83), (91, 87), (85, 99), (75, 105), (65, 103),
             (57, 96)), edge=INK)
    pen.fill(RED, ((62, 89), (75, 84), (86, 86), (85, 91), (76, 98), (69, 100), (61, 95)))
    pen.fill(SCARLET, ((65, 88), (74, 85), (85, 87), (80, 91), (71, 93), (65, 92)))
    pen.line(AMBER, ((64, 90), (73, 86), (80, 87)), 2)
    pen.fill(GOLD, ((68, 100), (73, 96), (79, 98), (75, 106)), edge=INK)
    pen.fill(SCARLET, ((71, 100), (74, 98), (77, 99), (74, 103)))
    pen.fill(DARK, ((45, 87), (48, 80), (58, 73), (67, 76), (64, 87), (56, 97), (48, 96)), edge=INK)
    pen.fill(METAL, ((49, 86), (55, 79), (61, 76), (65, 78), (60, 88), (52, 92)))
    pen.line(GOLD, ((48, 87), (55, 79), (61, 76)))
    crown_mask(pen)

    wx = 102 + dx + round(3 * chop - 7 * windup)
    wy = 100 + dy + round(5 * chop - 20 * windup)
    angle = (.24 + .10 * cos(phase) if motion == "walk"
             else .24 + .42 * chop - .99 * windup + .11 * sin(2 * pi * frame / 15))
    overlord_blade(image, (wx, wy), angle)
    pen.fill(PLUM, ((94, 80), (101, 77), (107, 85), (wx - dx + 4, wy - dy - 7),
             (wx - dx + 6, wy - dy + 2), (wx - dx, wy - dy + 7),
             (wx - dx - 7, wy - dy + 2), (98, 98), (91, 93)), edge=INK)
    pen.fill(VIOLET, ((95, 82), (102, 80), (105, 87), (101, 94), (95, 92)))
    pen.line(GOLD, ((95, 83), (101, 81), (105, 85)), 2)
    pen.line(METAL, ((wx - dx - 4, wy - dy - 3), (wx - dx + 1, wy - dy - 4),
                    (wx - dx + 4, wy - dy + 1)), 2)
    pen.line(INK, ((wx - dx - 5, wy - dy + 1), (wx - dx + 2, wy - dy + 4)))
    return image


PAINTERS = {"castle-imp": imp, "castle-knight": knight, "castle-overlord": overlord}


def write_preview(animations, profiles):
    panel = Image.new("RGBA", (990, 615), "#211a2b")
    pen = ImageDraw.Draw(panel)
    for row, (profile, (walk, attack)) in enumerate(animations.items()):
        top = 205 * row
        hit = profiles[profile]["impact_frame"]
        pen.text((15, top + 11), profile, fill="#f5d7c2")
        columns = (("Walk", walk[0]), ("Walk", walk[4]), ("Walk", walk[8]),
                   ("Ready", attack[hit - 4]), ("Impact", attack[hit]), ("Recovery", attack[13]))
        for column, (state, pose) in enumerate(columns):
            left = 162 * column + 12
            pen.rectangle((left, top + 28, left + 155, top + 181), fill="#343040", outline="#554458")
            panel.alpha_composite(pose, (left - 2, top + 29))
            pen.text((left + 5, top + 187), state, fill="#c8b4bf")
    panel.convert("RGB").save(OUT / "castle-monsters.png")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="write the runtime and native pose atlases")
    args = parser.parse_args()
    metadata = json.loads((ROOT / "metadata/character/monster-motion.json").read_text(encoding="utf-8"))
    profiles = metadata["monsters"]
    frame_size = tuple(metadata["frame_size"])
    size = tuple(value // 2 for value in frame_size)
    pivot = tuple(value // 2 for value in metadata["pivot"])
    columns, count = metadata["columns"], metadata["frame_count"]
    OUT.mkdir(parents=True, exist_ok=True)
    target = ROOT / "game" if args.apply else OUT
    animations = {}
    for profile, painter in PAINTERS.items():
        entry = profiles[profile]
        poses = []
        for motion in ("walk", "attack"):
            frames = [painter(size, motion, index, pivot) for index in range(count)]
            bounds = [frame.getchannel("A").getbbox() for frame in frames]
            if any(not box or box[0] < 3 or box[1] < 3 or box[2] > size[0] - 3 or box[3] > size[1] - 3
                   for box in bounds):
                raise ValueError(f"{profile} {motion} artwork crops: {bounds}")
            if len({frame.tobytes() for frame in frames}) < 12:
                raise ValueError(f"{profile} {motion} needs at least twelve distinct poses")
            if motion == "attack" and frames[0].tobytes() != frames[-1].tobytes():
                raise ValueError(f"{profile} attack must return to its ready pose")
            poses.append(frames)
            path = target / entry[f"{motion}_sheet"]
            path.parent.mkdir(parents=True, exist_ok=True)
            pack(frames, columns, frame_size).save(path, optimize=True)
        path = target / entry["pose_atlas"]
        path.parent.mkdir(parents=True, exist_ok=True)
        pack(poses[0] + poses[1], columns, size).save(path, optimize=True)
        animations[profile] = poses
    write_preview(animations, profiles)


if __name__ == "__main__":
    main()
