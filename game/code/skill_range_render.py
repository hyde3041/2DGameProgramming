"""Draw skill footprints on the same projected ground as their hit checks."""

from math import ceil, cos, hypot, sin, tau

import pico2d
from medic_art import COLORS as MEDIC_COLORS
from specialist_art import MATERIALS
from sniper_art import PALETTES as SNIPER_PALETTES, SIGNATURES as SNIPER_SIGNATURES
from caster_spell_art import ECHO_BODY, ECHO_LIGHT
from expedition_spell_art import COLORS as SPELL_COLORS


DAMAGE_COLORS = ((236, 140, 76), (255, 206, 131))
SUPPORT_COLORS = ((77, 169, 168), (158, 229, 215))
_STYLE_COLORS = {
    **{skill: (SNIPER_PALETTES[profile][2], SNIPER_PALETTES[profile][3])
       for profile, skill in SNIPER_SIGNATURES.items()},
    "nail-burst": (SNIPER_PALETTES["45-pinecone"][2], SNIPER_PALETTES["45-pinecone"][3]),
    **{skill: (colors[2], colors[3]) for skill, colors in MEDIC_COLORS.items()},
    **{skill: (ink, light) for skill, (ink, light, _) in MATERIALS.items()},
    "shadow-spread": MATERIALS["shadow-corrosion"][:2],
    "support": SUPPORT_COLORS,
    "sword-rain": ((193, 131, 55), (255, 215, 132)),
    "echo-wave": (ECHO_BODY, ECHO_LIGHT),
    "dream-seed": ((142, 85, 152), (253, 207, 160)),
    "elegy-ward": ((97, 66, 91), (205, 157, 164)),
    **{skill: (colors[2], colors[3]) for skill, colors in SPELL_COLORS.items()},
}
RADIUS_SEGMENTS = 96


def _renderer():
    renderer = pico2d.open_canvas.__globals__["renderer"]
    pico2d.SDL_SetRenderDrawBlendMode(renderer, pico2d.SDL_BLENDMODE_BLEND)
    return renderer


def _paint(renderer, polygons, color, alpha):
    spans = ((y, left, right)
             for polygon in polygons for y, (left, right) in _pixel_spans(polygon).items())
    _paint_spans(renderer, spans, color, alpha)


def _opacity(progress):
    if progress is None:
        return 1.0
    return min(1.0, max(0.0, (1.0 - progress) * 2.0))


def _edges(polygon):
    return zip(polygon, polygon[1:] + polygon[:1])


def _center(polygon):
    return tuple(sum(axis) / len(polygon) for axis in zip(*polygon))


def _edge_strip(a, b, center, width):
    """Put the stroke entirely inside the footprint, including at tile corners."""
    ax, ay = a
    bx, by = b
    cx, cy = center
    dx, dy = bx - ax, by - ay
    cross = abs(dx * (cy - ay) - dy * (cx - ax))
    inset = min(1.0, width * hypot(dx, dy) / cross) if cross else 0.0
    return a, b, (bx + (cx - bx) * inset, by + (cy - by) * inset), (ax + (cx - ax) * inset, ay + (cy - ay) * inset)


def draw_skill_cells(cells, *, tile_polygon, progress=None, added=None, style="damage"):
    """Outline actual tiles, with a slightly stronger fill on newly covered tiles."""
    opacity = _opacity(progress)
    if style == "elegy-ward" and progress is not None:
        # The slow remains active between the five ink strikes, all the way to the purge.
        opacity = .60 * min(1.0, max(0.0, (1 - progress) / .035))
    if not opacity:
        return
    polygons = {}
    for cell in set(cells):
        polygon = tile_polygon(cell)
        if polygon and len(polygon) >= 3:
            polygons[cell] = tuple(map(tuple, polygon))
    if not polygons:
        return

    # Shared projected sides disappear, while diagonally touching tiles each
    # keep their own stroke. Lifted surfaces retain an edge where they step up.
    boundary = {}
    for polygon in polygons.values():
        center = _center(polygon)
        for a, b in _edges(polygon):
            key = tuple(sorted((tuple(round(v, 4) for v in a), tuple(round(v, 4) for v in b))))
            boundary.setdefault(key, []).append((a, b, center))

    renderer = _renderer()
    fill, edge = _STYLE_COLORS.get(style, DAMAGE_COLORS)
    added_cells = set(added or ())
    base_alpha = 26 if progress is None else 48
    _paint(renderer, (polygon for cell, polygon in polygons.items() if cell not in added_cells),
           fill, round(base_alpha * opacity))
    _paint(renderer, (polygon for cell, polygon in polygons.items() if cell in added_cells),
           fill, round((base_alpha + 32) * opacity))
    _paint(renderer, (_edge_strip(*owners[0], 1.5) for owners in boundary.values() if len(owners) == 1),
           edge, round((145 if progress is None else 211) * opacity))


def _pixel_spans(polygon):
    """Select rows and columns by pixel center to keep tiny edge segments crisp."""
    spans = {}
    for (ax, ay), (bx, by) in _edges(polygon):
        for row in range(ceil(min(ay, by) - .5), ceil(max(ay, by) - .5)):
            x = ax + (bx - ax) * (row + .5 - ay) / (by - ay)
            left, right = spans.get(row, (x, x))
            spans[row] = min(left, x), max(right, x)
    return {y: (ceil(left - .5), ceil(right - .5)) for y, (left, right) in spans.items()}


def _paint_spans(renderer, spans, color, alpha):
    if alpha <= 0:
        return
    rectangles = [pico2d.SDL_Rect(left, y, right - left, 1) for y, left, right in spans if left < right]
    if rectangles:
        pico2d.SDL_SetRenderDrawColor(renderer, *color, alpha)
        pico2d.SDL_RenderFillRects(renderer, (pico2d.SDL_Rect * len(rectangles))(*rectangles), len(rectangles))


def draw_skill_radius(center, radius, *, screen_position, progress=None, style="damage"):
    """Project the logical distance boundary through the scene's ground transform."""
    opacity = _opacity(progress)
    if not opacity or radius <= 0:
        return
    cx, cy = center
    canvas_bottom = pico2d.get_canvas_height() - 1
    polygon = []
    for index in range(RADIUS_SEGMENTS):
        angle = tau * index / RADIUS_SEGMENTS
        x, y, *_ = screen_position((cx + radius * cos(angle), cy + radius * sin(angle)))
        polygon.append((x, canvas_bottom - y))
    px, py = _center(polygon)
    shrink_x = max(0.0, 1 - 3.0 / max(1.0, max(x for x, _ in polygon) - min(x for x, _ in polygon)))
    shrink_y = max(0.0, 1 - 3.0 / max(1.0, max(y for _, y in polygon) - min(y for _, y in polygon)))
    outer = _pixel_spans(polygon)
    inner = _pixel_spans([(px + (x - px) * shrink_x, py + (y - py) * shrink_y) for x, y in polygon])
    border = []
    for y, (left, right) in outer.items():
        inner_left, inner_right = inner.get(y, (right, right))
        border.extend(((y, left, min(right, inner_left)), (y, max(left, inner_right), right)))
    renderer = _renderer()
    fill, edge = _STYLE_COLORS.get(style, DAMAGE_COLORS)
    _paint_spans(renderer, ((y, left, right) for y, (left, right) in outer.items()), fill,
                 round((23 if progress is None else 52) * opacity))
    _paint_spans(renderer, border, edge, round((145 if progress is None else 211) * opacity))


def draw_skill_hit_confirm(x, y, scale, progress):
    """Show short sparks at the feet of a target that took the skill hit."""
    opacity = _opacity(progress)
    if not opacity:
        return
    canvas_y = pico2d.get_canvas_height() - 1 - y
    life = max(0.0, progress)
    sparks = []
    for offset_x, offset_y, direction in ((-18, -3, -1), (16, -4, 1), (22, -1, 1)):
        left = round(x + (offset_x + 7 * direction * life) * scale)
        top = round(canvas_y + (offset_y - 5 * life) * scale)
        sparks.append(((left, top), (left + 3 * direction, top - 2),
                       (left + 2 * direction, top + 1)))
    _paint(_renderer(), sparks, (255, 231, 172), round(244 * opacity))
