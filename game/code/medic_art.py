"""Native-pixel flowers, feathers, wards and living fire used by expedition healers."""

from functools import lru_cache
from math import atan2, cos, pi, sin, tau

import pico2d

from painted_effects import draw_cel, draw_contact
from caster_spell_art import _quad_batch, _surface_point, registered_sockets
from character_skills import MEDIC_SIGNATURES
from expedition_spell_art import _ribbon


PROFILE_SKILL = {profile: skill.id for profile, skill in MEDIC_SIGNATURES.items()}
SKILL_PROFILE = {skill: profile for profile, skill in PROFILE_SKILL.items()}
COLORS = {
    "lavender-fragrance": ((57,42,67),(75,119,92),(136,100,175),(200,153,221),(253,226,255)),
    "enkephalin": ((45,60,74),(84,111,125),(124,177,173),(183,220,213),(248,250,227)),
    "unstable-plasma": ((68,34,62),(124,38,70),(196,57,88),(249,117,132),(255,224,193)),
    "creed-field": ((58,53,71),(119,97,93),(174,144,96),(234,207,147),(255,250,226)),
    "undying-beacon": ((37,58,72),(53,107,127),(93,193,182),(246,180,102),(255,239,169)),
    "sanctuary-lantern": ((57,49,76),(117,98,151),(180,157,198),(229,201,149),(255,247,210)),
    "life-ember": ((62,49,54),(66,145,129),(208,76,42),(255,154,60),(255,235,157)),
}


@lru_cache(maxsize=len(PROFILE_SKILL))
def sockets(profile):
    return registered_sockets(profile.split("-", 1)[1])


def stamp(skill, x, y, size, angle=0, opacity=1):
    draw_cel(SKILL_PROFILE[skill], 0, x, y, 31 * size, angle=angle, opacity=opacity)


_LINK_LIFT = {
    "lavender-fragrance": 17, "enkephalin": 12, "unstable-plasma": 7, "creed-field": 8,
    "undying-beacon": 0, "sanctuary-lantern": 24, "life-ember": 13,
}


def link(skill, start, end, scale, phase, *, restorative=False):
    """Keep the resolved endpoints visible while a painted wisp travels between them."""
    dx, dy = end[0] - start[0], end[1] - start[1]
    if abs(dx) + abs(dy) < 4 or not 0 <= phase < 1:
        return
    profile = SKILL_PROFILE[skill]
    ink, stem, mid, light, _ = COLORS[skill]
    life_return = skill == "life-ember" and restorative
    if life_return:
        mid, light = stem, (198, 236, 185)
    lift = _LINK_LIFT[skill] * scale

    def along(t):
        arc = sin(pi * t)
        bend = arc * lift
        if skill in ("unstable-plasma", "life-ember"):
            bend += arc * sin(t * tau * 1.8 - phase * tau) * 7 * scale
        return start[0] + t * dx, start[1] + t * dy + bend

    points = [along(i / 16) for i in range(17)]
    alpha = (1 - phase) ** 1.35
    _ribbon(points, 3.4 * scale, ink, .49 * alpha)
    _ribbon(points, 2.2 * scale, mid, .87 * alpha)
    _ribbon(points[-6:], 1.3 * scale, light, alpha)
    travel = min(.97, .13 + phase * 1.02)
    x, y = along(travel)
    tx, ty = along(travel + .015)
    tilt = atan2(ty - y, tx - x)
    # Return the life ember as a shedding petal, distinct from Reed's outgoing breath.
    draw_cel(profile, 3 if life_return else 1, x, y, 31 * scale,
             angle=tilt, opacity=min(1, 2.4 * (1 - phase)))


def contact(skill, x, y, scale, phase, *, small=False, cleansed=False, restorative=False):
    """Place the basic or signature painting at the actual recipient's chest anchor."""
    if not 0 <= phase < 1:
        return
    y += 29 * scale
    profile = SKILL_PROFILE[skill]
    if skill == "life-ember" and restorative:
        # A returning life seed rises to the ally. The dragon-shaped detonation stays on enemies.
        diameter = (39 if small else 57) * scale
        for side in (-1, 1):
            path = []
            for index in range(9):
                u = index / 8
                curl = sin(pi * u) * (8 + 5 * phase)
                path.append((x + side * curl * scale, y + (u * 18 + 6 * phase - 8) * scale))
            _ribbon(path, 2.6 * scale, COLORS[skill][1], .83 * (1 - phase))
        draw_cel(profile, 3 if small else 5, x, y + 6 * phase * scale,
                 diameter * (.83 + .26 * phase), opacity=min(1, 2.2 * (1 - phase)))
        return
    if cleansed:
        # Lumen's crest washes out in both directions around the cleansed ally.
        span = scale * (7 + 14 * phase)
        for side in (-1, 1):
            path = [(x, y - 8 * scale), (x + side * .6 * span, y - 10 * scale),
                    (x + side * span, y - 6 * scale)]
            _ribbon(path, scale * 2.2, COLORS[skill][2], .72 * (1 - phase))
        scale *= 1.12
    draw_contact(profile, x, y, scale * (.77 if small else 1), phase,
                 awakened=not small)


def burst(center, radius, phase, ground_position):
    """Draw Reed's life ember and its boundary at the resolved death location."""
    if radius <= 0 or not 0 <= phase < 1:
        return
    x, y, center_scale = ground_position(center)
    draw_contact("44-reed-flame", x, y + center_scale * 10, center_scale, phase, awakened=True)
    for start in (0, tau / 3, 2 * tau / 3):
        points = []
        for i in range(10):
            angle = start + .47 * phase + i * .14
            sx, sy, scale = ground_position((center[0] + radius * cos(angle), center[1] + radius * sin(angle)))
            points.append((sx, sy))
        _ribbon(points, 3 * scale, COLORS["life-ember"][2], (1 - phase) * .85)
        px, py = points[-2]
        draw_cel("44-reed-flame", 3, sx, sy, 20 * scale,
                 angle=atan2(sy - py, sx - px), opacity=1 - phase)


def ground(skill, cells, phase, tile_polygon):
    """Trace the treated tiles and breathe the spell material inside their perimeter."""
    if not cells or not 0 <= phase < 1:
        return
    facets = []
    color = COLORS[skill]
    perimeter = []
    for x, y in cells:
        quad = tile_polygon((x,y))
        if quad is None:
            continue
        for dx,dy in ((0,1),(1,0),(0,-1),(-1,0)):
            if (x+dx,y+dy) in cells:
                continue
            mid = .15*sin((x-y)*2.3+phase*tau)
            def at(u,v):
                return _surface_point(quad,u,mid+v,dx,dy)
            perimeter.append((x, y, dx, dy, at(.25, 0), abs(quad[1][0] - quad[0][0])))
            facets.append(((at(.45,-.13),at(.44,-.04),at(.38,.07),at(.40,-.04)),color[3],round(175*(1-phase))))
            facets.append(((at(.39,-.04),at(.37,.01),at(.32,-.01),at(.35,-.06)),color[2],round(145*(1-phase))))
    _quad_batch(facets)
    if perimeter:
        # Spread up to three small painted details along the boundary at stable map positions.
        perimeter.sort()
        height = pico2d.get_canvas_height() - 1
        count = min(3, len(perimeter))
        for index in range(count):
            _, _, _, _, (sx, sy), width = perimeter[index * len(perimeter) // count]
            shimmer = .48 + .16 * sin(phase * tau + index * 1.7)
            draw_cel(SKILL_PROFILE[skill], 3, sx, height - sy, .5 * width,
                     angle=.2 * sin(phase * tau + index), opacity=shimmer * (1 - phase))
