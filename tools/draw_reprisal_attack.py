"""Paint the Thunder Shield Knight's saber poses on the native sprite grid."""

from math import hypot

from PIL import Image, ImageDraw


GRID = 160
INK = (22, 24, 35, 255)
NAVY_SHADOW = (43, 42, 63, 255)
NAVY = (65, 63, 91, 255)
NAVY_LIGHT = (89, 86, 116, 255)
GOLD_SHADOW = (104, 72, 48, 255)
GOLD = (199, 151, 82, 255)
GOLD_LIGHT = (249, 211, 137, 255)
GOLD_GLINT = (255, 237, 179, 255)
LEATHER = (77, 54, 57, 255)
SKIN_SHADOW = (168, 112, 99, 255)
SKIN_LIGHT = (249, 203, 176, 255)
STEEL_EDGE = (52, 63, 86, 255)
STEEL = (128, 153, 190, 255)
STEEL_LIGHT = (199, 222, 245, 255)
STEEL_GLINT = (250, 250, 252, 255)


def _axis(start, end):
    dx, dy = end[0] - start[0], end[1] - start[1]
    length = hypot(dx, dy)
    return (dx / length, dy / length) if length else (0, 1)


def _point(start, axis, distance, across):
    x, y = start
    along_x, along_y = axis
    return round(x + distance * along_x - across * along_y), round(y + distance * along_y + across * along_x)


def _polygon(pen, start, axis, vertices, tone, *, width=1.0):
    points = [_point(start, axis, u, v * width) for u, v in vertices]
    pen.polygon(points, fill=tone)


def _sleeve(shoulder, elbow, grip, view):
    sleeve = Image.new("RGBA", (GRID, GRID))
    pen = ImageDraw.Draw(sleeve)
    upper_axis = _axis(shoulder, elbow)
    forearm_axis = _axis(elbow, grip)
    upper_length = hypot(elbow[0] - shoulder[0], elbow[1] - shoulder[1])
    forearm_length = hypot(grip[0] - elbow[0], grip[1] - elbow[1])
    panel_width = .76 if view == "side" else 1

    # The inner sleeve follows the bend and sits behind both metal plates.
    pen.line((shoulder, elbow, grip), fill=INK, width=6, joint="curve")
    pen.line((shoulder, elbow, grip), fill=NAVY_SHADOW, width=4, joint="curve")
    pen.line((shoulder, elbow, grip), fill=NAVY, width=3, joint="curve")

    # Draw the pauldron's entire silhouette for each pose.
    cap_end = min(6 if view == "side" else 7, upper_length + 1)
    _polygon(pen, shoulder, upper_axis,
             ((-4, -2), (-2, -5), (1, -6), (4, -5), (cap_end, -3), (cap_end, 3),
              (4, 5), (0, 5), (-3, 3)), INK, width=panel_width)
    _polygon(pen, shoulder, upper_axis,
             ((-3, -2), (-1, -4), (2, -5), (4, -4), (cap_end - 1, -2),
              (cap_end - 1, 2), (3, 4), (0, 4), (-2, 2)), NAVY, width=panel_width)
    _polygon(pen, shoulder, upper_axis,
             ((-3, -1), (-1, -4), (1, -5), (3, -4), (2, -3), (0, -3), (-2, 0)),
             GOLD, width=panel_width)
    _polygon(pen, shoulder, upper_axis,
             ((-2, -2), (-1, -4), (1, -5), (1, -4)), GOLD_LIGHT, width=panel_width)
    _polygon(pen, shoulder, upper_axis,
             ((-1, 0), (1, -3), (3, -3), (3, 0), (2, 2), (0, 2)),
             NAVY_LIGHT, width=panel_width)
    _polygon(pen, shoulder, upper_axis,
             ((cap_end - 1, 1), (cap_end, 1), (cap_end, 3), (cap_end - 1, 4)),
             GOLD_SHADOW, width=panel_width)
    _polygon(pen, shoulder, upper_axis,
             ((cap_end - 2, -4), (cap_end - 1, -3), (cap_end, -1), (cap_end, 2),
              (cap_end - 1, 3), (cap_end - 2, 2), (cap_end - 2, -1), (cap_end - 3, -3)),
             GOLD, width=panel_width)
    _polygon(pen, shoulder, upper_axis,
             ((cap_end - 2, -4), (cap_end - 1, -3), (cap_end, -1), (cap_end - 2, 0)),
             GOLD_LIGHT, width=panel_width)

    # The gauntlet follows the forearm, leaving the shoulder rooted against the body.
    _polygon(pen, elbow, forearm_axis,
             ((-2, -2), (1, -4), (forearm_length - 1, -3), (forearm_length + 1, -2),
              (forearm_length + 1, 2), (forearm_length - 1, 3), (-1, 3)), INK)
    _polygon(pen, elbow, forearm_axis,
             ((-1, -2), (1, -3), (forearm_length - 1, -2), (forearm_length, -1),
              (forearm_length, 1), (forearm_length - 1, 2), (-1, 2)), NAVY)
    _polygon(pen, elbow, forearm_axis,
             ((-1, -1), (1, -2.5), (max(1, forearm_length - 2), -1.8),
              (max(1, forearm_length - 2), -.6), (0, .1)), NAVY_LIGHT)
    _polygon(pen, elbow, forearm_axis,
             ((forearm_length - 2, -3), (forearm_length, -2), (forearm_length, 2),
              (forearm_length - 2, 3), (forearm_length - 1, 0)), GOLD)
    _polygon(pen, elbow, forearm_axis,
             ((forearm_length - 2, -3), (forearm_length, -2), (forearm_length, -1),
              (forearm_length - 1, -1)), GOLD_LIGHT)
    return sleeve


def _glove(grip, arm_axis, view):
    hand = Image.new("RGBA", (GRID, GRID))
    pen = ImageDraw.Draw(hand)
    _polygon(pen, grip, arm_axis, ((-2, -2), (0, -3), (2, -2), (3, 0),
                                  (2, 2), (0, 3), (-2, 2)), INK)
    _polygon(pen, grip, arm_axis, ((-2, -1), (0, -2), (1, -1), (2, 1),
                                  (0, 2), (-2, 1)), LEATHER if view == "side" else NAVY)
    _polygon(pen, grip, arm_axis, ((0, -2), (2, -1), (2, 1), (1, 2),
                                  (0, 1)), GOLD if view == "side" else SKIN_SHADOW)
    _polygon(pen, grip, arm_axis, ((.5, -1), (2, -1), (2, 0), (1, .5)),
             GOLD_LIGHT if view == "side" else SKIN_LIGHT)
    return hand


def _saber(grip, tip):
    weapon = Image.new("RGBA", (GRID, GRID))
    pen = ImageDraw.Draw(weapon)
    axis = _axis(grip, tip)
    length = hypot(tip[0] - grip[0], tip[1] - grip[1])

    # Dark spine and pale bevel read as a single slender steel blade.
    _polygon(pen, grip, axis, ((3, -1.7), (8, -1.9), (length - 2, -.9), (length, 0),
                              (length - 2, 1.2), (8, 2), (3, 1.8)), INK)
    _polygon(pen, grip, axis, ((5, -1), (10, -1.2), (length - 1, 0), (length - 2, .7),
                              (8, 1.2), (5, 1.1)), STEEL_EDGE)
    _polygon(pen, grip, axis, ((5, -.7), (11, -.7), (length - 1, 0), (length - 4, .9),
                              (6, 1)), STEEL)
    _polygon(pen, grip, axis, ((5, -.4), (10, -.6), (length - 2, -.1),
                              (length - 5, .1), (7, .5)), STEEL_LIGHT)
    pen.line((_point(grip, axis, 6, -.15), _point(grip, axis, length - 2, -.15)),
             fill=STEEL_GLINT, width=1)

    # Enclose the blade root with a brass guard and seat its handle in the glove.
    _polygon(pen, grip, axis, ((-3, -1), (1, -1.4), (1, -4), (3, -4), (4, -3),
                              (4, 3), (3, 4), (1, 3), (1, 1), (-3, 1)), INK)
    _polygon(pen, grip, axis, ((-2.5, -.5), (2, -.5), (2, -3), (3, -3), (3.5, -1),
                              (3.5, 2.5), (2, 3), (2, .6), (-2.5, .6)), GOLD_SHADOW)
    _polygon(pen, grip, axis, ((2, -3), (3, -2.5), (3, -.5), (3.5, 2.5),
                              (2.5, 3), (2, 1)), GOLD_LIGHT)
    _polygon(pen, grip, axis, ((2, -2), (3, -2), (3, -.5), (2, 0)), GOLD_GLINT)
    return weapon


def draw_reprisal_swing(view, shoulder, grip, tip):
    """Rasterize a bent, connected weapon arm and saber at the supplied pose."""
    span = hypot(grip[0] - shoulder[0], grip[1] - shoulder[1])
    bend = 2.1 + max(0, 13 - span) * .30
    outward = -1 if view == "back" else 1
    elbow = (
        round(shoulder[0] + .49 * (grip[0] - shoulder[0]) + outward * bend * .36),
        round(shoulder[1] + .52 * (grip[1] - shoulder[1]) + bend),
    )
    return {
        "weapon-arm": _sleeve(shoulder, elbow, grip, view),
        "hand": _glove(grip, _axis(elbow, grip), view),
        "weapon": _saber(grip, tip),
    }
