"""Author the cave and forest flying enemies' 16-frame runtime pixel atlases."""

import argparse
import json
from math import cos, pi, sin
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from build_castle_monster_sprites import PixelPen
from build_cave_monster_sprites import pack
from build_forest_monster_sprites import anticipation, strike


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / ".build/cave-forest-fliers"
INK = "#202432"
PALE = "#f6e8c0"


def motion_pose(frame, motion, hit, *, reach=10, drop=7, tuck=5):
    attacking = motion == "attack"
    phase = 2 * pi * frame / (15 if attacking else 16)
    charge = anticipation(frame, hit) if attacking else 0
    release = strike(frame, hit) if attacking else 0
    x = round(2 * (cos(phase) - 1) + reach * release - tuck * charge)
    y = round(3 * sin(phase) + drop * release - 5 * charge)
    return x, y, phase, charge, release


_CAVE_EDGE = "#171d2b"


def cave_silhouette(pen, color, shape):
    pen.fill(color, shape)
    pen.line(_CAVE_EDGE, (*shape, shape[0]), 2)


def bat_wing(image, socket, angle, far):
    pen = PixelPen(image, socket, angle)
    dark, cloth, rib, shine = (
        ("#292d45", "#424059", "#566175", "#80979e")
        if far else ("#35314d", "#584569", "#535f78", "#abc1bc")
    )
    shape = ((5, -4), (-9, -13), (-20, -28), (-39, -36), (-54, -28),
             (-45, -22), (-48, -12), (-57, -5), (-40, -7), (-35, 7),
             (-26, 0), (-19, 14), (-13, 7), (2, 15), (6, 6))
    cave_silhouette(pen, dark, shape)
    pen.fill(cloth, ((-50, -27), (-39, -30), (-24, -20), (-16, -10),
                     (-23, -10), (-34, -14), (-40, -11), (-47, -10), (-43, -20)))
    pen.fill(cloth, ((-17, -12), (-10, -10), (-2, -4), (1, 7), (-12, 4),
                     (-18, 9), (-23, -4), (-29, -3), (-35, 1), (-37, -7), (-29, -10)))
    pen.line(rib, ((-50, -26), (-40, -33), (-22, -24), (-10, -11), (3, -3)), 3)
    pen.line(rib, ((-26, -22), (-32, -16), (-37, -11), (-43, -9)), 2)
    pen.line(rib, ((-14, -12), (-19, -5), (-20, 4)), 2)
    if not far:
        pen.line("#839ea4", ((-49, -27), (-40, -32), (-33, -29), (-26, -25)), 2)
        for shape in (
            ((-45, -30), (-44, -39), (-39, -36), (-36, -30), (-39, -25)),
            ((-33, -26), (-31, -34), (-27, -28), (-26, -23), (-30, -23)),
        ):
            pen.fill("#66a4a8", shape, edge=_CAVE_EDGE)
        pen.line(shine, ((-43, -36), (-40, -33), (-39, -27)), 2)
        pen.line(shine, ((-30, -31), (-28, -26)))
        pen.line("#856995", ((-37, -5), (-33, -4), (-29, -6)))


def bat(size, motion, frame):
    image = Image.new("RGBA", size)
    dx, dy, phase, charge, release = motion_pose(frame, motion, 7, reach=13, drop=9)
    pitch = .43 * sin(2 * phase) + .45 * charge - .31 * release
    bat_wing(image, (87 + dx, 105 + dy), .22 - pitch, True)
    pen = PixelPen(image, (dx, dy))
    cave_silhouette(pen, "#3e465e", ((58, 115), (63, 105), (72, 99), (92, 101),
                                   (99, 110), (92, 119), (84, 125), (79, 126), (74, 135),
                                   (68, 130), (62, 133), (64, 123)))
    pen.fill("#677689", ((67, 109), (76, 103), (91, 105), (93, 110), (85, 117),
                          (76, 118), (70, 125), (67, 121)))
    pen.line("#9babb0", ((84, 120), (79, 123), (76, 128)), 2)
    bat_wing(image, (72 + dx, 105 + dy), -pitch, False)
    head = PixelPen(image, (91 + dx, 100 + dy), .20 * release - .06 * charge)
    cave_silhouette(head, "#525d75", ((-15, -6), (-23, -16), (-23, -32), (-10, -26),
                                     (-4, -18), (5, -20), (11, -28), (16, -20), (14, -10),
                                     (19, -5), (26, 1), (23, 10), (15, 15), (2, 16), (-11, 12)))
    head.fill("#875d81", ((-20, -27), (-13, -24), (-7, -15), (-10, -10), (-17, -14)))
    head.fill("#7c92a2", ((-10, -14), (-5, -18), (5, -18), (10, -15), (14, -9),
                           (19, -5), (13, -1), (4, -4), (-7, 1), (-13, -5)))
    head.fill("#3c465e", ((-13, 2), (-7, 0), (2, -1), (4, 5), (14, 9),
                           (23, 5), (20, 11), (13, 14), (1, 13), (-8, 10)))
    head.line("#b0bfbf", ((-9, -14), (-4, -17), (5, -17), (11, -12)), 2)
    head.fill("#75aead", ((-9, -13), (-8, -23), (-3, -22), (0, -16),
                           (-2, -11), (-5, -10)), edge=_CAVE_EDGE)
    head.line("#bcdfca", ((-7, -21), (-4, -18), (-4, -14)))
    head.fill(_CAVE_EDGE, ((3, 1), (12, -3), (18, 0), (13, 7), (7, 8)))
    head.fill("#f3b96c", ((7, 2), (13, 0), (15, 1), (12, 5), (8, 5)))
    head.line(PALE, ((10, 2), (13, 1)))
    jaw = round(6 * release)
    head.fill("#27283b", ((7, 10), (16, 11), (23, 6), (20, 12 + jaw),
                           (14, 15 + jaw), (4, 13)), edge=_CAVE_EDGE)
    head.fill(PALE, ((15, 10), (19, 9), (17, 13 + jaw), (15, 12)))
    head.fill("#bfae9e", ((11, 10), (14, 10), (13, 13)))
    return image


def moth_wing(image, socket, angle, far=False):
    wing = PixelPen(image, socket, angle)
    shadow, violet, silver, ivory, amber = (
        ("#473d57", "#68546e", "#817286", "#91838c", "#a87b62")
        if far else ("#514360", "#8d728e", "#b69ca8", "#dac4b5", "#efad6a")
    )
    cave_silhouette(wing, shadow, ((4, -1), (-3, -16), (-19, -32), (-30, -38), (-50, -43),
                                  (-47, -32), (-45, -19), (-37, -13), (-47, -8), (-48, 0),
                                  (-40, 5), (-43, 13), (-32, 19), (-22, 17), (-12, 10), (0, 9)))
    wing.fill(violet, ((-48, -39), (-32, -35), (-22, -29), (-5, -12), (0, -4),
                        (-11, 2), (-25, -3), (-37, -10), (-43, -18), (-44, -27)))
    wing.fill(silver, ((-47, -39), (-34, -36), (-22, -30), (-9, -16), (-8, -8),
                        (-20, -10), (-32, -14), (-39, -24), (-46, -29)))
    wing.fill(ivory, ((-46, -38), (-31, -34), (-20, -27), (-15, -18),
                       (-26, -20), (-38, -29)))
    wing.fill(shadow, ((-47, -8), (-34, -13), (-25, -8), (-16, -1), (-27, 4), (-42, 2)))
    wing.fill(violet, ((-40, -8), (-31, -9), (-24, -4), (-16, 0), (-23, 7),
                        (-17, 12), (-29, 16), (-39, 13), (-35, 5), (-43, 0)))
    wing.fill(silver, ((-40, -7), (-32, -8), (-25, -3), (-21, 0), (-26, 4),
                        (-34, 3), (-38, 5), (-42, 0)))
    wing.line(silver, ((-38, 12), (-34, 14), (-28, 12), (-25, 8)), 2)

    # The large warning eyespot reads as a single shape at battle scale.
    wing.fill("#53364f", ((-39, -28), (-32, -29), (-24, -24), (-20, -17),
                          (-25, -12), (-33, -14), (-39, -20)), edge=_CAVE_EDGE)
    wing.fill(amber, ((-37, -26), (-32, -27), (-24, -21), (-22, -17),
                      (-26, -14), (-32, -16), (-37, -21)))
    wing.fill("#4a3547", ((-35, -23), (-30, -24), (-27, -21), (-26, -17),
                          (-29, -17), (-34, -19)))
    wing.line(ivory, ((-34, -23), (-32, -22)), 2)
    wing.line(amber, ((-33, -6), (-28, -4), (-26, -2)), 2)
    if not far:
        wing.line("#e4d4c2", ((-44, -37), (-37, -36), (-29, -32)), 2)


def moth(size, motion, frame):
    image = Image.new("RGBA", size)
    dx, dy, phase, charge, release = motion_pose(frame, motion, 8, reach=7, drop=2, tuck=5)
    pitch = .51 * sin(phase * 2) - .24 * charge + .34 * release
    moth_wing(image, (87 + dx, 104 + dy), pitch - .35, far=True)
    pen = PixelPen(image, (dx, dy))
    cave_silhouette(pen, "#564358", ((51, 112), (56, 107), (61, 107), (65, 102), (78, 101),
                                   (90, 97), (100, 101), (105, 112), (101, 122), (92, 126),
                                   (77, 127), (66, 124), (59, 120), (53, 120)))
    pen.fill("#8b6271", ((56, 111), (62, 110), (64, 106), (77, 103), (84, 106),
                          (82, 116), (76, 124), (67, 121), (59, 118)))
    pen.line("#c78e75", ((64, 108), (70, 109), (71, 120)), 2)
    pen.line("#ba7f74", ((72, 106), (78, 110), (79, 119)), 2)
    for x, y in ((81, 123), (94, 121)):
        pen.line(_CAVE_EDGE, ((x - 3, y - 2), (x + 2, y + 6), (x + 9, y + 2)), 3)
        pen.line("#bda0a1", ((x - 2, y - 1), (x + 2, y + 3), (x + 6, y + 3)))
    moth_wing(image, (75 + dx, 108 + dy), -pitch, far=False)
    head = PixelPen(image, (95 + dx, 105 + dy), .14 * release)
    antenna_lift = round(5 * charge - 4 * release)
    head.line(_CAVE_EDGE, ((7, -2), (7, -10), (14, -20 - antenna_lift),
                           (19, -22 - antenna_lift)), 4)
    head.line("#c7a3a1", ((8, -5), (9, -11), (15, -19 - antenna_lift), (19, -21 - antenna_lift)))
    head.fill("#7c5975", ((-8, -4), (-10, -14), (-7, -22 - antenna_lift),
                          (-3, -23 - antenna_lift), (0, -20 - antenna_lift),
                          (-2, -15), (-4, -7)), edge=_CAVE_EDGE)
    head.line("#e1cac4", ((-7, -16), (-6, -20 - antenna_lift), (-3, -21 - antenna_lift)), 2)
    cave_silhouette(head, "#997885", ((-15, -3), (-9, -11), (0, -15), (10, -12),
                                     (15, -7), (17, 0), (21, 4), (19, 9), (12, 11),
                                     (7, 17), (0, 15), (-4, 11), (-10, 13), (-13, 8)))
    head.fill("#d4b7aa", ((-13, -3), (-7, -10), (0, -12), (8, -10), (13, -6),
                          (11, -2), (2, -3), (-4, 3), (-9, 7), (-12, 5)))
    head.line("#efe0c9", ((-9, -6), (-4, -10), (1, -11), (7, -8)), 2)
    head.fill(_CAVE_EDGE, ((5, 1), (12, -1), (16, 2), (14, 7), (9, 9), (5, 6)))
    head.fill("#e5a570", ((8, 2), (12, 1), (15, 3), (12, 6), (9, 6)))
    head.line(PALE, ((10, 2), (12, 2)), 2)
    head.line("#684954", ((4, 11), (8, 13), (12, 10), (16, 10)))
    if release > .55:
        dot = round(8 * release)
        head.fill("#c38767", ((19 + dot, 3), (23 + dot, 0), (28 + dot, 4),
                              (25 + dot, 8), (21 + dot, 9)), edge="#68484f")
        head.line(PALE, ((22 + dot, 3), (25 + dot, 3), (26 + dot, 5)), 2)
    return image


def wisp(size, motion, frame):
    image = Image.new("RGBA", size)
    dx, dy, phase, charge, release = motion_pose(frame, motion, 8, reach=11, drop=1)
    pen = PixelPen(image, (81 + dx, 106 + dy), .14 * sin(phase) + .16 * release)
    bend = round(6 * sin(phase) - 3 * release)
    tail_y = round(4 * cos(phase) + 2 * release)
    cave_silhouette(pen, "#235362", ((-56 + bend, 4 + tail_y), (-46, -6), (-36, -7), (-29, -4),
                                    (-27, -11), (-20, -12), (-15, -16), (-7, -13), (-5, 7),
                                    (-16, 16), (-25, 19), (-35, 16), (-27, 13), (-39, 10),
                                    (-51, 16 + tail_y), (-46, 8)))
    pen.fill("#2c8691", ((-51 + bend, 4 + tail_y), (-44, -3), (-35, -5), (-26, 1),
                          (-25, -6), (-15, -7), (-12, 7), (-23, 14), (-29, 15),
                          (-22, 9), (-37, 6), (-43, 10)))
    pen.line("#63c9c3", ((-47 + bend, 4 + tail_y), (-36, 1), (-29, 4), (-19, 3)), 2)
    cave_silhouette(pen, "#394154", ((-19, -17), (-16, -27), (-9, -23), (-3, -22),
                                    (3, -32), (11, -29), (14, -22), (21, -20), (19, -14),
                                    (27, -8), (30, 2), (23, 9), (21, 18), (12, 24),
                                    (3, 23), (1, 29), (-7, 23), (-17, 22), (-22, 14),
                                    (-18, 6), (-24, -1), (-22, -10)))
    pen.fill("#687080", ((-17, -18), (-14, -24), (-10, -20), (-3, -18), (4, -28),
                          (10, -27), (12, -21), (19, -19), (15, -15), (6, -17),
                          (0, -15), (-8, -14), (-16, -9)))
    pen.fill("#222e43", ((-17, 6), (-12, 7), (-10, 14), (-4, 16), (-1, 22),
                          (3, 19), (9, 21), (18, 16), (20, 10), (27, 3), (26, 7),
                          (22, 11), (20, 18), (12, 22), (3, 21), (0, 26),
                          (-6, 22), (-16, 20), (-20, 14)))
    pen.line("#9db1ab", ((-14, -22), (-11, -19), (-7, -18)), 2)
    pen.line("#a0aaa7", ((3, -24), (5, -28), (9, -26)), 2)
    pen.fill("#337b89", ((-14, -5), (-10, -10), (-5, -10), (0, -14), (7, -13),
                          (12, -14), (19, -10), (16, -6), (22, 0), (16, 9),
                          (12, 15), (5, 17), (-1, 12), (-8, 10), (-12, 4)),
             edge=_CAVE_EDGE)
    pen.fill("#76cdc1", ((-10, -4), (-7, -7), (-2, -7), (2, -11), (8, -10),
                          (12, -12), (16, -9), (13, -5), (20, 0), (14, 8),
                          (11, 12), (5, 14), (0, 10), (-7, 8)))
    pen.fill("#b2eee0", ((-3, -2), (1, -6), (8, -7), (12, -9), (10, -3),
                          (16, 0), (10, 7), (7, 11), (2, 9), (-3, 5)))
    pen.line("#edf9d9", ((0, -1), (3, -5), (8, -5)), 2)
    pen.fill("#254259", ((6, -1), (12, -3), (15, -2), (12, 2), (9, 4), (5, 3)))
    if release > .55:
        burst = round(6 * release)
        pen.fill("#3b9caa", ((23, -7), (29 + burst, -7), (34 + burst, -2),
                             (31 + burst, 5), (23, 5)), edge=_CAVE_EDGE)
        pen.line("#c2eee4", ((26, -4), (31 + burst, 0), (28 + burst, 2)), 2)
    return image


def butterfly_wing(image, socket, angle, *, far=False):
    """A segmented leaf mantle with long blades at the shoulder and lower lobe."""
    wing = PixelPen(image, socket, angle)
    body = "#224151" if far else "#24565a"
    facet = "#38635d" if far else "#398f72"
    leaf = "#518577" if far else "#6cbb7c"
    rim = "#76998b" if far else "#bbdc90"
    shadow = "#294957" if far else "#154b51"
    outline = ((4, -2), (-5, -12), (-17, -30), (-29, -37), (-49, -43), (-42, -30),
               (-55, -29), (-45, -18), (-48, -12), (-32, -7), (-37, 1), (-47, 4),
               (-38, 14), (-26, 15), (-31, 20), (-21, 23), (-17, 35), (-11, 23),
               (-11, 13), (-2, 10), (5, 5))
    wing.fill(INK, outline)
    wing.fill(body, ((2, -2), (-8, -13), (-19, -29), (-29, -35), (-45, -40), (-39, -29),
                     (-50, -28), (-42, -19), (-45, -13), (-30, -7), (-35, 1), (-44, 5),
                     (-37, 12), (-24, 14), (-27, 19), (-19, 21), (-17, 30), (-13, 22),
                     (-13, 12), (-4, 9), (2, 5)))
    wing.fill(facet, ((-45, -39), (-32, -33), (-23, -28), (-14, -18), (-10, -11),
                      (-23, -15), (-37, -22), (-44, -27), (-37, -27)))
    wing.fill(leaf, ((-44, -39), (-34, -35), (-25, -30), (-21, -25), (-31, -28), (-40, -33)))
    wing.fill(shadow, ((-46, -15), (-40, -18), (-27, -12), (-25, -9), (-32, -9)))
    wing.fill(facet, ((-31, -3), (-20, -11), (-13, -8), (-4, 3), (-15, 12), (-16, 21),
                      (-18, 26), (-20, 18), (-25, 18), (-21, 12), (-36, 10), (-43, 5)))
    wing.fill(leaf, ((-39, 5), (-33, 3), (-24, -4), (-16, -5), (-22, 3), (-18, 4),
                      (-22, 9), (-31, 10), (-37, 8)))
    wing.line(shadow, ((-4, 6), (-13, 3), (-19, -8), (-31, -17), (-42, -31)), 2)
    wing.line(shadow, ((-19, -8), (-27, -5), (-35, 1), (-41, 4)))
    wing.line(shadow, ((-13, 3), (-23, 7), (-29, 11)))
    wing.line(rim, ((-48, -28), (-41, -27), (-35, -24), (-30, -21)), 2)
    wing.line(rim, ((-42, 5), (-37, 9), (-31, 10)), 2)
    if not far:
        wing.line("#d9e4a3", ((-43, -38), (-35, -35), (-29, -31)))
        wing.fill("#b4d08c", ((-17, 27), (-17, 21), (-14, 16), (-14, 21)))
        wing.fill("#2e6b5d", ((-46, -17), (-39, -17), (-35, -12), (-42, -13)))


def butterfly(size, motion, frame):
    image = Image.new("RGBA", size)
    dx, dy, phase, charge, release = motion_pose(frame, motion, 7, reach=11, drop=6)
    pitch = .57 * sin(2 * phase) + .43 * charge - .29 * release
    butterfly_wing(image, (85 + dx, 101 + dy), -.42 + pitch, far=True)
    pen = PixelPen(image, (dx, dy))
    pen.fill(INK, ((56, 117), (54, 109), (63, 102), (73, 100), (89, 103), (103, 111),
                   (101, 123), (90, 128), (79, 126), (76, 132), (68, 131), (73, 125), (64, 123)))
    pen.fill("#284e50", ((58, 114), (58, 109), (65, 104), (75, 102), (89, 105), (99, 112),
                         (98, 121), (89, 126), (77, 124), (70, 126), (73, 122), (64, 121)))
    pen.fill("#618673", ((62, 108), (72, 104), (84, 105), (91, 109), (84, 116),
                         (75, 117), (69, 114), (62, 114)))
    pen.line("#a9ba86", ((69, 106), (74, 105), (81, 106)), 2)
    butterfly_wing(image, (76 + dx, 105 + dy), -.78 * pitch)
    head = PixelPen(image, (99 + dx, 107 + dy), .16 * release - .12 * charge)
    for shift, branch in ((-6, 0), (3, 4)):
        end = -27 + branch - round(5 * charge)
        head.fill(INK, ((shift - 2, -5), (shift - 1, -15), (shift + 2, -23),
                        (shift + 7, end), (shift + 13, end - 1), (shift + 9, end + 5),
                        (shift + 6, end + 6), (shift + 7, end + 9), (shift + 4, end + 12),
                        (shift + 1, end + 13), (shift + 1, -7)))
        head.line("#7c9d79", ((shift, -13), (shift + 4, -22), (shift + 8, end + 1)), 2)
        head.line("#b8c492", ((shift + 8, end + 1), (shift + 11, end)), 2)
    head.fill(INK, ((-15, 0), (-11, -8), (-3, -12), (7, -10), (12, -7), (17, 1), (16, 8),
                    (10, 13), (6, 15), (-4, 13), (-10, 10), (-13, 6)))
    head.fill("#3e655c", ((-12, 0), (-9, -7), (-3, -10), (6, -8), (10, -6), (15, 1),
                         (14, 7), (8, 11), (1, 13), (-6, 10), (-11, 5)))
    head.fill("#84ac7d", ((-10, -1), (-8, -6), (-3, -9), (4, -8), (8, -6), (3, -4),
                         (-3, 4), (-9, 5)))
    head.fill("#c2d298", ((-8, -4), (-3, -8), (2, -8), (4, -7), (-1, -4), (-4, -1)))
    head.fill(INK, ((0, 1), (6, -3), (12, -3), (13, 0), (11, 6), (5, 7), (0, 5)))
    head.fill("#cfde75", ((3, 2), (7, -1), (11, -1), (10, 3), (7, 5), (4, 5)))
    head.line("#ecf3b5", ((8, 0), (9, 0)))
    reach = round(9 * release)
    head.fill(INK, ((9, 8), (13, 6), (18 + reach, 5), (19 + reach, 3),
                    (20 + reach, 7), (15 + reach, 10), (12, 12)))
    head.line("#b2bb83", ((12, 9), (15, 7), (18 + reach, 6)), 2)
    return image


def glass_wing(image, joint, angle, *, far=False):
    """Hard venation keeps the hornet's long glass blades readable in motion."""
    wing = PixelPen(image, joint, angle)
    outer = "#466471" if far else "#5f9699"
    glass = "#75948b" if far else "#92c3b5"
    shine = "#7d9f9d" if far else "#dfefc8"
    wing.fill(INK, ((4, 2), (-8, -3), (-21, -14), (-39, -26), (-60, -33), (-56, -23),
                    (-44, -15), (-45, -10), (-30, -6), (-25, -6), (-14, 3), (-7, 8)))
    wing.fill(outer, ((0, 2), (-10, -2), (-23, -14), (-39, -24), (-57, -31), (-54, -24),
                      (-42, -16), (-43, -11), (-31, -8), (-24, -8), (-14, 1), (-7, 6)))
    wing.fill(glass, ((-55, -29), (-43, -25), (-25, -16), (-10, -5), (-22, -8),
                      (-31, -11), (-39, -16), (-47, -20)))
    wing.fill(glass, ((-39, -12), (-31, -11), (-20, -7), (-10, 1), (-20, -2), (-28, -7)))
    wing.line(shine, ((-55, -29), (-48, -27), (-41, -24), (-31, -19), (-17, -10)), 2)
    wing.line(outer, ((-49, -25), (-45, -19), (-39, -16)))
    wing.line(outer, ((-41, -22), (-37, -18), (-34, -14)))
    wing.line("#344b54", ((-44, -11), (-29, -9), (-17, -3), (-7, 5)))


def hornet(size, motion, frame):
    image = Image.new("RGBA", size)
    dx, dy, phase, charge, release = motion_pose(frame, motion, 9, reach=15, drop=8)
    pitch = .41 * sin(3 * phase) + .59 * charge - .32 * release
    glass_wing(image, (86 + dx, 102 + dy), pitch - .42, far=True)
    belly = PixelPen(image, (68 + dx, 112 + dy), -.42 * release + .17 * charge)
    belly.fill(INK, ((-38, -2), (-28, -13), (-18, -19), (-7, -19), (8, -12), (19, -4),
                     (19, 5), (4, 12), (-15, 13), (-27, 9), (-32, 12),
                     (-46, 12), (-52, 8), (-43, 7), (-39, 3)))
    belly.fill("#42404a", ((-36, -1), (-26, -12), (-17, -17), (-8, -17), (7, -10), (17, -3),
                          (16, 4), (3, 10), (-15, 11), (-28, 6), (-34, 9), (-48, 10), (-42, 7)))
    belly.fill("#b98448", ((-35, -1), (-30, -6), (-26, -9), (-20, -13), (-17, -8), (-18, -3),
                          (-22, 2), (-29, 5), (-34, 3)))
    belly.fill("#ca9553", ((-15, -16), (-9, -15), (-4, -10), (-3, -5), (-5, 2), (-9, 7),
                          (-16, 10), (-21, 8), (-17, 4), (-14, -2), (-13, -8)))
    belly.fill("#a67448", ((-5, -14), (3, -12), (12, -7), (15, -1), (12, 4), (4, 8),
                          (-6, 10), (0, 4), (2, -1), (0, -7)))
    belly.line("#f5cd79", ((-32, -2), (-28, -6), (-22, -9), (-19, -11)), 2)
    belly.line("#f4c376", ((-15, -13), (-11, -13), (-8, -10), (-6, -6)), 2)
    belly.line("#d5a167", ((0, -10), (4, -9), (10, -5)), 2)
    belly.fill("#ae9d79", ((-46, 10), (-42, 8), (-38, 4), (-34, 2), (-34, 5), (-39, 8)))
    pen = PixelPen(image, (dx, dy))
    for x in (73, 85, 97):
        shift = round(6 * release)
        pen.line(INK, ((x, 114), (x - 3 + shift, 126), (x + 3 + shift, 131), (x + 6 + shift, 129)), 4)
        pen.line("#a48761", ((x, 118), (x - 2 + shift, 125), (x + 2 + shift, 128)), 2)
    pen.fill(INK, ((67, 109), (73, 94), (82, 89), (94, 94), (103, 104), (100, 114), (84, 122),
                    (77, 120), (69, 114)))
    pen.fill("#4f535b", ((71, 109), (75, 96), (82, 92), (93, 96), (101, 104), (98, 111), (84, 119),
                         (78, 117), (72, 112)))
    pen.fill("#8c826e", ((74, 101), (78, 96), (84, 94), (89, 97), (93, 103), (83, 100), (77, 106)))
    pen.line("#c5a776", ((83, 110), (88, 109), (95, 105)), 2)
    glass_wing(image, (79 + dx, 102 + dy), -pitch + .02)
    head = PixelPen(image, (105 + dx, 105 + dy), .19 * release)
    head.fill(INK, ((-15, -6), (-8, -17), (1, -18), (9, -14), (17, -5), (20, 4),
                    (18, 8), (13, 15), (6, 17), (-5, 12), (-11, 6)))
    head.fill("#715547", ((-12, -5), (-7, -14), (0, -15), (8, -12), (15, -4), (18, 3),
                         (16, 7), (12, 13), (6, 15), (-4, 10), (-9, 5)))
    head.fill("#c39b59", ((-9, -6), (-5, -13), (1, -14), (7, -10), (9, -6), (2, -6),
                         (-3, 0), (-8, 2)))
    head.line("#e8c271", ((-6, -11), (-1, -13), (3, -11)), 2)
    head.fill("#313441", ((-2, 1), (3, -5), (10, -7), (15, -5), (15, 1), (10, 8), (4, 8)))
    head.fill("#df9469", ((4, 0), (9, -4), (13, -4), (12, -1), (8, 4), (5, 5)))
    head.line("#ffe3a6", ((8, -1), (10, -2)), 2)
    for gx, gy in ((1, -12), (9, -10)):
        head.line(INK, ((gx, gy), (gx + 5, gy - 8), (gx + 14, gy - 9)), 3)
        head.line("#bdac80", ((gx + 3, gy - 5), (gx + 6, gy - 8), (gx + 13, gy - 9)))
    thrust = round(7 * release)
    head.fill(INK, ((11, 7), (16, 4), (20 + thrust, 4), (23 + thrust, 1),
                    (23 + thrust, 7), (17 + thrust, 12), (12, 14)))
    head.fill("#b69b72", ((13, 9), (18, 6), (20 + thrust, 6), (21 + thrust, 4),
                         (20 + thrust, 8), (16 + thrust, 10), (13, 12)))
    return image


def firefly_wing(image, socket, angle, *, far=False):
    wing = PixelPen(image, socket, angle)
    shell = "#426066" if far else "#447974"
    surface = "#628478" if far else "#7fb294"
    bright = "#92b29c" if far else "#c2d9ad"
    wing.fill(INK, ((3, 2), (-11, -11), (-25, -28), (-47, -31), (-41, -20), (-44, -18),
                    (-33, -8), (-20, -2), (-12, 7), (1, 8)))
    wing.fill(shell, ((1, 2), (-13, -11), (-26, -26), (-44, -29), (-38, -19), (-41, -18),
                      (-32, -10), (-19, -4), (-11, 5), (-1, 6)))
    wing.fill(surface, ((-42, -27), (-28, -24), (-19, -17), (-11, -10), (-21, -11),
                        (-35, -18), (-32, -18)))
    wing.line(bright, ((-41, -27), (-31, -25), (-27, -23), (-21, -19)), 2)
    wing.line("#375258", ((-2, 5), (-12, 1), (-20, -8), (-28, -15), (-35, -21)), 2)


def firefly(size, motion, frame):
    image = Image.new("RGBA", size)
    dx, dy, phase, charge, release = motion_pose(frame, motion, 7, reach=8, drop=5)
    pitch = .42 * sin(3 * phase) - .35 * charge + .36 * release
    firefly_wing(image, (85 + dx, 103 + dy), pitch - .45, far=True)
    light = release > .35 or cos(phase) > .46
    pen = PixelPen(image, (dx, dy))
    pen.fill(INK, ((43, 114), (40, 108), (47, 103), (53, 99), (55, 90), (61, 93), (69, 99),
                    (78, 101), (87, 108), (89, 119), (84, 127), (73, 135), (69, 143), (64, 139),
                    (62, 135), (51, 131), (45, 125)))
    pen.fill("#254e53", ((46, 114), (43, 109), (48, 105), (56, 102), (56, 94), (61, 95), (68, 101),
                         (78, 103), (85, 110), (87, 119), (81, 126), (71, 133), (69, 140), (65, 137),
                         (64, 133), (53, 129), (48, 125)))
    pen.fill("#7ea55f", ((48, 114), (51, 107), (58, 103), (68, 104), (78, 108), (83, 115),
                         (80, 123), (72, 130), (65, 132), (55, 128), (49, 122)))
    pen.fill("#eaf49c" if light else "#bcd77d",
             ((51, 114), (56, 108), (62, 106), (70, 107), (77, 110), (81, 115), (76, 124),
              (68, 129), (61, 128), (54, 124)))
    pen.fill("#fff3be" if light else "#e1e99d",
             ((57, 114), (62, 109), (70, 110), (75, 114), (73, 120), (67, 124), (61, 123)))
    pen.line("#bed095", ((58, 106), (54, 109), (51, 114), (54, 121), (56, 123)))
    pen.line("#357261", ((55, 105), (53, 114), (57, 120), (62, 123), (64, 132)), 2)
    pen.fill("#367163", ((80, 109), (84, 112), (86, 119), (81, 125), (74, 131),
                         (72, 128), (78, 123), (80, 118)))
    pen.line("#c6d894", ((78, 122), (74, 126), (69, 129)), 2)
    pen.line("#a6ba7c", ((56, 98), (59, 100), (61, 104)), 2)
    pen.fill(INK, ((62, 106), (69, 94), (76, 96), (85, 92), (98, 94), (107, 105),
                    (106, 116), (99, 127), (91, 128), (85, 120), (76, 116), (70, 111)))
    pen.fill("#365c59", ((65, 106), (71, 97), (77, 98), (85, 95), (97, 97), (104, 105),
                        (104, 115), (97, 125), (92, 126), (87, 118), (76, 114), (71, 109)))
    pen.fill("#6c9981", ((70, 105), (74, 98), (85, 97), (96, 98), (101, 103), (94, 107),
                         (85, 105), (77, 108)))
    pen.line("#b2c69a", ((79, 101), (85, 99), (92, 99)), 2)
    firefly_wing(image, (76 + dx, 105 + dy), -pitch)
    for x in (89, 100):
        pen.line(INK, ((x, 116), (x - 2, 125), (x + 4, 130), (x + 7, 127)), 3)
        pen.line("#8ba286", ((x, 120), (x - 1, 125), (x + 3, 127)), 2)
    head = PixelPen(image, (105 + dx, 106 + dy), .14 * release)
    head.fill(INK, ((-14, -2), (-15, -12), (-21, -22), (-12, -19), (-7, -16), (-5, -12),
                    (-2, -15), (0, -25), (5, -20), (8, -15), (13, -12), (15, -6), (20, -3),
                    (18, 5), (12, 12), (3, 14), (-6, 12), (-12, 6)))
    head.fill("#345c5c", ((-12, -2), (-13, -12), (-17, -19), (-12, -17), (-8, -14), (-6, -10),
                         (-2, -12), (1, -21), (5, -18), (8, -13), (12, -10), (14, -5), (17, -2),
                         (16, 4), (11, 10), (3, 12), (-6, 10), (-10, 5)))
    head.fill("#79a192", ((-10, -6), (-8, -9), (-3, -10), (2, -15), (2, -20), (6, -16),
                         (7, -12), (11, -9), (7, -8), (2, -8), (-4, -4), (-9, -2)))
    head.line("#acd19a", ((-8, -9), (-4, -9), (1, -12)), 2)
    head.fill(INK, ((-2, 1), (3, -4), (10, -6), (15, -4), (16, 0), (12, 6), (5, 8), (0, 6)))
    head.fill("#dce889", ((2, 1), (6, -2), (11, -4), (13, -3), (12, 0), (9, 4), (4, 5)))
    head.line("#fff6be", ((10, -2), (11, -3)), 2)
    if release > .4:
        spread = round(9 * release)
        for x, y in ((45 - spread, 117), (49, 132 + spread // 2)):
            pen.fill("#d0e493", ((x, y - 3), (x + 4, y - 1), (x + 1, y + 3), (x - 2, y)), edge="#476e5b")
    return image


PAINTERS = {
    "cave-bat": (19, "광맥 박쥐", "급강하 물기", 17, 19, 7, bat),
    "cave-moth": (20, "포자 나방", "포자 튕기기", 13, 15, 8, moth),
    "cave-wisp": (21, "광산 도깨비불", "수정 불꽃", 14, 16, 8, wisp),
    "forest-butterfly": (22, "잎새 나비", "덩굴 더듬이 찌르기", 15, 18, 7, butterfly),
    "forest-hornet": (23, "가시벌", "턱 돌진", 19, 20, 9, hornet),
    "forest-firefly": (24, "숲 반딧불", "반딧불 섬광", 13, 17, 7, firefly),
}


def motion_entry(profile, info):
    number, name, action, walk_fps, attack_fps, hit, _ = info
    folder = f"{number}-{profile}"
    atlas = f"asset/pixel/character/monster/main/{folder}/side"
    return {
        "name": name,
        "folder": folder,
        "action": action,
        "walk_fps": walk_fps,
        "attack_fps": attack_fps,
        "impact_frame": hit,
        "walk_loop": True,
        "attack_loop": False,
        "connected_pose_atlas": True,
        "pose_atlas": f"asset/pixel/character/monster/icon/source/{folder}/pose-atlas.png",
        "walk_sheet": f"{atlas}/walk-sheet-fine.png",
        "attack_sheet": f"{atlas}/attack-sheet-fine.png",
    }


def preview(animations, entries):
    panel = Image.new("RGBA", (930, 446), "#1e2937")
    pen = ImageDraw.Draw(panel)
    font_path = Path("C:/Windows/Fonts/malgunbd.ttf")
    name_font = ImageFont.truetype(font_path, 17) if font_path.is_file() else ImageFont.load_default()
    for index, (profile, (walk, attack)) in enumerate(animations.items()):
        left = 13 + (index % 3) * 305
        top = 8 + (index // 3) * 219
        fill = "#374555" if index < 3 else "#364e47"
        pen.rounded_rectangle((left, top, left + 293, top + 205), radius=5, fill=fill)
        pen.text((left + 10, top + 8), entries[profile]["name"], fill="#f1e6cf", font=name_font)
        pen.line((left + 12, top + 174, left + 279, top + 174), fill="#58707a" if index < 3 else "#596d62")
        poses = (walk[3], attack[entries[profile]["impact_frame"]])
        for column, pose in enumerate(poses):
            panel.alpha_composite(pose, (left - 4 + 140 * column, top + 15))
            pen.text((left + 45 + 140 * column, top + 180), "이동" if column == 0 else "타격",
                     fill="#d0d8d5", font=name_font)
    panel.convert("RGB").save(OUT / "cave-forest-fliers-preview.png")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="install the previewed atlases in game assets")
    args = parser.parse_args()
    metadata_path = ROOT / "metadata/character/monster-motion.json"
    metadata = json.loads(metadata_path.read_text(encoding="utf8"))
    frame_size = tuple(metadata["frame_size"])
    size = tuple(value // 2 for value in frame_size)
    columns, count = metadata["columns"], metadata["frame_count"]
    OUT.mkdir(parents=True, exist_ok=True)
    target_root = ROOT / "game" if args.apply else OUT
    entries = {profile: motion_entry(profile, entry) for profile, entry in PAINTERS.items()}
    animations = {}
    for profile, info in PAINTERS.items():
        entry = entries[profile]
        painter = info[-1]
        poses = []
        for motion in ("walk", "attack"):
            frames = [painter(size, motion, frame) for frame in range(count)]
            if motion == "attack":
                frames[-1] = frames[0].copy()
            for frame in frames:
                bounds = frame.getchannel("A").getbbox()
                if not bounds or bounds[0] < 3 or bounds[1] < 3 or bounds[2] > size[0] - 3 or bounds[3] > size[1] - 3:
                    raise ValueError(f"{profile} {motion} pose crosses the cell: {bounds}")
            if len({frame.tobytes() for frame in frames}) < 12:
                raise ValueError(f"{profile} {motion} needs at least 12 distinct poses")
            path = target_root / entry[f"{motion}_sheet"]
            path.parent.mkdir(parents=True, exist_ok=True)
            pack(frames, columns, frame_size).save(path, optimize=True)
            poses.append(frames)
        path = target_root / entry["pose_atlas"]
        path.parent.mkdir(parents=True, exist_ok=True)
        pack(poses[0] + poses[1], columns, size).save(path, optimize=True)
        animations[profile] = poses
    if args.apply:
        metadata["monsters"].update(entries)
        metadata_path.write_text(json.dumps(metadata, indent=2, ensure_ascii=False) + "\n", encoding="utf8")
    preview(animations, entries)


if __name__ == "__main__":
    main()
