"""Show each usable monster lane on the projected battle map."""

from collections import defaultdict
from math import hypot

import pico2d

from ui_drawing import draw_centered_text, draw_ui_rect, rect_contains


ENEMY_LANE_TOGGLE_RECT = (636, 18, 144, 30)
_LANE_COLORS = (
    (248, 188, 113, 217), (133, 202, 244, 217), (232, 148, 172, 217),
    (140, 221, 191, 217), (215, 183, 252, 217), (248, 223, 127, 217),
    (188, 232, 141, 217),
)
_MERGED = (247, 230, 183, 225)
_SHADOW = (13, 20, 30, 170)
_SPAWN = (254, 179, 112, 240)
_GOAL = (132, 226, 252, 240)
_PORTAL = (218, 173, 250, 240)


def _line_pixels(start, end):
    x, y = map(round, start)
    dx, dy = round(end[0]) - x, round(end[1]) - y
    steps = max(abs(dx), abs(dy), 1)
    return {(round(x + dx * step / steps), round(y + dy * step / steps))
            for step in range(steps + 1)}


def _stroke(batches, color, start, end, *, bold=False):
    points = _line_pixels(start, end)
    if bold:
        if abs(end[0] - start[0]) >= abs(end[1] - start[1]):
            points |= {(x, y + 1) for x, y in points}
        else:
            points |= {(x + 1, y) for x, y in points}
    for x, y in points:
        batches[_SHADOW].update(((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)))
    batches[color].update(points)


def _edge(batches, origin, end, color, *, opposite):
    dx, dy = end[0] - origin[0], end[1] - origin[1]
    distance = hypot(dx, dy)
    if distance < 2:
        return
    ux, uy = dx / distance, dy / distance
    offset = 4 if opposite else 0
    x, y = origin[0] - uy * offset, origin[1] + ux * offset

    def point(along, across=0):
        return x + along * ux - across * uy, y + along * uy + across * ux

    # Leave room for the chevron so it stays readable on the shortest tiles.
    head = distance * .60
    tail = head - min(6, distance * .24)
    for dash in range(4, round(distance) - 3, 10):
        stop = min(dash + 5, distance - 4)
        before = min(stop, tail - 2)
        after = max(dash, head + 2)
        if before - dash >= 1:
            _stroke(batches, color, point(dash), point(before), bold=True)
        if stop - after >= 1:
            _stroke(batches, color, point(after), point(stop), bold=True)
    width = min(4, distance * .15)
    _stroke(batches, color, point(tail, width), point(head), bold=True)
    _stroke(batches, color, point(head), point(tail, -width), bold=True)


def _diamond(batches, center, color, size):
    x, y = center
    points = ((x - size, y), (x, y - size), (x + size, y), (x, y + size))
    for start, end in zip(points, points[1:] + points[:1]):
        _stroke(batches, color, start, end)


def _gate_badge(batches, center, indices, *, goal):
    x, y = center
    # Keep the marker at the foot of the gate so it does not cover its artwork.
    if goal:
        _diamond(batches, (x, y + 7), _GOAL, 5)
    else:
        _stroke(batches, _SPAWN, (x - 7, y + 5), (x - 7, y + 10))
        _stroke(batches, _SPAWN, (x - 7, y + 10), (x + 7, y + 10))
        _stroke(batches, _SPAWN, (x + 7, y + 10), (x + 7, y + 5))
    # Repeat each direction's color at its two gates, including a shared start.
    accents = tuple(dict.fromkeys(index % len(_LANE_COLORS) for index in sorted(indices)))
    left = x - (3 * len(accents) - 1) / 2
    for position, color in enumerate(accents):
        at = left + 3 * position
        _stroke(batches, _LANE_COLORS[color], (at, y + 15), (at + 1, y + 15))


def prepare_enemy_lanes(lanes, tile_cells, *, teleports_for=None):
    """Compile lane pixels once so the overlay costs only a few draws per frame."""
    steps, jumps = defaultdict(set), {}
    starts, goals = defaultdict(set), defaultdict(set)
    seen = set()
    for path in lanes:
        route = tuple(map(tuple, path))
        if route in seen or len(route) < 2 or any(tile not in tile_cells for tile in route):
            continue
        index = len(seen)
        seen.add(route)
        starts[route[0]].add(index)
        goals[route[-1]].add(index)
        teleports = teleports_for(route) if teleports_for is not None else ()
        for step, pair in enumerate(zip(route, route[1:]), 1):
            if step in teleports:
                jumps.setdefault(pair, len(jumps))
            else:
                steps[pair].add(index)

    def center(tile):
        return tile_cells[tile]["canvas_center"]

    batches = defaultdict(set)
    for (start, end), indices in steps.items():
        color = _MERGED if len(indices) > 1 else _LANE_COLORS[next(iter(indices)) % len(_LANE_COLORS)]
        _edge(batches, center(start), center(end), color, opposite=(end, start) in steps)

    for (start, end), index in jumps.items():
        for tile in (start, end):
            x, y = center(tile)
            _diamond(batches, (x, y), _PORTAL, 5)
            # Matching pips pair the two ends without drawing a false walking segment.
            for pip in range(index % 4 + 1):
                px = round(x) - 4 + pip * 3
                batches[_PORTAL].update(((px, round(y) + 8), (px + 1, round(y) + 8)))

    for tile, indices in starts.items():
        _gate_badge(batches, center(tile), indices, goal=False)
    for tile, indices in goals.items():
        _gate_badge(batches, center(tile), indices, goal=True)

    colors = [_SHADOW, *(color for color in batches if color != _SHADOW)]
    return tuple((color, (pico2d.SDL_Point * len(batches[color]))(
        *(pico2d.SDL_Point(x, y) for x, y in batches[color])
    )) for color in colors if batches[color])


def draw_enemy_lanes(preview):
    renderer = pico2d.open_canvas.__globals__["renderer"]
    pico2d.SDL_SetRenderDrawBlendMode(renderer, pico2d.SDL_BLENDMODE_BLEND)
    for color, pixels in preview:
        pico2d.SDL_SetRenderDrawColor(renderer, *color)
        pico2d.SDL_RenderDrawPoints(renderer, pixels, len(pixels))


def draw_enemy_lane_toggle(font, mouse, *, visible):
    x, y, width, height = ENEMY_LANE_TOGGLE_RECT
    hovered = rect_contains(ENEMY_LANE_TOGGLE_RECT, *mouse)
    border = (239, 198, 129) if visible or hovered else (127, 153, 172)
    fill = (58, 53, 47, 242) if visible else (21, 33, 47, 236)
    draw_ui_rect(ENEMY_LANE_TOGGLE_RECT, fill)
    draw_ui_rect(ENEMY_LANE_TOGGLE_RECT, (*border, 255), filled=False)
    draw_centered_text(font, "적 경로  [Tab]", x + width // 2, y + height // 2, border)
