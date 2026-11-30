"""Painted specialist weapons, target tethers, skill fields and summoned-device accents."""

from functools import lru_cache
from math import atan2, cos, hypot, pi, sin

import pico2d
import painted_effects
from caster_spell_art import registered_sockets
from expedition_spell_art import _ribbon
from specialist_devices import TRAP_FUSE


# Shadow, edge and lateral motion of the thread between the actual source and target.
MATERIALS = {
    "curse-doll": ((96, 34, 73), (235, 125, 161), 5),
    "shadow-corrosion": ((81, 40, 98), (185, 224, 71), 7),
    "tidal-vortex": ((44, 82, 158), (175, 225, 247), 10),
    "nitrogen-cannon": ((55, 142, 157), (195, 249, 226), 2),
    "antigravity-field": ((163, 66, 103), (255, 197, 140), 6),
    "resonance-trap": ((176, 101, 38), (255, 215, 123), 2),
    "dragon-confluence": ((30, 94, 112), (136, 234, 203), 9),
}
PROFILE_SKILL = dict(zip(("31-shamare", "32-ascalon", "33-gladiia", "34-weedy",
                         "35-angelina", "36-dorothy", "37-ling"), MATERIALS, strict=True))
SKILL_PROFILE = {skill: profile for profile, skill in PROFILE_SKILL.items()}
GROUND_SOURCES = {"resonance-hit", "dragon-pulse", "dragon-bite", "shadow-spread",
                  "shadow-corrosion", "tidal-vortex", "nitrogen-trail"}
_DIRECTIONS = {"down": (0, -1), "up": (0, 1), "right": (1, 0), "left": (-1, 0)}


@lru_cache(maxsize=7)
def sockets(profile):
    return registered_sockets(profile.split("-", 1)[1])


def stamp(skill, x, y, size, angle=0, opacity=1):
    painted_effects.draw_cel(SKILL_PROFILE[skill], 0, x, y, 38 * size, angle=angle, opacity=opacity)


def contact(skill, x, y, size, phase, *, small=False):
    painted_effects.draw_contact(SKILL_PROFILE[skill], x, y + 27 * size,
                                 size * (.73 if small else 1), phase, awakened=True)


def link(skill, start, end, size, phase, *, kind=None):
    """Follow the attack's real endpoints; remote doll/trap/summon pulses originate on their tile."""
    if not 0 <= phase < 1:
        return
    dx, dy = end[0] - start[0], end[1] - start[1]
    length = hypot(dx, dy)
    if length < 4:
        return
    shadow, edge, bend = MATERIALS[skill]
    head = 1 - (1 - min(1, phase / .68)) ** 2
    tail = max(0, (phase - .15) / .85)
    points = []
    for index in range(12):
        step = tail + (head - tail) * index / 11
        offset = min(length * .14, bend * size) * sin(pi * step)
        points.append((start[0] + dx * step - dy / length * offset,
                       start[1] + dy * step + dx / length * offset))
    fade = min(1, (1 - phase) / .47)
    width = 4.2 if skill in ("nitrogen-cannon", "tidal-vortex") else 2.4
    _ribbon(points, width * size, shadow, .69 * fade)
    _ribbon(points, 1.0 * size, edge, .85 * fade)
    if phase > .68:
        return
    cel = 0 if kind == "resonance-hit" else 1
    angle = atan2(dy, dx)
    if kind == "device-placement":
        angle = .12 * sin(pi * head)
    painted_effects.draw_cel(SKILL_PROFILE[skill], cel, *points[-1], 32 * size,
                             angle=angle, opacity=fade)


def ground(skill, cells, direction, progress, tile_polygon):
    """Place painted wakes on the actual hit tiles, inset from the tile boundary."""
    if not cells or not 0 <= progress < 1:
        return
    canvas_bottom = pico2d.get_canvas_height() - 1
    dx, dy = _DIRECTIONS[direction]
    xs, ys = zip(*cells)
    center = (min(xs) + max(xs)) * .5, (min(ys) + max(ys)) * .5
    first = min(x * dx + y * dy for x, y in cells)
    last = max(x * dx + y * dy for x, y in cells)
    for x, y in cells:
        quad = tile_polygon((x, y))
        if not quad:
            continue
        offset = (x * dx + y * dy - first) / max(1, last - first)
        angle = atan2(dy, dx)
        if skill == "resonance-trap":
            radius = abs(x - center[0]) + abs(y - center[1])
            offset = radius / 2
            angle = atan2(y - center[1], x - center[0])
        age = (progress - .31 * offset) / .69
        if not 0 <= age < 1:
            continue
        left, right = min(p[0] for p in quad), max(p[0] for p in quad)
        top, bottom = min(p[1] for p in quad), max(p[1] for p in quad)
        diameter = min(right - left, bottom - top) * .91
        painted_effects.draw_cel(SKILL_PROFILE[skill], 4 if age < .24 else 5, (right + left) / 2,
                                 canvas_bottom - (bottom + top) / 2, diameter, angle=angle,
                                 opacity=.81 * (1 - age) ** .53)


def radius_art(skill, center, radius, progress, ground_position):
    if radius <= 0 or not 0 <= progress < 1:
        return
    x, y, _ = ground_position(center)
    edge_x, _, _ = ground_position((center[0] + radius, center[1]))
    _, edge_y, _ = ground_position((center[0], center[1] + radius))
    diameter = min(abs(edge_x - x), abs(edge_y - y)) * 1.76
    profile = SKILL_PROFILE[skill]
    painted_effects.draw_cel(profile, 4 if progress < .46 else 5, x, y, diameter,
                             opacity=.75 * (1 - progress) ** .6)
    if skill == "tidal-vortex":
        # Foam curls towards the bound enemy as surrounding monsters are pulled in.
        for side in (0, pi):
            angle = side + 2.2 * progress
            distance = radius * (.66 - .40 * progress)
            px, py, _ = ground_position((center[0] + distance * cos(angle),
                                         center[1] + distance * sin(angle)))
            painted_effects.draw_cel(profile, 3, px, py, diameter * .42, angle=angle,
                                     opacity=.62 * (1 - progress))


def draw_device_accent(device, now, foot):
    """Leave the board silhouette legible; play woven thread, warning echo or spirit only while active."""
    x, y, scale = foot
    profile = device.owner.profile
    age = now - device.created
    if 0 <= age < .34:
        painted_effects.draw_source(profile, x, y + 8 * scale, scale, age / .34)
    if device.sprite == "trap":
        left = device.detonate_at - now
        if 0 <= left <= TRAP_FUSE:
            charge = 1 - left / TRAP_FUSE
            painted_effects.draw_cel(profile, 0, x, y + 8 * scale, (27 + 17 * charge) * scale,
                                     opacity=.45 + .5 * charge)
    elif device.sprite == "doll":
        beat = age % 1.8
        if beat < .52:
            painted_effects.draw_cel(profile, 3, x + 5 * scale, y + (13 + 8 * beat) * scale,
                                     35 * scale, opacity=.60 * sin(pi * beat / .52))
    else:
        bite = (now - device.last_attack) / .29
        if 0 <= bite < 1:
            flip = "h" if device.facing < 0 else ""
            head_x = x + (10 + 9 * bite) * scale * device.facing
            height = 25 if device.greater else 19
            painted_effects.draw_cel(profile, 1, head_x, y + height * scale,
                                     (47 if device.greater else 34) * scale,
                                     opacity=(1 - bite) ** .6, flip=flip)
