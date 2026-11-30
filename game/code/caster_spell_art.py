"""Projected ripples, dream blossoms and native caster attachment points."""

import json
from math import atan2, cos, floor, sin, tau
from pathlib import Path

import pico2d

from painted_effects import draw_cel, draw_contact


ECHO_BODY = (72, 132, 203)
ECHO_LIGHT = (192, 231, 252)
ECHO_SILVER = (207, 202, 232)
DREAM_SHADE = (107, 73, 141)
DREAM_BODY = (186, 98, 147)
DREAM_GOLD = (253, 221, 156)
DREAM_WHITE = (255, 239, 212)

def registered_sockets(slug):
    """Convert measured native art coordinates to the same foot pivot used when drawing."""
    path = Path(__file__).resolve().parents[2] / "metadata/character/sprites" / f"{slug}.json"
    sprite = json.loads(path.read_text(encoding="utf-8"))
    pivot_x, pivot_y = (n / 2 for n in sprite["pivot"])
    views = ("front", "back", "side")
    poses = sprite["native_socket_poses"]
    idle, prepare, recover = ([poses[pose][view] for view in views]
                              for pose in ("idle", "prepare", "recover"))
    # Hit points come directly from the sprite exporter (on the 2x sheet).
    release = [tuple(n / 2 for n in sprite["release_points"][view]) for view in views]
    return tuple(tuple((x - pivot_x, pivot_y - y) for x, y in art_points)
                 for art_points in (idle, prepare, release, recover))


ECHO_SOCKETS = registered_sockets("ripple-mage")
DREAM_SOCKETS = registered_sockets("dream-mage")
_AXIS = {"down": (0, -1), "up": (0, 1), "left": (-1, 0), "right": (1, 0)}



def caster_pose_sockets(poses, attack_frame):
    if attack_frame is None or attack_frame < 3 or attack_frame >= 14:
        return poses[0]
    if attack_frame < 7:
        return poses[1]
    return poses[2 if attack_frame < 11 else 3]


def _renderer():
    renderer = pico2d.open_canvas.__globals__["renderer"]
    pico2d.SDL_SetRenderDrawBlendMode(renderer, pico2d.SDL_BLENDMODE_BLEND)
    return renderer


def _quad_batch(bands):
    if not bands:
        return
    vertices, indices = [], []
    for corners, color, alpha in bands:
        tint = pico2d.SDL_Color(*color, alpha)
        start = len(vertices)
        vertices.extend(pico2d.SDL_Vertex(pico2d.SDL_FPoint(*point), tint, pico2d.SDL_FPoint())
                        for point in corners)
        indices.extend((start, start + 1, start + 2, start, start + 2, start + 3))
    index_type = pico2d.SDL_RenderGeometry.argtypes[4]._type_
    result = pico2d.SDL_RenderGeometry(_renderer(), None, (pico2d.SDL_Vertex * len(vertices))(*vertices),
                                       len(vertices), (index_type * len(indices))(*indices), len(indices))
    if result != 0:
        raise RuntimeError("Cannot draw the projected caster effect")


def _mix(a, b, phase):
    return (a[0] + (b[0] - a[0]) * phase, a[1] + (b[1] - a[1]) * phase)


def _surface_point(quad, along, across, dx, dy):
    # Tile corners correspond to northwest, northeast, southeast, southwest.
    u = .5 + dx * along + dy * across
    v = .5 - dy * along + dx * across
    return _mix(_mix(quad[0], quad[1], u), _mix(quad[3], quad[2], u), v)


def draw_echo_footprint(cells, direction, progress, *, tile_polygon):
    """Bend thin wake bands across the resolved tiles, with no art outside them."""
    if not cells or not 0 <= progress < 1:
        return
    dx, dy = _AXIS[direction]
    near = min(x * dx + y * dy for x, y in cells) - .5
    cross_values = [x * dy - y * dx for x, y in cells]
    middle = (min(cross_values) + max(cross_values)) / 2
    span = (max(cross_values) - min(cross_values) + 1) / 2
    fade = (1 - progress) ** 1.25
    period = .94
    advance = near + .26 + .85 * progress
    bands = []
    for x, y in cells:
        quad = tile_polygon((x, y))
        if quad is None:
            continue
        along, across = x * dx + y * dy, x * dy - y * dx
        for strip in range(6):
            v0, v1 = -.5 + strip / 6, -.5 + (strip + 1) / 6
            bow0 = -.36 * ((across + v0 - middle) / span) ** 2
            bow1 = -.36 * ((across + v1 - middle) / span) ** 2
            first = floor((along - .5 - advance - max(bow0, bow1)) / period)
            for repeat in range(first, first + 3):
                ridge = advance + repeat * period - along
                for low, high, tone, opacity in ((-.29, -.25, ECHO_SILVER, .54),
                                                 (-.24, -.045, ECHO_BODY, .70),
                                                 (-.045, .040, ECHO_LIGHT, .92)):
                    l0, r0 = max(-.5, ridge + bow0 + low), min(.5, ridge + bow0 + high)
                    l1, r1 = max(-.5, ridge + bow1 + low), min(.5, ridge + bow1 + high)
                    if r0 <= l0 and r1 <= l1:
                        continue
                    l0, l1 = min(l0, .5), min(l1, .5)
                    r0, r1 = max(l0, r0), max(l1, r1)
                    corners = tuple(_surface_point(quad, u, v, dx, dy)
                                    for u, v in ((l0, v0), (r0, v0), (r1, v1), (l1, v1)))
                    bands.append((corners, tone, round(255 * fade * opacity)))
    _quad_batch(bands)


def draw_dream_footprint(center, radius, progress, *, ground_position):
    """Open a six-petal seal inside the exact radial wake-up hit check."""
    if radius <= 0 or not 0 <= progress < 1:
        return
    bottom = pico2d.get_canvas_height() - 1
    reach = .42 + .55 * (1 - (1 - progress) ** 2)
    turn = .16 + .52 * progress
    fade = (1 - progress) ** 1.65
    bands = []
    shape = []
    for index in range(61):
        angle = tau * index / 60
        r = reach * (.72 + .25 * cos(6 * (angle - turn)))
        shape.append((angle, r))
    for (a, r0), (b, r1) in zip(shape, shape[1:]):
        # The petals unfold inside the spell; keep the wake-up damage boundary visible.
        rim = []
        for angle, fraction in ((a, .97), (a, 1.), (b, 1.), (b, .97)):
            x, y, *_ = ground_position((center[0] + radius*fraction*cos(angle),
                                       center[1] + radius*fraction*sin(angle)))
            rim.append((x, bottom - y))
        bands.append((rim, DREAM_BODY, round(150 * fade)))
        for low, high, color, opacity in ((-.16, -.055, DREAM_SHADE, .76),
                                          (-.055, -.02, DREAM_BODY, .87),
                                          (-.02, .015, DREAM_GOLD, .83)):
            corners = []
            for angle, spread in ((a, r0 + low), (a, r0 + high), (b, r1 + high), (b, r1 + low)):
                reach_in_tiles = max(0, spread) * radius
                x, y, *_ = ground_position((center[0] + reach_in_tiles * cos(angle),
                                             center[1] + reach_in_tiles * sin(angle)))
                corners.append((x, bottom - y))
            bands.append((corners, color, round(255 * fade * opacity)))
    _quad_batch(bands)


def _light(renderer, x, y, width, height, color, alpha):
    if alpha > 0:
        pico2d.SDL_SetRenderDrawColor(renderer, *color, alpha)
        pico2d.SDL_RenderFillRect(renderer, pico2d.SDL_Rect(
            round(x - width / 2), pico2d.get_canvas_height() - 1 - round(y + height / 2),
            max(1, round(width)), max(1, round(height)),
        ))


def draw_echo_socket(x, y, scale, direction, progress):
    """Release a geared blue hand from the resonator into the projected wave."""
    if not 0 <= progress < 1:
        return
    dx, dy = _AXIS[direction]
    offset = (3 + 16 * progress) * scale
    draw_cel("24-ripple-mage", 1, x + dx * offset, y + dy * offset,
             (21 + 9 * progress) * scale, angle=atan2(dy, dx), opacity=(1 - progress) ** .8)


def draw_dream_bud(x, y, scale, progress):
    """Let the closed seed breathe above the sleeping enemy until it wakes."""
    if not 0 <= progress < 1:
        return
    breath = .5 - .5 * cos(3 * tau * progress)
    x += 18 * scale
    y += (46 + 2.2 * breath) * scale
    draw_cel("25-dream-mage", 0, x, y, (22 + 4 * breath) * scale)
    ticks = (1 - progress) * 4
    renderer = _renderer()
    for index in range(4):
        px = x + (index - 1.5) * 4.2 * scale
        py = y - 11 * scale
        _light(renderer, px, py, 3.8 * scale, 2.8 * scale, (38, 34, 58), 232)
        _light(renderer, px, py, 2.1 * scale, 1.5 * scale,
               DREAM_GOLD if index < ticks else DREAM_SHADE, 242 if index < ticks else 125)


def draw_caster_contact(skill_id, x, y, scale, progress, *, bloom=False):
    """Keep the point of contact separate from the ground footprint that resolves damage."""
    if not 0 <= progress < 1:
        return
    if skill_id == "echo-wave":
        draw_contact("24-ripple-mage", x, y + 27 * scale, scale, progress, awakened=True)
    else:
        draw_contact("25-dream-mage", x, y + (21 if bloom else 32) * scale,
                     scale if bloom else scale * .70, progress, awakened=bloom)
