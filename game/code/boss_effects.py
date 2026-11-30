"""Paint boss tells and contact effects on the projected battle canvas."""

from math import atan2, ceil, cos, floor, hypot, pi, sin, tau

import pico2d

from attack_effects import _ring, _shape_drawer, _stroke
from boss_motion import boss_pose
from skill_range_render import _center, _edge_strip, _edges, _paint


_INK = (36, 27, 48)
_HEAT = (229, 104, 57)
_GOLD = (255, 190, 89)
_FLASH = (255, 242, 193)
_STEAM = (184, 203, 205)
_COPPER = (157, 76, 50)
_TEAL = (95, 216, 203)
_LILAC = (195, 151, 248)
_PURPLE = (101, 58, 165)
_STONE = (148, 138, 160)
_AMBER = (244, 138, 46)
_EMBER = (175, 61, 33)
_MOSS = (149, 188, 73)
_LEAF = (208, 239, 125)
_BARK = (104, 72, 50)
_OCHRE = (221, 158, 73)
_FROST = (134, 214, 240)
_GHOST = (148, 163, 235)
_SPORE_GOLD = (235, 197, 94)
_SPORE_LIME = (175, 209, 93)
_VENOM = (86, 46, 123)
_VENOM_EDGE = (200, 165, 246)
_VENOM_SPARK = (201, 223, 133)
_BLUE_FIRE = (49, 93, 232)
_BLUE_CORE = (75, 199, 254)
_ICE_WHITE = (224, 249, 255)

# Widths below are measured at the 800 × 600 battle canvas.
_TELL_COLORS = {"drill": _HEAT, "bat": _LILAC, "lamp": _AMBER, "centipede-sweep": _PURPLE}
_FOREST_TELL_COLORS = {
    "forest-root-lash": _MOSS,
    "warden-slam": _OCHRE,
    "warden-fist-smash": _COPPER,
    "antler-charge": _FROST,
    "spore-cloud": _SPORE_GOLD,
}
_CASTLE_TELLS = {
    "castle-poison": (_VENOM, _VENOM_EDGE),
    "castle-fireball": (_BLUE_FIRE, _BLUE_CORE),
    "castle-seal": (_EMBER, _GOLD),
}
# Weapon-light centers measured in the native 160-pixel skill cels.
_WEAPON_SOCKETS = {
    "drill": ((34, 29), (30, 31), (29, 28), (39, 30), (33, 26), (32, 27)),
    "lamp": ((51, 60), (31, 41), (50, 83), (57, 55), (51, 20), (51, 58)),
}
_CASTLE_WEAPON_SOCKETS = ((29, 2), (52, 2), (47, 133), (77, 58),
                          (65, 14), (32, 2), (42, 2), (62, 97))
_FLAME = ((-8, 0), (-9, 6), (-5, 12), (-3, 8), (2, 22), (4, 19),
          (4, 11), (8, 15), (9, 7), (7, 2), (4, 0))
_SHARD = ((-5, -1), (-2, 6), (4, 8), (6, 2), (3, -5), (-2, -6))
_PUFF = ((-7, -3), (-9, 1), (-6, 6), (-1, 7), (2, 5),
         (6, 6), (9, 1), (8, -3), (3, -5), (0, -4), (-3, -5))
_PETAL = ((-5, -4), (-6, 1), (-2, 6), (3, 5), (7, 2), (2, -3))
_CASTLE_FLAME = ((-24, 0), (-14, 3), (-18, 7), (-7, 6), (-11, 11),
                 (2, 10), (12, 4), (15, 0), (12, -5), (4, -9), (-10, -7))
_CASTLE_SLAB = ((-10, -18), (-12, 6), (-6, 21), (4, 23), (12, 14),
                (13, -13), (5, -22))


def _unit_interval(value):
    return max(0.0, min(1.0, value))


def _lerp_pair(start, end, fraction):
    return tuple(left + (right - left) * fraction for left, right in zip(start, end))


def _pixel(draw, x, y, size, color, opacity):
    draw(((x, y + size), (x + size, y), (x, y - size), (x - size, y)), color, opacity)


def draw_boss_immunity_ribbon(renderer, x, y, radius, age, *, behind):
    """Draw each half of a gold orbit on its own side of the boss sprite."""
    draw = _shape_drawer(renderer, x, y, 1, angle=.14)
    height = radius * .31
    width = max(3, radius * .11)
    start = 0 if behind else pi
    head = (age * tau / .86 + 1.65 * pi) % tau
    _ring(draw, radius, height, width * .45, _AMBER, 96 if behind else 161,
          start=start, sweep=pi, segments=16)
    for arc, thickness, color, alpha in ((3.1, width, _AMBER, 221),
                                         (2.2, width * .75, _GOLD, 244),
                                         (.74, width * .4, _FLASH, 255)):
        for end in (head, head + tau):
            first = max(start, end - arc)
            sweep = min(start + pi, end) - first
            if sweep > 0:
                _ring(draw, radius, height, thickness, color, int(alpha * .72) if behind else alpha,
                      start=first, sweep=sweep, segments=ceil(sweep * 6))


def _footprint(event, tile_polygon):
    polygons = {}
    for cell in event.cells:
        polygon = tile_polygon(cell)
        if polygon is not None and len(polygon) >= 3:
            polygons[cell] = tuple(map(tuple, polygon))
    return polygons


def _draw_ground(renderer, polygons, warning, color, progress, *, lingering=False, warning_border=_GOLD):
    if not polygons:
        return
    if warning:
        pulse = .78 + .22 * cos(tau * (progress * (1 + progress) ** 2))
        strength = .38 + .62 * progress
        fill_alpha = round(22 + 58 * pulse * strength)
        border_alpha = round(158 + 87 * pulse * strength)
        border_color = _FLASH if progress > .80 and pulse > .82 else warning_border
    elif lingering:
        fade = max(.63, min(1.0, (1 - progress) * 16))
        fill_alpha = round((56 + 11 * cos(progress * tau * 4)) * fade)
        border_alpha = round(154 * fade)
        border_color = color
    else:
        strength = (1 - progress) ** 2
        fill_alpha = round(134 * strength)
        border_alpha = round(243 * strength)
        border_color = _FLASH
    boundary = {}
    for outline in polygons.values():
        center = _center(outline)
        for start, end in _edges(outline):
            key = tuple(sorted(tuple(round(v, 4) for v in point) for point in (start, end)))
            boundary.setdefault(key, []).append((start, end, center))
    _paint(renderer, polygons.values(), color, fill_alpha)
    _paint(renderer, (_edge_strip(*owners[0], 2) for owners in boundary.values()
                      if len(owners) == 1), border_color, border_alpha)


def _surface_center(polygon, canvas_bottom):
    x, y = _center(polygon)
    width = max(a for a, _ in polygon) - min(a for a, _ in polygon)
    return x, canvas_bottom - y, width


def _castle_socket(event, frame, monster_position):
    x, y, scale = monster_position(event.monster)
    dx, dy = _CASTLE_WEAPON_SOCKETS[frame]
    sign = -1 if event.facing == "left" else 1
    return x + sign * dx * scale, y + dy * scale, scale


def _socket(event, now, monster_position):
    if event.kind in _CASTLE_TELLS:
        pose = boss_pose(event, now)
        return _castle_socket(event, pose.frame if pose is not None else 0, monster_position)
    x, y, scale = monster_position(event.monster)
    offsets = _WEAPON_SOCKETS.get(event.kind)
    if offsets is None:
        return x, y + 33 * scale, scale
    pose = boss_pose(event, now)
    dx, dy = offsets[pose.frame if pose is not None else 0]
    sign = -1 if event.monster.direction == "left" else 1
    return x + sign * dx * scale, y + dy * scale, scale


def _drill_windup(renderer, source, target, charge):
    x, y, scale = source
    angle = atan2(target[1] - y, target[0] - x)
    draw = _shape_drawer(renderer, x, y, scale, angle)
    glow = round(96 + 140 * charge)
    # Offset arcs travel along the screw while the bit heats up.
    for index in range(4):
        offset = -16 + index * 7 + (charge * 24) % 7
        width = 9 - index * 1.25
        coil = ((offset - 4, -width), (offset + 2, -width * .78),
                (offset + 6, -2), (offset + 3, width * .55), (offset - 1, width))
        _stroke(draw, coil, 3.3, _COPPER, glow)
        _stroke(draw, coil, 1.3, _GOLD, glow)
        if charge >= .60:
            _pixel(draw, offset + 2, width * .75, 1.8, _FLASH, glow)
    for index in range(5):
        travel = (charge * 4 + index * .21) % 1.0
        _pixel(draw, -8 + travel * 27, (-1) ** index * (5 + travel * 11), 1.2,
               _HEAT, round(glow * (1 - travel)))


def _drill_burst(renderer, source, target, progress, available_width):
    x, y = target
    angle = atan2(y - source[1], x - source[0])
    strength = (1 - progress) ** 1.45
    unit = min(1.45, available_width / 50)
    draw = _shape_drawer(renderer, x, y + 2, unit, angle)
    reach = 9 + 13 * progress
    speed_line = ((-reach, -3), (-8, -8), (1, -8), (reach, -2),
                  (reach - 4, 2), (12, 2), (7, 6), (-5, 6))
    draw(speed_line, _COPPER, round(208 * strength))
    draw(((-reach * .77, -1), (-4, -5), (7, -4), (reach, -2), (7, 1), (-9, 1)),
         _HEAT, round(238 * strength))
    draw(((-5, -1.5), (4, -2.5), (reach - 3, -2), (6, 1), (-2, .8)),
         _FLASH, round(245 * strength))
    for index, side in enumerate((1, -1, 1, -1, 1, -1)):
        distance = (6 + index * 2.4) * (.28 + .60 * progress)
        dx = -9 + index * 5
        _stroke(draw, ((dx - 2, side * distance), (dx + 2 + progress * 3, side * (distance + 3))),
                1.4, _GOLD if index % 2 else _TEAL, round(254 * strength))


def _drill_exhaust(renderer, foot, direction, age, remaining):
    x, y, scale = foot
    sign = -1 if direction == "left" else 1
    fade = _unit_interval(remaining * 1.8)
    # Narrow pale stacks above the rear vent read as steam rather than damage.
    for index in range(5):
        rise = (age * 1.8 + index * .22) % 1.0
        draw = _shape_drawer(renderer, x - sign * (39 + rise * 18) * scale,
                             y + (81 + rise * 32) * scale, scale * (.36 + rise * .48), sign * .26)
        draw(_PUFF, _STEAM, round(152 * (1 - rise) * fade))
        draw(((-4, 2), (-1, 5), (2, 4), (4, 2), (0, 2)), _FLASH, round(83 * (1 - rise) * fade))


def _bat_dive(renderer, origin, destination, progress, scale):
    """Paint staggered wing silhouettes back along the dive's line of travel."""
    if progress <= 0:
        return
    angle = atan2(destination[1] - origin[1], destination[0] - origin[0])
    for index, trail in enumerate((.05, .19, .36)):
        phase = max(0.0, progress - trail)
        x, y = _lerp_pair(origin, destination, phase * phase)
        draw = _shape_drawer(renderer, x, y + 6 * scale, scale, angle)
        span = 19 - 3 * index
        ink = round(173 * (1 - index * .20) * min(1.0, progress * 3))
        for side in (-1, 1):
            draw(((-17, 0), (-18, side * (span - 6)), (-31, side * span),
                  (-22, side * (span + 4)), (-9, side * (span - 1)),
                  (2, side * 3), (-6, 0)), _PURPLE, ink)
            _stroke(draw, ((-28, side * span), (-18, side * (span - 4)), (-4, side * 3)),
                    1.2, _LILAC, min(255, ink + 24))


def _bat_debris(renderer, x, y, width, progress):
    unit = min(1.35, width / 48)
    dark = round(177 * (1 - progress))
    draw = _shape_drawer(renderer, x, y + 3, unit)
    for side in (-1, 1):
        front = side * (8 + 11 * progress)
        draw(((0, 0), (front, 3), (front * .63, 10), (front * .41, 8),
              (front * .13, 14), (0, 6)), _INK, dark)
        draw(((0, 1), (front * .88, 4), (front * .49, 7), (front * .21, 12),
              (front * .24, 4)), _LILAC, round(dark * 1.38))
        for index in range(3):
            dx = side * (4 + 4.5 * index) * (.8 + .55 * progress)
            dy = 5 + (10 + index * 3) * sin(progress * 2.8)
            fragment = _shape_drawer(renderer, x + dx * unit, y + dy * unit,
                                     unit * (.65 - index * .07), side * (.24 + progress))
            fragment(_SHARD, _STONE, dark)
            fragment(((-2, 5), (3, 7), (4, 4), (0, 3)), _FLASH, dark)


def _lantern_beam(renderer, source, target, charge):
    x, y, scale = source
    dx, dy = target[0] - x, target[1] - y
    angle = atan2(dy, dx)
    length = hypot(dx, dy) / max(scale, .01)
    opacity = round(72 + charge * 117)
    draw = _shape_drawer(renderer, x, y, scale, angle)
    draw(((0, -3), (length, -4.5), (length, 4.5), (0, 3)), _AMBER, round(opacity * .34))
    draw(((0, -1), (length, -1.5), (length, 1.5), (0, 1)), _GOLD, opacity)
    _pixel(draw, 0, 0, 3 + charge * 2, _FLASH, opacity)
    _pixel(draw, length, 0, 3.1, _FLASH, opacity)


def _lantern_fire(renderer, x, y, width, progress):
    unit = min(1.38, width / 46)
    stretch = min(1.0, .39 + 4.4 * progress)
    opacity = round(248 * (1 - progress) ** .82)
    for side, height in ((-1, .72), (0, 1.12), (1, .88)):
        flame = _shape_drawer(renderer, x + side * 8.5 * unit, y, unit * stretch * height,
                              -side * (.10 + .22 * progress))
        flame(_FLAME, _EMBER, opacity)
        flame(((-5, 1), (-5, 8), (-1, 6), (2, 17), (4, 10), (6, 12), (5, 2), (2, 0)), _AMBER, opacity)
        flame(((-3, 0), (-4, 4), (0, 4), (2, 11), (3, 5), (4, 2), (2, 0)), _FLASH, opacity)
    sparkle = _shape_drawer(renderer, x, y, unit)
    for index, offset in enumerate((-13, -8, -3, 5, 11, 15)):
        _pixel(sparkle, offset * (.45 + progress * .44), 6 + (10 + index * 2) * progress,
               2 - progress, _GOLD, round(opacity * .84))


def _centipede_sweep_charge(renderer, source, charge):
    x, y, scale = source
    draw = _shape_drawer(renderer, x, y - 8 * scale, scale)
    opening = 11 + (1 - charge) * 13
    opacity = round(95 + 148 * charge)
    for side in (-1, 1):
        claw = ((side * opening, -4), (side * (opening + 7), 4),
                (side * (opening + 5), 15), (side * (opening - 2), 21),
                (side * (opening - 5), 17), (side * (opening - 2), 10), (side * (opening - 1), 1))
        draw(claw, _PURPLE, opacity)
        _stroke(draw, claw[:4], 1.8, _LILAC, opacity)
        _pixel(draw, side * (opening + 5), 15, 1.7 + charge, _FLASH, opacity)


def _centipede_sweep_impact(renderer, origin, x, y, width, progress):
    angle = atan2(y - origin[1], x - origin[0])
    draw = _shape_drawer(renderer, x, y + 2, min(1.16, width / 47), angle)
    reach = 9 * progress
    blade = ((-10 + reach, -13), (-3 + reach, -9), (3 + reach, 0),
             (-1 + reach, 8), (-9 + reach, 13), (-5 + reach, 6),
             (-4 + reach, 0), (-6 + reach, -7))
    opacity = round(254 * (1 - progress) ** 1.5)
    draw(blade, _PURPLE, opacity)
    _stroke(draw, blade[:5], 2.6, _LILAC, opacity)
    _stroke(draw, blade[1:4], 1.1, _FLASH, opacity)
    for side in (-1, 1):
        _pixel(draw, 3 + reach, side * (9 + reach / 2), 2 - progress, _LILAC, opacity)


def _draw_attack(renderer, event, now, position_on_map, monster_position, polygons, canvas_bottom):
    charge = _unit_interval((now - event.started_at) / max(.001, event.impact_at - event.started_at))
    target = (_surface_center(polygons[event.target], canvas_bottom)[:2] if event.target in polygons
              else position_on_map(event.target)[:2])
    source = _socket(event, now, monster_position)
    if now < event.impact_at:
        if event.kind == "drill":
            _drill_windup(renderer, source, target, charge)
        elif event.kind == "bat":
            x, y, scale = position_on_map(event.origin)
            _bat_dive(renderer, (x, y + 43 * scale), target, _unit_interval((charge - .64) / .36), scale)
        elif event.kind == "lamp":
            _lantern_beam(renderer, source, target, charge)
        elif event.kind == "centipede-sweep":
            _centipede_sweep_charge(renderer, source, charge)
        return
    age = now - event.impact_at
    if event.kind == "drill":
        _drill_exhaust(renderer, monster_position(event.monster), event.monster.direction, age, event.ends_at - now)
    if age >= .51:
        return
    progress = age / .51
    for polygon in polygons.values():
        x, y, width = _surface_center(polygon, canvas_bottom)
        if event.kind == "drill":
            _drill_burst(renderer, source, (x, y), progress, width)
        elif event.kind == "bat":
            _bat_debris(renderer, x, y, width, progress)
        elif event.kind == "lamp":
            _lantern_fire(renderer, x, y, width, progress)
        elif event.kind == "centipede-sweep":
            _centipede_sweep_impact(renderer, target, x, y, width, progress)


def _draw_split(renderer, event, position_on_map, progress):
    x, y, scale = position_on_map(event.origin)
    strength = (1 - progress) ** .78
    for branch in event.cells:
        tx, ty, _ = position_on_map(branch)
        angle = atan2(ty - y, tx - x)
        length = hypot(tx - x, ty - y) / scale
        if length > 1:
            draw = _shape_drawer(renderer, x, y + 3, scale, angle)
            reach = length * (.27 + .56 * min(1.0, progress * 2.8))
            root = ((0, 0), (.31 * reach, 3), (.55 * reach, -1), (.81 * reach, 2), (reach, 0))
            _stroke(draw, root, 4.5 * strength, _BARK, round(211 * strength))
            _stroke(draw, root, 1.65, _LEAF, round(218 * strength))
    for side in (-1, 1):
        draw = _shape_drawer(renderer, x + side * 9 * progress * scale, y + 3, scale)
        fork = ((-side * 4, 0), (side * 8, 4), (side * 17, 3 + 4 * progress), (side * 24, 7))
        _stroke(draw, fork, 5 * strength, _BARK, round(192 * strength))
        _stroke(draw, fork[1:], 1.7, _LEAF, round(209 * strength))
        for index in range(4):
            spread = (5 + index * 5) * (.4 + .84 * progress)
            lift = (12 + index * 4) * (1.1 * sin(progress * 2.65))
            petal = _shape_drawer(renderer, x + side * spread * scale, y + (lift + 8) * scale,
                                  scale * (1 - .41 * progress), side * (index * .61 + progress * 1.55))
            petal(_PETAL, _MOSS if index % 2 else _LEAF, round(241 * strength))
            petal(((-4, 0), (0, 3), (4, 2), (0, 1)), _FLASH, round(165 * strength))


def _draw_castle_ward(renderer, event, now, monster_position, progress):
    x, y, scale = monster_position(event.monster)
    y += 31 * scale
    rebuild = event.kind == "castle-shield-renew"
    if not rebuild:
        burst = (now - event.started_at) / .48
        if burst >= 1.0:
            # Fractured armor is lit on the boss for the full vulnerability window.
            draw = _shape_drawer(renderer, x, y, scale)
            opacity = round((111 + 80 * sin(tau * (now - event.started_at) * .98) ** 2)
                            * _unit_interval((event.ends_at - now) * 3.1))
            fissure = ((-11, 14), (-3, 10), (-4, 3), (4, 3), (2, -4), (10, -11))
            _stroke(draw, fissure, 3.6, _EMBER, opacity)
            _stroke(draw, fissure, 1.2, _GOLD, opacity)
            _pixel(draw, 5, 6, 1.8, _FLASH, opacity)
            return
        progress = burst
    distance = 1 - progress if rebuild else progress
    glow = sin(progress * 2.2) if rebuild else (1 - progress) ** 1.38
    for index in range(8):
        angle = tau * index / 8 + .54 * distance
        cx = x + cos(angle) * (12 + 36 * distance) * scale
        cy = y + sin(angle) * (19 + 27 * distance) * scale
        draw = _shape_drawer(renderer, cx, cy, scale * (1.3 - distance * .39), angle - distance * 2)
        draw(_SHARD, _PURPLE, round(224 * glow))
        draw(((-4, 0), (-2, 6), (4, 8), (6, 2), (0, .5)), _LILAC, round(237 * glow))
        _stroke(draw, ((-2, 6), (4, 8), (6, 2)), 1.45, _FLASH, round(254 * glow))
    if rebuild and progress > .71:
        draw = _shape_drawer(renderer, x, y, scale)
        guard = ((-18, 6), (-12, 18), (0, 22), (13, 17), (18, 7), (15, -11),
                 (0, -20), (-15, -11), (-18, 6))
        _stroke(draw, guard, 4.0, _PURPLE, round(174 * glow))
        _stroke(draw, guard, 1.6, _LILAC, round(250 * glow))
        _stroke(draw, guard[1:5], 1.0, _FLASH, round(248 * glow))


def _draw_centipede_guard(renderer, event, monster_position, progress):
    x, y, scale = monster_position(event.monster)
    dx = event.target[0] - event.origin[0]
    facing_left = dx < 0 if abs(dx) > 1e-9 else event.monster.direction == "left"
    sign = -1 if facing_left else 1
    strength = (1 - progress) ** .84
    draw = _shape_drawer(renderer, x + sign * 29 * scale, y + 35 * scale, scale)
    for index in range(3):
        dx = sign * index * 4
        dy = (index - 1) * 8
        facet = ((dx - 4 * sign, dy - 4), (dx - 2 * sign, dy + 5),
                 (dx + 3 * sign, dy + 6), (dx + 8 * sign, dy), (dx + 3 * sign, dy - 6))
        draw(facet, _COPPER, round(170 * strength))
        _stroke(draw, facet[1:4], 2.1, _GOLD, round(234 * strength))
        _pixel(draw, dx + (11 + progress * 14) * sign, dy + progress * 8,
               2.4 - progress, _FLASH, round(244 * strength))


def _forest_root(renderer, source, center, width, progress, warning):
    x, y = center
    angle = atan2(y - source[1], x - source[0])
    draw = _shape_drawer(renderer, x, y + 2, min(1.25, width / 48), angle)
    strength = .42 + .58 * progress if warning else (1 - progress) ** .72
    extension = .38 + .62 * progress if warning else min(1, .87 + progress * 3.6)
    lift = 2 * progress if warning else 3 + 5 * sin(progress * pi)
    root = ((-16, -4), (-11, 1), (-5, -2), (0, lift), (8 * extension, lift - 2),
            (17 * extension, lift + 4))
    _stroke(draw, root, 5.2 if warning else 8.6, _BARK, round(244 * strength))
    _stroke(draw, root, 2.3 if warning else 3.8, _MOSS, round(255 * strength))
    if not warning:
        for index, x in enumerate((-8, -1, 7)):
            height = 3 + 3 * (index % 2)
            branch = ((x - 2, lift), (x + 7, lift + height + 4), (x + 5, lift + height),
                      (x + 7, lift + 1), (x + 2, lift - 2))
            draw(branch, _LEAF, round(245 * strength))
            _pixel(draw, x + 4 + 4 * progress, lift + 7 + 5 * progress,
                   2.15 - progress, _FLASH, round(241 * strength))


def _forest_slam(renderer, x, y, width, progress, warning, detached, center):
    unit = min(1.25, width / 47)
    draw = _shape_drawer(renderer, x, y + 1, unit)
    strength = .40 + .47 * progress if warning else (1 - progress) ** .74
    color = _COPPER if detached else _OCHRE
    if center and not warning:
        lift = 7 + 7 * sin(progress * pi)
        burst = ((-11, 0), (-12, lift - 1), (-5, lift - 5), (-1, lift + 8),
                 (4, lift - 4), (12, lift + 2), (11, 2), (3, -2))
        draw(burst, _BARK, round(213 * strength))
        draw(((-7, 2), (-5, lift - 3), (0, lift + 6), (4, lift - 4), (9, lift + .5),
              (7, 2), (1, 0)), _OCHRE, round(229 * strength))
        _stroke(draw, ((-8, -1), (1, 2), (9, 0)), 1.6, _FLASH, round(236 * strength))
    for direction in (-1, 1):
        spread = (6 + 8 * progress) if warning else (13 + 4 * progress)
        fracture = ((0, 1), (direction * spread * .38, 3), (direction * spread * .55, 0),
                    (direction * spread, 2))
        _stroke(draw, fracture, 4.3, _BARK, round(231 * strength))
        _stroke(draw, fracture, 1.45, color, round(244 * strength))
        if warning:
            continue
        for index in range(3):
            dx = direction * (3 + index * 4) * (.8 + .48 * progress)
            dy = (9 + index * 4.6) * sin(progress * 2.75)
            chip = _shape_drawer(renderer, x + dx * unit, y + (dy + 4) * unit,
                                 unit * (.58 - .061 * index), direction * (progress + index * .31))
            chip(_SHARD, _BARK, round(230 * strength))
            chip(((-4, 1), (-2, 6), (4, 8), (3, 3), (0, 1)), color, round(245 * strength))


def _antler_tracks(renderer, event, polygons, canvas_bottom, progress, warning):
    tracks = getattr(event, "paths", ()) or (tuple(polygons),)
    for index, track in enumerate(tracks):
        tiles = tuple(dict.fromkeys(tuple(floor(axis + .5) for axis in point) for point in track))
        for step, cell in enumerate(tiles):
            polygon = polygons.get(cell)
            if polygon is None:
                continue
            x, y, width = _surface_center(polygon, canvas_bottom)
            next_step = step + 1 if step + 1 < len(tiles) else step - 1
            adjacent = polygons.get(tiles[next_step]) if next_step >= 0 else None
            if adjacent is None:
                angle = 0
            else:
                tx, ty, _ = _surface_center(adjacent, canvas_bottom)
                sign = 1 if next_step > step else -1
                angle = atan2((ty - y) * sign, (tx - x) * sign)
            draw = _shape_drawer(renderer, x, y + 1, min(1.28, width / 45), angle)
            strength = .46 + .47 * progress if warning else (1 - progress) ** 1.27
            pulse = max(0.0, 1 - abs(progress * len(tiles) - step))
            strength *= .70 + .30 * pulse
            color = _FROST if index == 0 else _GHOST
            stroke = 12 if warning else 11 + 7 * progress
            for side in (-1, 1):
                # The narrow split tines remain inside each marked tile.
                trace = ((-stroke, side * 6), (-2, side * 3), (4, side * 5), (stroke, side * 1))
                _stroke(draw, trace, 3.5, _PURPLE, round(198 * strength))
                _stroke(draw, trace, 1.7 if not warning else 1.2, color, round(253 * strength))
            if not warning:
                draw(((-9, 0), (0, -2), (9, 0), (0, 2)), color, round(240 * strength))
                _pixel(draw, progress * 6, 2.2, 2.6 - progress, _FLASH, round(246 * strength))


def _spore_patches(renderer, event, polygons, canvas_bottom, now, warning, behind_units,
                   position_on_map, monster_position):
    groups = getattr(event, "affected_groups", ()) or (tuple(polygons),)
    elapsed = (now - event.started_at) if warning else (now - event.impact_at)
    duration = (event.impact_at - event.started_at) if warning else (event.ends_at - event.impact_at)
    progress = _unit_interval(elapsed / max(.001, duration))
    if warning and not behind_units and (paths := getattr(event, "paths", ())):
        x, y, scale = monster_position(event.monster)
        back = 1 if event.monster.direction == "left" else -1
        source = (x + back * 15 * scale, y + 58 * scale)
        for index, path in enumerate(paths):
            target = position_on_map(path[-1])
            color = _SPORE_GOLD if index == 0 else _SPORE_LIME
            for trail in (0.0, .10, .20):
                travel = _unit_interval((progress - trail) * 1.25)
                tx, ty = _lerp_pair(source, target[:2], travel)
                ty += 19 * scale * sin(travel * pi)
                draw = _shape_drawer(renderer, tx, ty, max(.48, .79 * scale))
                _pixel(draw, 0, 0, 2.8 - trail * 4, color, round(220 * min(1, travel * 6)))
    for group_index, group in enumerate(groups):
        area = {cell: polygons[cell] for cell in group if cell in polygons}
        color = _SPORE_GOLD if group_index % 2 == 0 else _SPORE_LIME
        if behind_units:
            _draw_ground(renderer, area, warning, color, progress, lingering=not warning)
            continue
        for cell, polygon in area.items():
            x, y, width = _surface_center(polygon, canvas_bottom)
            unit = min(1.25, width / 47)
            if warning:
                draw = _shape_drawer(renderer, x, y + 3, unit)
                for index, dx in enumerate((-7, 0, 7)):
                    lift = index % 2 * 3
                    _pixel(draw, dx, lift + progress * 3, 1.45 + progress, color,
                           round(130 + 106 * progress))
                continue
            fade = max(.63, min(1, (1 - progress) * 16))
            for index in range(3):
                rise = (elapsed * .68 + index * .28 + (cell[0] - cell[1]) * .14) % 1
                dx = (index - 1) * (8 + rise * 3) + sin(elapsed * 4 + index) * 1.5
                draw = _shape_drawer(renderer, x + dx * unit, y + (6 + 12 * rise) * unit,
                                     unit * (.57 + .52 * rise))
                opacity = round((147 - 62 * rise) * fade)
                draw(_PUFF, _BARK, opacity)
                draw(((-7, 1), (-4, 5), (0, 5), (2, 3), (5, 4), (7, 1), (5, -2), (1, 0), (-4, -2)),
                     color, min(255, opacity + 29))
                _pixel(draw, -2 + index * 1.4, 3 + rise * 1.5, 1.4, _FLASH, opacity)
                _pixel(draw, 1 + index * .7, 9 + rise * 4, 1.3, color, opacity)


def _warden_transition(renderer, event, position_on_map, now, progress):
    detached = event.kind == "warden-detach"
    start = position_on_map(event.origin)
    target = position_on_map(event.target)
    travel = _unit_interval((now - event.started_at) / max(.001, event.impact_at - event.started_at))
    x, y = _lerp_pair(start[:2], target[:2], travel) if detached else target[:2]
    scale = target[2]
    strength = (1 - progress) ** .76
    if detached and now < event.impact_at:
        reach = hypot(target[0] - start[0], target[1] - start[1]) / max(.01, scale)
        angle = atan2(target[1] - start[1], target[0] - start[0])
        draw = _shape_drawer(renderer, x, y + 4, scale, angle)
        root = ((-.25 * reach, 2), (-.14 * reach, -2), (0, 2), (.14 * reach, 1))
        _stroke(draw, root, 6 * strength, _BARK, round(217 * strength))
        _stroke(draw, root, 2.2, _OCHRE, round(243 * strength))
    for index in range(6):
        angle = index * tau / 6 + .2
        distance = 8 + progress * (10 if detached else 18)
        twig = _shape_drawer(renderer, x + cos(angle) * distance * scale,
                              y + (7 + sin(angle) * distance + 8 * sin(progress * 3.0)) * scale,
                              scale * (.65 - progress * .24), angle + progress)
        twig(_SHARD, _BARK, round(243 * strength))
        twig(((-3, 1), (-2, 6), (4, 8), (3, 3), (0, 1)), _OCHRE, round(242 * strength))


def _draw_forest_attack(renderer, event, now, tile_polygon, position_on_map, monster_position,
                        canvas_bottom, behind_units):
    polygons = _footprint(event, tile_polygon)
    warning = now < event.impact_at
    if event.kind == "spore-cloud":
        _spore_patches(renderer, event, polygons, canvas_bottom, now, warning, behind_units,
                       position_on_map, monster_position)
        return
    progress = _unit_interval((now - event.started_at) / max(.001, event.impact_at - event.started_at)
                              if warning else (now - event.impact_at) / .42)
    if behind_units:
        _draw_ground(renderer, polygons, warning, _FOREST_TELL_COLORS[event.kind], progress)
    elif event.kind == "antler-charge":
        _antler_tracks(renderer, event, polygons, canvas_bottom, progress, warning)
    else:
        source = monster_position(event.monster)
        for cell, polygon in polygons.items():
            x, y, width = _surface_center(polygon, canvas_bottom)
            if event.kind == "forest-root-lash":
                _forest_root(renderer, source, (x, y), width, progress, warning)
            else:
                _forest_slam(renderer, x, y, width, progress, warning, event.kind == "warden-fist-smash",
                             center=cell == event.target)


def _castle_sword_light(renderer, source, target, progress, color, edge):
    x, y, scale = source
    angle = atan2(target[1] - y, target[0] - x)
    draw = _shape_drawer(renderer, x, y, scale, angle)
    intensity = .35 + .65 * progress
    for side in (-1, 1):
        length = 5 + 12 * progress
        ribbon = ((-length, side * 9), (-6, side * 4), (0, side * 2),
                  (length, side * (4 + 3 * side)))
        _stroke(draw, ribbon, 3, color, round(214 * intensity))
        _stroke(draw, ribbon[1:], 1.25, edge, round(242 * intensity))
        _pixel(draw, -4 + length * .77, side * 5, 2, edge, round(218 * intensity))
    _pixel(draw, 0, 0, 2.2 + 2.2 * progress, _ICE_WHITE, round(247 * intensity))


def _castle_poison(renderer, polygons, canvas_bottom, now, impact_at, progress, warning):
    for cell, polygon in polygons.items():
        x, y, width = _surface_center(polygon, canvas_bottom)
        scale = min(1.2, width / 47)
        if warning:
            draw = _shape_drawer(renderer, x, y + 1, scale)
            for dx in (-9, 0, 9):
                _pixel(draw, dx, 3 + progress * 3, 1.8, _VENOM_SPARK, round(140 + 110 * progress))
            continue
        fade = min(1.0, (1 - progress) * 10)
        age = now - impact_at
        # Each plume starts inside a damaged tile, not along the line from the sword.
        for index in range(3):
            rise = (age * .8 + index * .29 + (cell[0] + cell[1]) * .18) % 1
            dx = (index - 1) * (7 + 4 * rise) + 2 * sin(age * 3 + index)
            lum = round((219 - 138 * rise) * fade)
            draw = _shape_drawer(renderer, x + dx * scale, y + (5 + 16 * rise) * scale,
                                 scale * (.62 + rise * .65))
            draw(_PUFF, _INK, lum)
            draw(((-7, 0), (-3, 5), (2, 3), (5, 5), (8, 1), (4, -3), (-3, -4)), _VENOM, lum)
            _stroke(draw, ((-6, 2), (-3, 4), (1, 3)), 1.12, _VENOM_EDGE, round(lum * .74))
            _pixel(draw, 2, 4 + 4 * rise, 1.2, _VENOM_SPARK, lum)


def _castle_fireballs(renderer, event, now, source, polygons, canvas_bottom, position_on_map):
    for fireball in event.fireballs:
        point = fireball.position(now)
        if point is not None:
            x, y, scale = position_on_map(point)
            launch = position_on_map(fireball.path[0])
            step = position_on_map(fireball.path[1])
            separation = hypot(step[0] - launch[0], step[1] - launch[1])
            launch_weight = 1 - _unit_interval(hypot(x - launch[0], y - launch[1]) / max(1, separation))
            # Let the flame leave the blade, then settle onto its collision lane on the first step.
            x += (source[0] - launch[0]) * launch_weight
            y += (source[1] - launch[1]) * launch_weight + 16 * scale * (1 - launch_weight)
            ahead = fireball.position(now + .03)
            start, end = (position_on_map(point), position_on_map(ahead)) if ahead is not None else (
                launch, position_on_map(fireball.path[-1]))
            angle = atan2(end[1] - start[1], end[0] - start[0])
            pulse = .92 + .08 * cos(tau * (now - fireball.starts_at) * 11)
            draw = _shape_drawer(renderer, x, y, scale * pulse, angle)
            draw(_CASTLE_FLAME, _INK, 225)
            draw(((-23, 0), (-12, 1), (-14, 6), (-4, 5), (3, 9), (12, 3), (13, -2),
                  (5, -6), (-6, -5)), _BLUE_FIRE, 245)
            draw(((-16, 0), (-2, 5), (6, 5), (12, 1), (7, -4), (-1, -4)), _BLUE_CORE, 255)
            draw(((-6, 0), (3, 3), (9, 1), (5, -2), (-1, -2)), _ICE_WHITE, 252)
            for index in range(3):
                trail = (now * 13 + index / 3) % 1
                _pixel(draw, -16 - 14 * trail, (-1) ** index * (2 + trail * 5),
                       1.8 - trail, _BLUE_CORE, round(217 * (1 - trail)))
        if fireball.hit_at is None or fireball.hit_cell not in polygons:
            continue
        age = now - fireball.hit_at
        if not 0 <= age < .28:
            continue
        x, y, width = _surface_center(polygons[fireball.hit_cell], canvas_bottom)
        scale = min(1.24, width / 47)
        strength = 1 - age / .28
        for side in (-1, 0, 1):
            draw = _shape_drawer(renderer, x + side * 7 * scale, y + 3 * scale,
                                 scale * (1.0 + .23 * strength), -.16 * side)
            draw(_FLAME, _BLUE_FIRE, round(230 * strength))
            draw(((-4, 0), (-3, 7), (1, 16), (3, 7), (5, 3), (3, 0)),
                 _ICE_WHITE, round(252 * strength))


def _castle_flame_tracks(renderer, event, polygons, canvas_bottom, position_on_map, progress):
    # One row of arrows per launch lane, even where adjacent tile outlines join.
    for fireball in event.fireballs:
        if fireball.starts_at != event.impact_at:
            continue
        for start, cell in zip(fireball.path, fireball.path[1:]):
            if cell not in polygons:
                continue
            x, y, width = _surface_center(polygons[cell], canvas_bottom)
            sx, sy, _ = position_on_map(start)
            angle = atan2(y - sy, x - sx)
            draw = _shape_drawer(renderer, x, y + 1, min(1.05, width / 52), angle)
            for dx in (-5, 3):
                _stroke(draw, ((dx - 3, -3), (dx + 2, 0), (dx - 3, 3)),
                        1.7, _ICE_WHITE, round(99 + 110 * progress))


def _castle_seal(renderer, event, source, progress, warning, now):
    x, y, scale = source
    if warning:
        # Pips correspond to actual remaining strikes; holes stay visible after each hit.
        count = event.hits_left
        draw = _shape_drawer(renderer, x, y + 118 * scale, scale)
        for index in range(6):
            dx = (index - 2.5) * 7.5
            _pixel(draw, dx, 0, 3.45, _INK, 246)
            _pixel(draw, dx, 0, 2.26, _GOLD if index < count else _STONE, 255 if index < count else 122)
    for index, side in enumerate((-1, 1)):
        distance = 24 + 36 * progress if not warning else 23 + 3 * sin(progress * tau + index)
        rise = (10 * sin(progress * pi)) if not warning else 6 + index * 8
        opacity = round(234 * (1 - progress) ** .92) if not warning else 238
        draw = _shape_drawer(renderer, x + side * distance * scale, y + (49 + rise) * scale,
                             scale * (.95 - .22 * progress if not warning else .95),
                             side * (-.19 - progress * .81) if not warning else side * -.20)
        draw(_CASTLE_SLAB, _INK, opacity)
        draw(((-7, -15), (-9, 7), (-5, 18), (4, 19), (9, 12), (7, -13), (2, -17)),
             _STONE, opacity)
        _stroke(draw, ((-8, 6), (-4, 16), (4, 17), (8, 11)), 2, _FLASH, opacity)
        if not warning or event.hits_left <= 5 - index:
            fracture = ((3, 16), (-2, 8), (3, 2), (-4, -4), (-2, -14))
            _stroke(draw, fracture, 3.3, _INK, opacity)
            _stroke(draw, fracture[1:-1], 1.16, _GOLD, opacity)
        if not warning:
            _pixel(draw, -4 + progress * 3, 11 + progress * 12, 2, _GOLD, opacity)
            _pixel(draw, 5 - progress * 3, -5 - progress * 8, 1.7, _FLASH, opacity)
    if warning and event.hits_left <= 2:
        draw = _shape_drawer(renderer, x, y + 66 * scale, scale)
        _pixel(draw, 0, 0, 2 + 2 * sin(now * 14) ** 2, _FLASH, 211)


def _castle_slam(renderer, polygons, canvas_bottom, source, progress):
    """Show the crystal blade's impact inside the same tiles as the warning."""
    strength = (1 - progress) ** 1.45
    for polygon in polygons.values():
        x, y, width = _surface_center(polygon, canvas_bottom)
        angle = atan2(y - source[1], x - source[0])
        draw = _shape_drawer(renderer, x, y, min(1.1, width / 57), angle)
        wave = ((-20, -3), (-13, 6), (0, 10), (12, 7), (20, 0),
                (9, 2), (-1, 2), (-10, -1))
        draw(wave, _BLUE_FIRE, round(234 * strength))
        _stroke(draw, wave[1:5], 3.0, _BLUE_CORE, round(251 * strength))
        _stroke(draw, wave[2:5], 1.15, _ICE_WHITE, round(250 * strength))
        for side in (-1, 1):
            drift = 4 + 9 * progress
            draw(((side * drift, -6), (side * (drift + 5), 0),
                  (side * (drift + 2), 2)), _STONE, round(243 * strength))
            _pixel(draw, side * (5 + 12 * progress), -9 + 4 * progress,
                   1.7, _GOLD, round(215 * strength))


def _draw_castle_attack(renderer, event, now, tile_polygon, position_on_map, monster_position,
                        canvas_bottom, behind_units):
    color, edge = _CASTLE_TELLS[event.kind]
    polygons = _footprint(event, tile_polygon)
    age = now - event.impact_at
    warning = age < 0
    poison = event.kind == "castle-poison"
    fireball = event.kind == "castle-fireball"
    phase_duration = event.impact_at - event.started_at if warning else (
        event.ends_at - event.impact_at if poison else .38)
    progress = _unit_interval((now - (event.started_at if warning else event.impact_at)) / max(.001, phase_duration))
    if behind_units:
        if not fireball or warning or any(now < ball.starts_at for ball in event.fireballs):
            _draw_ground(renderer, polygons, warning or fireball, color, progress,
                         lingering=poison and not warning, warning_border=edge)
        return

    target = position_on_map(event.target)
    source = _socket(event, now, monster_position)
    if warning:
        _castle_sword_light(renderer, source, target, progress, color, edge)
    if poison:
        _castle_poison(renderer, polygons, canvas_bottom, now, event.impact_at, progress, warning)
    elif fireball:
        if warning:
            _castle_flame_tracks(renderer, event, polygons, canvas_bottom, position_on_map, progress)
        release_tip = _castle_socket(event, 3, monster_position)
        _castle_fireballs(renderer, event, now, release_tip, polygons, canvas_bottom, position_on_map)
    elif warning:
        _castle_seal(renderer, event, monster_position(event.monster), progress, True, now)
    elif age < .42:
        _castle_slam(renderer, polygons, canvas_bottom, source, _unit_interval(age / .42))


def draw_boss_effects(renderer, events, now, *, tile_polygon, position_on_map, monster_position,
                      behind_units=False):
    """Use one set of frozen logical damage cells for the warning and the impact."""
    canvas_bottom = pico2d.get_canvas_height() - 1
    for event in events:
        if not event.started_at <= now < event.ends_at:
            continue
        if event.kind in _CASTLE_TELLS:
            _draw_castle_attack(renderer, event, now, tile_polygon, position_on_map, monster_position,
                                canvas_bottom, behind_units)
            continue
        if event.kind in _FOREST_TELL_COLORS:
            _draw_forest_attack(renderer, event, now, tile_polygon, position_on_map, monster_position,
                                canvas_bottom, behind_units)
            continue
        if event.kind in _TELL_COLORS:
            warning = now < event.impact_at
            progress = _unit_interval((now - event.started_at) / max(.001, event.impact_at - event.started_at)
                                      if warning else (now - event.impact_at) / .33)
            polygons = _footprint(event, tile_polygon)
            if behind_units:
                _draw_ground(renderer, polygons, warning, _TELL_COLORS[event.kind], progress)
            else:
                _draw_attack(renderer, event, now, position_on_map, monster_position, polygons, canvas_bottom)
            continue
        progress = _unit_interval((now - event.started_at) / max(.001, event.ends_at - event.started_at))
        if behind_units:
            if event.kind == "forest-split":
                _draw_split(renderer, event, position_on_map, progress)
        elif event.kind == "castle-seal-break":
            burst = _unit_interval((now - event.impact_at) / .72)
            if burst < 1:
                _castle_seal(renderer, event, monster_position(event.monster), burst, False, now)
        elif event.kind in ("castle-shield-break", "castle-shield-renew"):
            _draw_castle_ward(renderer, event, now, monster_position, progress)
        elif event.kind == "centipede-guard":
            _draw_centipede_guard(renderer, event, monster_position, progress)
        elif event.kind in ("warden-detach", "warden-fist-break"):
            _warden_transition(renderer, event, position_on_map, now, progress)
