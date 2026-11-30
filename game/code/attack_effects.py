"""Draw flying attacks, hit flashes and skill effects on the Pico2D battle canvas."""

from math import atan2, ceil, cos, dist, floor, pi, sin, tau

import pico2d
import medic_art
import painted_effects
import sniper_art
import specialist_art

from caster_spell_art import DREAM_GOLD, DREAM_SOCKETS, ECHO_LIGHT, ECHO_SOCKETS
from character_skills import CASTER_RELEASE, character_skill
from expedition_spell_art import (
    COLORS as SPELL_COLORS, PROFILE_SKILL, SOCKETS, draw_spell_contact, draw_spell_focus,
)
from skill_motion import THUNDER_IMPACT_SECONDS, sample_skill_pose, skill_cast_duration
from skill_vfx import draw_skill_aura_art, draw_skill_contact_art, draw_skill_projectile_art


PROJECTILE_COLORS = {
    **{profile: palette[3] for profile, palette in sniper_art.PALETTES.items()},
    "44-reed-flame": medic_art.COLORS["life-ember"][3],
    **{profile: specialist_art.MATERIALS[skill][1] for profile, skill in specialist_art.PROFILE_SKILL.items()},
    "2-archer": (247, 213, 135),
    "3-crossbowman": (165, 211, 255),
    "4-cleric": (105, 237, 204),
    "5-herbalist": (180, 235, 116),
    "6-frost-mage": (117, 212, 255),
    "10-arcane-mage": (197, 148, 255),
    "24-ripple-mage": ECHO_LIGHT,
    "25-dream-mage": DREAM_GOLD,
    **{profile: SPELL_COLORS[skill][3] for profile, skill in PROFILE_SKILL.items()},
}
DEFENDER_COLORS = {
    "11-field-medic": (142, 216, 172),
    "12-bastion": (234, 182, 123),
    "13-ember-bulwark": (250, 148, 101),
    "14-gravity-warden": (157, 229, 239),
    "15-stone-shell": (180, 221, 162),
    "16-reprisal-guard": (247, 220, 133),
    "17-rune-bastion": (196, 173, 255),
}
GUARD_SKILL_COLORS = {
    "sun-wheel": (255, 183, 91),
    "sword-rain": (246, 195, 103),
    "ash-judgment": (183, 156, 244),
    "flame-twilight": (255, 126, 75),
    "white-storm": (245, 111, 154),
    "dawn-cleave": (255, 211, 116),
    "thunder-forms": (124, 221, 255),
}
GUARD_AURAS = GUARD_SKILL_COLORS.keys() | {"dawn-charge"}
MELEE_COLORS = {
    "0-swordsman": (143, 205, 255),
    "1-guardian": (246, 192, 110),
    "7-shadow-thief": (191, 149, 255),
    "9-whitehair": (239, 105, 129),
    "18-sun-hammer": GUARD_SKILL_COLORS["sun-wheel"],
    "19-chainbreaker": (195, 216, 231),
    "20-ash-reaper": GUARD_SKILL_COLORS["ash-judgment"],
    "21-flameblade": GUARD_SKILL_COLORS["flame-twilight"],
    "22-dawnblade": GUARD_SKILL_COLORS["dawn-cleave"],
    "23-thunder-fist": GUARD_SKILL_COLORS["thunder-forms"],
    **DEFENDER_COLORS,
}
DIRECTION_VECTORS = {"down": (0, -1), "up": (0, 1), "left": (-1, 0), "right": (1, 0)}
# Weapon tips and the throwing hand in each contact pose, relative to the foot pivot.
# Entries are down, up, and right, in effect-scale pixels with screen Y pointing up.
PROJECTILE_RELEASE_POINTS = {
    "2-archer": ((28, 34), (-29, 34), (34, 35)),
    "3-crossbowman": ((34, 42), (25, 45), (48, 42)),
    "4-cleric": ((-27, 69), (24, 76), (25, 75)),
    "5-herbalist": ((22, 42), (-22, 42), (26, 57)),
    "6-frost-mage": ((29, 73), (-29, 76), (34, 60)),
    "10-arcane-mage": ((36, 46), (27, 39), (41, 43)),
    "24-ripple-mage": ECHO_SOCKETS[2],
    "25-dream-mage": DREAM_SOCKETS[2],
    **{profile: SOCKETS[skill] for profile, skill in PROFILE_SKILL.items()},
}
PROJECTILE_RELEASE_SECONDS = .09
# Gold edge on the releasing saber, measured from the foot pivot in screen pixels.
DAWN_EDGE_ORIGINS = {"down": (22, 33), "up": (-26, 33), "left": (-46, 40), "right": (46, 40)}
OUTLINE = (26, 33, 44)
HIGHLIGHT = (255, 250, 230)
DAWN_GOLD = GUARD_SKILL_COLORS["dawn-cleave"]
ICE_LIGHT = (223, 252, 255)
ARCANE_LIGHT = (246, 226, 255)
ARMOR_IMPACT_SECONDS = .24
ARMOR_LILAC = (189, 148, 247)
ARMOR_AMBER = (255, 191, 106)
ARMOR_PANE = (93, 48, 138)
DEFENDER_EFFECTS = frozenset({"field-aid", "bastion-stance", "ember-burst", "gravity-pull",
                              "stone-shell", "stone-break", "thunder-reprisal", "rune-ward"})
DEFENDER_AURAS = ("bastion-stance", "stone-shell", "thunder-reprisal", "rune-ward")
FIRST_SKILL_COLORS = {
    "guard": (255, 211, 119),
    "power": (255, 144, 92),
    "haste": (109, 221, 255),
}
DEFENDER_WEAPON_PROFILES = frozenset({
    "13-ember-bulwark", "14-gravity-warden", "15-stone-shell", "16-reprisal-guard", "17-rune-bastion",
})

def _shape_drawer(renderer, x, y, size, angle=0, *, mirror_y=False):
    """Rasterize small convex effects at the battle canvas resolution."""
    horizontal = cos(angle) * size
    vertical = sin(angle) * size
    y_sign = -1 if mirror_y else 1
    canvas_y = pico2d.get_canvas_height() - 1 - y

    def polygon(points, color, alpha=255):
        if alpha <= 0:
            return
        vertices = [
            (x + px * horizontal - py * vertical * y_sign, canvas_y - px * vertical - py * horizontal * y_sign)
            for px, py in points
        ]
        rows = []
        for row in range(floor(min(y for _, y in vertices)), ceil(max(y for _, y in vertices))):
            scan_y = row + 0.5
            crossings = []
            for (ax, ay), (bx, by) in zip(vertices, vertices[1:] + vertices[:1]):
                if min(ay, by) <= scan_y < max(ay, by):
                    crossings.append(ax + (bx - ax) * (scan_y - ay) / (by - ay))
            if len(crossings) < 2:
                continue
            left = ceil(min(crossings) - 0.5)
            right = ceil(max(crossings) - 0.5)
            if left < right:
                rows.append(pico2d.SDL_Rect(left, row, right - left, 1))
        if rows:
            pico2d.SDL_SetRenderDrawColor(renderer, *color, alpha)
            pico2d.SDL_RenderFillRects(renderer, (pico2d.SDL_Rect * len(rows))(*rows), len(rows))

    return polygon


def draw_contact_shadow(renderer, x, y, scale, *, wide=False):
    """Anchor a sprite to the stone surface with a stepped navy shadow."""
    radius = 23 if wide else 17
    draw = _shape_drawer(renderer, x + 2 * scale, y, scale)
    ink = (19, 30, 47)
    draw(((-radius, 0), (-radius + 4, 3), (radius - 5, 4), (radius, 1),
          (radius - 3, -2), (-radius + 5, -3)), ink, 76)
    inner = radius - 5
    draw(((-inner, 0), (-inner + 3, 2), (inner - 2, 2), (inner, 0),
          (inner - 4, -2), (-inner + 3, -2)), ink, 114)


def _diamond(draw, x, y, width, height, color, alpha):
    draw(((x - width, y), (x, y - height), (x + width, y), (x, y + height)), color, alpha)


def _ring(draw, rx, ry, thickness, color, alpha, *, start=0, sweep=tau, segments=8):
    """Draw an open or closed band in convex pieces, with a clear centre."""
    edges = []
    for index in range(segments + 1):
        angle = start + sweep * index / segments
        x, y = cos(angle), sin(angle)
        edges.append(((rx * x, ry * y), ((rx - thickness) * x, (ry - thickness * .45) * y)))
    for (outer_a, inner_a), (outer_b, inner_b) in zip(edges, edges[1:]):
        draw((outer_a, outer_b, inner_b, inner_a), color, alpha)


def _particles(draw, points, progress, color, alpha, *, rise=0):
    spread = 1 + .85 * progress
    for x, y, width, height in points:
        _diamond(draw, x * spread, y * spread + rise * progress,
                 width * (1 - .45 * progress), height * (1 - .45 * progress), color, alpha)


def _stroke(draw, points, width, color, alpha):
    """Render a bent line as adjoining pixel-width quads."""
    for (ax, ay), (bx, by) in zip(points, points[1:]):
        half_width = width / (2 * dist((ax, ay), (bx, by)))
        dx, dy = (by - ay) * half_width, (ax - bx) * half_width
        draw(((ax + dx, ay + dy), (bx + dx, by + dy), (bx - dx, by - dy), (ax - dx, ay - dy)), color, alpha)


def _projectile_wake(draw, profile, progress, color, strong):
    wake = min(progress * 4, 1)
    if wake <= 0:
        return
    length = (49 if strong else 37) * wake
    alpha = round((166 if strong else 120) * wake)
    if strong and profile in ("2-archer", "3-crossbowman"):
        spread = 7.6 if profile == "3-crossbowman" else 4.8
        taper = (-length, 0)
        draw((taper, (-17 * wake, -spread), (9, 0), (-17 * wake, spread)), OUTLINE, alpha)
        draw((taper, (-15 * wake, -spread * .61), (8, 0), (-15 * wake, spread * .61)),
             color, min(255, alpha + 50))
        draw(((-length * .74, 0), (-13 * wake, -2), (8, 0), (-13 * wake, 2)), HIGHLIGHT, alpha)
        for side, stride in ((-1, .56), (1, .78)):
            _diamond(draw, -length * stride, side * (spread + 3), 5.5 * wake, 1.8, color, alpha)
        return
    if profile == "5-herbalist":
        for i, y in enumerate((3, -5, 7)):
            _diamond(draw, -(13 + 9 * i) * wake, y, 4.5 - i, 2, color, alpha)
        return
    if profile == "6-frost-mage":
        draw(((-length, 0), (-16 * wake, -5), (5, 0), (-16 * wake, 5)), color, alpha)
        _diamond(draw, -24 * wake, 5, 6, 2.5, ICE_LIGHT, alpha)
        _diamond(draw, -34 * wake, -4, 4, 2, color, alpha)
        return
    if profile == "10-arcane-mage":
        draw(((-length, 0), (-10 * wake, -4), (4, 0), (-10 * wake, 4)), color, alpha)
        _diamond(draw, -19 * wake, 3, 4, 1.5, ARCANE_LIGHT, round(alpha * .72))
        _diamond(draw, -30 * wake, -4, 3, 2, color, alpha)
        return
    width = 5 if profile in ("3-crossbowman", "4-cleric") else 3.0
    draw(((-length, 0), (-15 * wake, -width), (3, 0), (-15 * wake, width)), color, alpha)
    draw(((-length * .71, 0), (-11 * wake, -1.5), (4, 0), (-11 * wake, 1.5)),
         HIGHLIGHT, round(alpha * .66))
    if strong or profile == "3-crossbowman":
        _diamond(draw, -length * .8, -6, 7, 2, color, round(alpha * .72))


def projectile_release_offset(profile, direction, *, skill_id=None):
    """Return the launch point on the visible bow, weapon tip or throwing hand."""
    if profile in sniper_art.PALETTES:
        down, up, right = sniper_art.sockets(profile)[2]
    elif profile in medic_art.PROFILE_SKILL:
        down, up, right = medic_art.sockets(profile)[2]
    elif profile in specialist_art.PROFILE_SKILL:
        down, up, right = specialist_art.sockets(profile)[2]
    else:
        down, up, right = PROJECTILE_RELEASE_POINTS[profile]
    x, y = {"down": down, "up": up, "right": right, "left": (-right[0], right[1])}[direction]
    if skill_id is not None:
        phase = CASTER_RELEASE / skill_cast_duration(skill_id) if skill_id == "beacon-swarm" else 0
        pose = sample_skill_pose(skill_id, phase, direction=direction)
        if pose is not None:
            c, s = cos(pose.angle), sin(pose.angle)
            return x * c - y * s + pose.offset_x, x * s + y * c + pose.offset_y
    return x, y


def _draw_projectile_release(renderer, x, y, scale, angle, color, progress):
    """A short directional flash holds at the weapon while the shot leaves it."""
    draw = _shape_drawer(renderer, x, y, scale, angle)
    length = 9 + 17 * progress
    width = 4 + 4 * progress
    fade = (1 - progress) ** 1.3
    draw(((-3, 0), (3, -width), (length, 0), (3, width)), color, round(210 * fade))
    draw(((0, 0), (4, -2), (length * .66, 0), (4, 2)), HIGHLIGHT, round(254 * fade))
    for side, offset in ((-1, .7), (1, .4)):
        dx, dy = length * offset, side * width
        draw(((dx - 2, dy), (dx + 3, dy - side * 1.7), (dx + 1, dy + side * 1.4)),
             color, round(193 * fade))


def _draw_projectile(renderer, shot, now, position_on_map, monster_position, *, release=False):
    if shot.launched_at is not None and now < shot.launched_at:
        return
    x, y, scale = position_on_map(shot.pos)
    source_x, source_y, source_scale = position_on_map(shot.source_pos, elevated=True)
    ground_x, ground_y, _ = position_on_map(shot.source_pos)
    target_x, target_y, target_scale = monster_position(shot.target)
    target_ground_x, target_ground_y, _ = position_on_map(shot.target.pos)
    travelled = dist(shot.source_pos, shot.pos)
    remaining = dist(shot.pos, shot.target.pos)
    progress = travelled / (travelled + remaining) if travelled + remaining else 0.0
    skill = character_skill(shot.profile, 2) if shot.skill_slot == 2 else None
    remote = (shot.profile == "47-pozemka" and shot.source is not None
              and tuple(shot.source_pos) != tuple(shot.source.pos))
    if remote:
        # The miniature crossbow sits lower than its owner's weapon.
        hand_x, hand_y = (11 if target_x >= source_x else -11), 17
    else:
        hand_x, hand_y = projectile_release_offset(shot.profile, shot.direction, skill_id=skill.id if skill else None)
    launch_x, launch_y = source_x + hand_x * source_scale, source_y + hand_y * source_scale
    x += (launch_x - ground_x) * (1 - progress) + (target_x - target_ground_x) * progress
    y += (launch_y - ground_y) * (1 - progress) + (target_y - target_ground_y + 36 * target_scale) * progress
    aim_x = target_x - x
    aim_y = target_y + 36 * target_scale - y
    angle = atan2(aim_y, aim_x) if aim_x or aim_y else atan2(shot.heading[1], shot.heading[0])
    size = max(0.6, scale)
    if shot.profile in painted_effects.PROFILES:
        if release:
            age = (now-shot.launched_at if shot.launched_at is not None else
                   travelled/max(.01, shot.speed))
            painted_effects.draw_source(shot.profile, launch_x, launch_y, source_scale,
                                        age/PROJECTILE_RELEASE_SECONDS, angle=angle)
        if shot.profile in sniper_art.PALETTES:
            sniper_art.projectile(shot.profile, x, y, size, angle, heavy=shot.skill_slot == 2)
        elif shot.profile == "36-dorothy":
            # The mine itself flies only on placement. Normal shots carry a resonance pulse.
            painted_effects.draw_cel(shot.profile, 0, x, y, 29*size, angle=angle)
        else:
            painted_effects.draw_flight(shot.profile, x, y, size, angle, awakened=shot.skill_slot == 2)
        return
    color = PROJECTILE_COLORS[shot.profile]
    if shot.kind == "skill" and shot.profile == "3-crossbowman":
        color = (255, 189, 105)
    if release and shot.launched_at is not None:
        age = now - shot.launched_at
        if age < PROJECTILE_RELEASE_SECONDS:
            release_angle = atan2(target_y + 36 * target_scale - launch_y, target_x - launch_x)
            _draw_projectile_release(renderer, launch_x, launch_y, source_scale, release_angle, color,
                                     age / PROJECTILE_RELEASE_SECONDS)
    if skill is not None and draw_skill_projectile_art(skill.id, x, y, size, angle, progress):
        return
    if shot.profile == "5-herbalist":
        y += 16 * size * sin(pi * progress)
    _projectile_wake(_shape_drawer(renderer, x, y, size, angle), shot.profile, progress, color,
                     shot.kind == "skill")
    if shot.profile == "5-herbalist":
        angle += now * 9
    draw = _shape_drawer(renderer, x, y, size, angle)

    if shot.profile in ("2-archer", "3-crossbowman"):
        # Different shafts and fletching make a thin arrow and a short, heavy bolt.
        bolt = shot.profile == "3-crossbowman"
        rear, front, width = (-12, 11, 2.5) if bolt else (-16, 12, 1.7)
        draw(((rear, -width), (7, -width), (7, width), (rear, width)), OUTLINE)
        draw(((rear + 1, -1), (7, -1), (7, 1), (rear + 1, 1)), color)
        draw(((rear, 4), (rear + 7, 1), (rear + 6, -3), (rear - 1, -4)), color)
        draw(((4, -4.5), (front, 0), (4, 4.5)), OUTLINE)
        draw(((5, -2.5), (front - 1.5, 0), (5, 2.5)), HIGHLIGHT)
    elif shot.profile == "4-cleric":
        _diamond(draw, 1, 0, 11, 8, color, 106)
        _diamond(draw, 1, 0, 7, 6, OUTLINE, 237)
        _diamond(draw, 2, 0, 5, 4, color, 250)
        _diamond(draw, 3, 0, 2, 2, HIGHLIGHT, 255)
    elif shot.profile == "5-herbalist":
        draw(((-8, -4), (-6, -7), (2, -7), (6, -3), (6, 3), (1, 7), (-7, 6)), OUTLINE)
        draw(((-6, -3), (-4, -5), (1, -5), (4, -2), (4, 2), (0, 5), (-5, 4)), color)
        draw(((4, -3.5), (10, -3.5), (10, 3.5), (4, 3.5)), OUTLINE)
        draw(((6, -2), (9, -2), (9, 2), (6, 2)), (225, 176, 112))
        draw(((-6, -1), (-3, 1), (1, 1), (-2, 3), (-5, 3)), HIGHLIGHT, 230)
    elif shot.profile == "10-arcane-mage":
        draw(((-10, 0), (-5, -5), (4, -6), (12, 0), (4, 6), (-5, 5)), OUTLINE)
        _diamond(draw, 1, 0, 10, 5, color, 255)
        _diamond(draw, 3, 0, 6, 3, ARCANE_LIGHT, 255)
        _diamond(draw, -8, 5, 3, 1.5, color, 166)
    else:  # Frost shard
        draw(((-9, -3), (0, -5), (12, 0), (-1, 5), (-8, 3)), OUTLINE)
        draw(((-7, -2), (0, -3.5), (10, 0), (-1, 3.5), (-6, 2)), color)
        draw(((-6, 2), (-1, 3.5), (10, 0), (-3, 0)), ICE_LIGHT)


def _cross(draw, x, y, radius, color, alpha):
    draw(((x - radius, y - 2), (x + radius, y - 2), (x + radius, y + 2), (x - radius, y + 2)),
         color, alpha)
    draw(((x - 2, y - radius), (x + 2, y - radius), (x + 2, y + radius), (x - 2, y + radius)),
         color, alpha)
    _diamond(draw, x, y, 2, 2, HIGHLIGHT, alpha)


def _sword_contact(draw, progress, color, alpha, katana):
    # A thin target-local cut complements the much larger weapon arc on the caster.
    edge = ((-23, -5), (-12, -14), (2, -16), (16, -10), (28, 1))
    inner = ((-20, -3), (-10, -9), (2, -10), (13, -6), (28, 1))
    for a, b, c, d in zip(edge, edge[1:], inner, inner[1:]):
        draw((a, b, d, c), color, alpha)
    draw(((-10, -11), (3, -14), (15, -8), (2, -11)), HIGHLIGHT, alpha)
    if katana:
        draw(((-11, 9), (4, 11), (20, 8), (7, 7)), color, round(alpha * .64))
    _particles(draw, ((-16, 8, 6, 2), (14, 7, 8, 2), (20, -5, 4, 2)),
               progress, HIGHLIGHT, alpha)


def _ranged_contact(draw, profile, progress, color, alpha):
    bolt = profile == "3-crossbowman"
    width = 9 if bolt else 5
    _diamond(draw, 1, 0, 28 if bolt else 24, width + 2, OUTLINE, round(alpha * .74))
    _diamond(draw, 1, 0, 24 if bolt else 20, width, color, alpha)
    _diamond(draw, 6, 0, 17, 2.5, HIGHLIGHT, alpha)
    if bolt:
        _ring(draw, 20, 15, 2.3, color, round(alpha * .52), start=-1.15, sweep=2.3, segments=5)
        sparks = ((-9, 13, 7, 3), (-10, -13, 6, 3), (-21, 3, 5, 2))
    else:
        draw(((-20, -10), (-3, -3), (-11, -3), (-25, -9)), color, alpha)
        draw(((-22, 10), (-4, 4), (-10, 4), (-26, 9)), color, alpha)
        sparks = ((-19, 11, 7, 2), (-19, -10, 6, 2), (18, 6, 4, 2))
    _particles(draw, sparks, progress, color, alpha)


def _shield_contact(draw, progress, color, alpha):
    shape = ((-12, 13), (10, 16), (18, 5), (15, -9), (1, -18), (-12, -10))
    draw(shape, color, round(alpha * .45))
    # Two bars and a strong lip let the shield silhouette read without filling the target.
    draw(((-12, 13), (10, 16), (8, 11), (-10, 10)), color, alpha)
    draw(((10, 16), (18, 5), (14, 5), (8, 11)), color, alpha)
    draw(((-8, 7), (7, 10), (14, 4), (6, 8)), HIGHLIGHT, alpha)
    draw(((-11, -10), (1, -18), (0, -13), (-11, -7)), color, alpha)
    draw(((1, -18), (15, -9), (11, -7), (0, -13)), color, alpha)
    _particles(draw, ((-22, 1, 5, 4), (11, 19, 4, 5), (18, -14, 7, 3)),
               progress, color, alpha)


def _thief_contact(draw, progress, color, alpha):
    draw(((-31, -2), (-4, -6), (28, 1), (-4, 5)), color, round(alpha * .86))
    draw(((-20, -1), (7, -2), (24, 1), (6, 2)), HIGHLIGHT, alpha)
    draw(((-22, 8), (9, 4), (3, 8), (-27, 13)), color, round(alpha * .65))
    draw(((-17, -9), (10, -4), (2, -8), (-23, -13)), color, round(alpha * .51))
    _particles(draw, ((17, 7, 5, 2), (21, -7, 6, 2), (-18, -14, 4, 2)),
               progress, color, alpha)


def _ice_shards(draw, progress, color, alpha, *, spread):
    shards = ((-22, 22, 6), (-10, 36, 8), (9, 46, 8), (23, 25, 6))
    for offset, peak, width in shards:
        x = spread * offset
        y = peak * (.55 + .45 * progress)
        shape = ((x - width, -4), (x - width * .64, y * .50), (x + 1, y),
                 (x + width, y * .44), (x + width * .72, -4))
        draw(shape, color, round(alpha * .78))
        draw(((x - width * .3, -3), (x - width * .12, y * .52), (x + 1, y),
              (x + width * .47, y * .36)), ICE_LIGHT, round(alpha * .9))
    _particles(draw, ((-20, 20, 3, 4), (17, 34, 5, 2), (27, 14, 3, 5)),
               progress, ICE_LIGHT, alpha, rise=5)


def _frost_prison(draw, progress, color, alpha):
    """A ring of faceted ice erupts by the target's feet and sheds loose splinters."""
    bloom = min(1.0, .46 + 3.8 * progress)
    _ring(draw, 36 + 8 * bloom, 13 + 3 * bloom, 4, (55, 102, 170), alpha, segments=9)
    for x, depth, tip, width in ((-30, -3, 39, 8), (31, -2, 48, 9),
                                 (-23, 8, 54, 8), (20, 7, 59, 7)):
        height = tip * bloom
        side = -1 if x < 0 else 1
        lean = side * 5
        cornerstone = (x - 2, depth + height * .48)
        apex = (x + lean, depth + height)
        draw(((x - width, depth - 5), (x - width, depth + height * .31),
              apex, (x + width, depth + height * .43), (x + width, depth - 2)),
             (32, 61, 117), alpha)
        draw(((x - width + 2, depth - 3), (x - width + 2, depth + height * .26),
              apex, cornerstone), (80, 160, 214), alpha)
        draw((cornerstone, apex, (x + width - 2, depth + height * .40), (x + 1, depth - 1)),
             color, round(alpha * .88))
        draw((cornerstone, apex, (x + lean * .58, depth + height * .46)), ICE_LIGHT, alpha)
        y = depth + height + 14 * progress
        _diamond(draw, x + lean + side * 5, y, 2.4, 3.8, ICE_LIGHT, round(alpha * .76))
    _particles(draw, ((-22, 8, 4, 2), (27, 8, 4, 2), (-10, 23, 2, 4), (34, 18, 3, 3)),
               progress, color, alpha, rise=11)


def _splash(draw, progress, color, alpha):
    for x, y, tip in ((-19, 5, 15), (0, -1, 23), (17, 3, 17)):
        lift = tip * (.65 + .35 * progress)
        draw(((x - 13, y), (x - 4, y + 5), (x + 6, y + 3), (x + 12, y)),
             color, round(alpha * .53))
        draw(((x - 4, y + 4), (x - 1, y + lift), (x + 4, y + lift * .73), (x + 6, y + 3)),
             color, round(alpha * .76))
        draw(((x - 3, y + 3), (x - 1, y + lift), (x + 3, y + lift * .66), (x + 2, y + 4)),
             HIGHLIGHT, round(alpha * .75))
    _particles(draw, ((-20, 19, 3, 5), (-8, 30, 3, 3), (13, 28, 5, 3), (26, 13, 4, 3)),
               progress, color, alpha, rise=7)


def _ember_club_contact(draw, progress, color, alpha):
    coal = (198, 62, 42)
    width, height = 29 + 17 * progress, 30 + 12 * progress
    _ring(draw, width + 4, height + 3, 10, coal, round(alpha * .88), start=-1.32, sweep=2.62, segments=9)
    _ring(draw, width, height, 8, color, alpha, start=-1.24, sweep=2.54, segments=9)
    _ring(draw, width - 2, height - 2, 2.4, HIGHLIGHT, round(alpha * .88), start=-.87, sweep=1.75, segments=7)
    draw(((-14, -3), (-3, 7), (5, 5), (23, 12), (15, 2), (22, -8), (1, -6)), coal, alpha)
    _diamond(draw, 7, 1, 12, 5, color, alpha)
    _diamond(draw, 11, 1, 7, 2, HIGHLIGHT, alpha)
    _particles(draw, ((-15, 17, 4, 5), (1, 24, 3, 6), (21, 23, 4, 7), (35, 13, 7, 3),
                      (35, -10, 8, 4), (17, -23, 4, 6), (-9, -14, 4, 2)), progress, color, alpha, rise=8)


def _gravity_hook_contact(draw, progress, color, alpha):
    shift = 10 - 26 * progress
    retract = ((-7, 13), (5, 18), (16, 13), (21, 4), (18, -6), (10, -13), (0, -11), (-4, -4))
    hook = tuple((x + shift, y) for x, y in retract)
    tail = ((-43, -8), (-27, -1), (-10 + shift, 5), hook[0])
    _stroke(draw, tail, 6.5, (37, 103, 126), round(alpha * .80))
    _stroke(draw, tail, 2.7, color, alpha)
    _stroke(draw, ((-41, 9), (-26, 12), hook[0]), 1.7, ICE_LIGHT, round(alpha * .56))
    _stroke(draw, hook, 8, (53, 160, 188), alpha)
    _stroke(draw, hook, 4, color, alpha)
    _stroke(draw, hook[1:6], 1.5, ICE_LIGHT, alpha)
    draw(((shift - 8, -5), (shift + 5, -11), (shift + 2, 0)), ICE_LIGHT, alpha)
    for x, y in ((-13, -15), (-22, 15)):
        x -= 13 * progress
        draw(((x - 6, y), (x + 3, y - 3), (x + 1, y), (x + 3, y + 3)), color, round(alpha * .82))


def _maul_contact(ground, strike, progress, color, alpha):
    stone, dust, chips = (104, 113, 107), (174, 155, 127), (225, 214, 180)
    shift = 11 * progress
    path = ((-32, 1), (-15, -3), (-5, 2), (7, -2), (17, 3), (37 + shift, -1))
    _stroke(strike, path, 8, OUTLINE, round(alpha * .82))
    _stroke(strike, path, 3.7, color, alpha)
    _stroke(strike, ((-15, -3), (-9, -8), (4, -13)), 2.6, stone, alpha)
    _stroke(strike, ((17, 3), (24, 6), (29 + shift, 9)), 2.4, color, round(alpha * .70))
    _diamond(strike, 3 + shift, 0, 31, 3, HIGHLIGHT, round(alpha * .63))
    for x, top, span in ((-21, 13, 8), (-8, 23, 8), (7, 31, 9), (23, 17, 8)):
        x *= 1 + .46 * progress
        top *= .76 + .58 * progress
        ground(((x - span, 0), (x - span + 1, top * .53), (x - 4, top), (x + 2, top),
                (x + span, top * .56), (x + span, 1)), stone, round(alpha * .88))
        ground(((x - span + 2, 2), (x - span + 2, top * .55), (x - 4, top), (x, top),
                (x + 2, top * .57), (x + span - 2, 2)), dust, round(alpha * .84))
        _diamond(ground, x - 3, top * .65, 2.6, 2.0, chips, round(alpha * .80))
    for x, y in ((-26, 5), (-8, 7), (20, 4), (33, 6)):
        _diamond(ground, x * (1 + .70 * progress), y + 8 * progress, 10 + 6 * progress, 3.7,
                 dust, round(alpha * .56))
    _particles(ground, ((-28, 13, 5, 3), (-15, 27, 4, 4), (9, 35, 4, 3), (26, 21, 5, 3)),
               progress, chips, round(alpha * .91), rise=11)


def _reprisal_saber_contact(draw, progress, color, alpha, *, lateral):
    blue, shadow = (83, 176, 255), (37, 87, 153)
    travel = progress * (2 - progress)
    height_scale, height_offset = (.66, -36) if lateral else (1, 0)

    def swept(points):
        return tuple((x + 12 * travel, y * height_scale + height_offset - 9 * travel) for x, y in points)

    # A forward-down cut, matching the change in blade angle at contact.
    outer = swept(((-49, 32), (-30, 38), (-8, 32), (15, 17), (33, -5), (43, -25), (45, -41)))
    inner = swept(((-49, 32), (-32, 27), (-11, 18), (8, 1), (24, -17), (35, -31), (45, -41)))
    _stroke(draw, outer, 6.2, shadow, round(alpha * .84))
    for a, b, c, d in zip(outer, outer[1:], inner, inner[1:]):
        draw((a, b, d, c), blue, round(alpha * .90))
    _stroke(draw, outer[1:-1], 2.6, ICE_LIGHT, round(alpha * .96))
    _stroke(draw, swept(((-40, 23), (-24, 18), (-11, 9), (4, -4), (17, -19))),
            3.0, blue, round(alpha * .60))

    spark = swept(((-41, 30), (-21, 26), (-24, 17), (-2, 18), (13, 3), (10, -4), (38, -28)))
    _stroke(draw, spark, 6.8, (189, 138, 78), round(alpha * .83))
    _stroke(draw, spark, 4.0, color, alpha)
    _stroke(draw, spark[1:], 1.65, HIGHLIGHT, alpha)
    _stroke(draw, swept(((13, 9), (22, 11), (21, 4), (33, -1))), 2.2, color, round(alpha * .80))
    fragments = tuple((x, y * height_scale + height_offset, w, h) for x, y, w, h in (
        (-29, 14, 4, 2), (-7, 39, 3, 4), (16, 25, 4, 3), (37, -9, 4, 3), (40, -34, 5, 3),
    ))
    _particles(draw, fragments, progress, color, alpha, rise=-6)


def _rune_diamond(draw, x, y, width, height, color, alpha):
    outline = ((x, y - height), (x + width, y), (x, y + height), (x - width, y), (x, y - height))
    _stroke(draw, outline, 2.8, color, alpha)
    _diamond(draw, x, y, 3.6, 5.8, ARCANE_LIGHT, round(alpha * .90))


def _rune_sword_contact(draw, progress, color, alpha):
    reach = 25 + 13 * progress
    draw(((-42, 0), (-13, -8), (reach - 8, -6), (reach + 10, 0), (reach - 8, 6), (-13, 8)),
         (100, 77, 173), round(alpha * .86))
    draw(((-35, 0), (-12, -4), (reach - 4, -3), (reach + 5, 0), (reach - 4, 3), (-12, 4)), color, alpha)
    _diamond(draw, -1, 0, 32 + 6 * progress, 1.8, ARCANE_LIGHT, alpha)
    _rune_diamond(draw, reach - 8, 0, 11 + 8 * progress, 14 + 8 * progress, color, alpha)
    for y in (-13, 13):
        _diamond(draw, 6 + 12 * progress, y * (1 + .6 * progress), 5, 2.8, color, round(alpha * .77))


def _draw_impact(renderer, effect, progress, position_on_map, monster_position, *, strong):
    profile = effect.profile
    color = MELEE_COLORS.get(profile, PROJECTILE_COLORS.get(profile, HIGHLIGHT))
    x, y, scale = position_on_map(effect.pos)
    zoom = (1.25 if strong else 1.0) * (.87 + .55 * (1 - (1 - progress) ** 2))
    size = max(.6, scale) * zoom
    alpha = round(255 * (1 - progress) ** 1.28)
    dx, dy = DIRECTION_VECTORS[effect.direction]
    ahead_x, ahead_y, _ = position_on_map((effect.pos[0] + dx * .15, effect.pos[1] + dy * .15))
    angle = atan2(ahead_y - y, ahead_x - x)
    if effect.target is not None and effect.target.airborne:
        x, y, scale = monster_position(effect.target)
    ground = _shape_drawer(renderer, x, y + 5 * scale, size)
    if not strong and profile in DEFENDER_WEAPON_PROFILES:
        left = effect.direction == "left"
        height = 23 if profile == "13-ember-bulwark" else 35
        chest = _shape_drawer(renderer, x, y + height * scale, size, angle, mirror_y=left)
        if profile == "13-ember-bulwark":
            _ember_club_contact(chest, progress, color, alpha)
        elif profile == "14-gravity-warden":
            _gravity_hook_contact(chest, progress, color, alpha)
        elif profile == "15-stone-shell":
            crack = _shape_drawer(renderer, x, y + 5 * scale, size, angle, mirror_y=left)
            _maul_contact(ground, crack, progress, color, alpha)
        elif profile == "16-reprisal-guard":
            _reprisal_saber_contact(chest, progress, color, alpha, lateral=effect.direction in ("right", "left"))
        else:
            _rune_sword_contact(chest, progress, color, alpha)
        return

    chest = _shape_drawer(renderer, x, y + 35 * scale, size, angle)

    if profile in ("1-guardian", "11-field-medic", "12-bastion"):
        _ring(ground, 35, 10, 3, color, round(alpha * .57), start=.15, sweep=5.95)
        _shield_contact(chest, progress, color, alpha)
    elif profile in ("13-ember-bulwark", "15-stone-shell"):
        _ring(ground, 32, 12, 3, color, round(alpha * .74), segments=9)
        _diamond(chest, 0, 0, 17, 11, color, round(alpha * .80))
        _diamond(chest, 2, 1, 8, 5, HIGHLIGHT, alpha)
        _particles(chest, ((-21, -9, 7, 5), (-9, 17, 5, 7), (17, 12, 6, 4), (21, -12, 6, 6)),
                   progress, color, alpha, rise=5)
    elif profile == "14-gravity-warden":
        _ring(chest, 23, 18, 4, color, alpha, start=.7, sweep=4.8, segments=9)
        _ring(chest, 18, 14, 2, HIGHLIGHT, round(alpha * .8), start=.7, sweep=4.8, segments=9)
    elif profile in ("2-archer", "3-crossbowman"):
        _ranged_contact(chest, profile, progress, color, alpha)
    elif profile == "4-cleric":
        halo = _shape_drawer(renderer, x, y + 35 * scale, size, progress * 1.4)
        _ring(halo, 21, 21, 2, color, round(alpha * .60), start=.1, sweep=5.9)
        _diamond(halo, 0, 0, 15, 12, color, round(alpha * .42))
        _cross(halo, 0, 0, 8, HIGHLIGHT, alpha)
        _particles(halo, ((-20, 4, 3, 5), (13, 17, 3, 5), (16, -11, 4, 3)),
                   progress, color, alpha)
    elif profile == "5-herbalist":
        _ring(ground, 32, 9, 3, color, round(alpha * .57))
        _splash(ground, progress, color, alpha)
    elif profile == "6-frost-mage":
        _ring(ground, 34, 9, 3, color, round(alpha * .63), start=.25, sweep=5.75)
        _ice_shards(ground, progress, color, alpha, spread=.87)
    elif profile == "10-arcane-mage":
        _ring(chest, 15 + progress * 11, 10 + progress * 8, 2.2, color, round(alpha * .72), segments=8)
        _diamond(chest, 0, 0, 16, 9, color, round(alpha * .83))
        _diamond(chest, 1, 0, 9, 4, ARCANE_LIGHT, alpha)
        _particles(chest, ((-12, 6, 4, 2), (6, 12, 3, 3), (12, -8, 4, 2)),
                   progress, ARCANE_LIGHT, round(alpha * .86))
    elif profile == "7-shadow-thief":
        _thief_contact(chest, progress, color, alpha)
    elif profile == "18-sun-hammer":
        _ember_club_contact(chest, progress, color, alpha)
        _ring(ground, 30, 10, 2.8, color, round(alpha * .65))
    elif profile == "20-ash-reaper":
        _particles(chest, ((-8, -3, 3, 2), (-2, 6, 4, 2), (4, -5, 3, 2), (9, 3, 5, 2)),
                   progress, (255, 201, 141), alpha, rise=5)
    elif profile == "19-chainbreaker":
        extension = 8 + 14 * progress
        for sign in (-1, 1):
            chest(((-extension, -sign * 8), (-3, -sign * 3), (extension, sign * 9),
                   (2, sign * 4)), color, alpha)
        _stroke(chest, ((-6, 3), (1, 0), (10, -4)), 1.7, HIGHLIGHT, alpha)
    elif profile == "22-dawnblade":
        # A short nick at the contact point leaves the sword's own silhouette legible.
        _stroke(chest, ((-10, 8), (0, 1), (10, -6)), 2.4, color, alpha)
        _diamond(chest, 0, 1, 3 * (1 - progress), 5 * (1 - progress), HIGHLIGHT, alpha)
    elif profile == "23-thunder-fist":
        _cross(chest, 0, 2, 14 + 5 * progress, color, alpha)
        _ring(chest, 20 + progress * 8, 16, 3, HIGHLIGHT, round(alpha * .68))
    else:
        _sword_contact(chest, progress, color, alpha, profile in ("9-whitehair", "16-reprisal-guard"))

    if strong:
        _ring(chest, 35, 22, 2, color, round(alpha * .38), start=.55, sweep=3.95, segments=7)
        _particles(chest, ((26, 15, 5, 2), (-26, -14, 4, 2), (4, -23, 3, 3)),
                   progress, HIGHLIGHT, round(alpha * .78))


def _draw_rune_field(aura, now, position_on_map):
    radius = aura.radius
    if radius <= 0:
        return
    col, row = aura.pos
    west = position_on_map((col - radius, row))[0]
    east = position_on_map((col + radius, row))[0]
    south = position_on_map((col, row - radius))[1]
    north = position_on_map((col, row + radius))[1]
    _, _, scale = position_on_map(aura.pos)
    draw_skill_aura_art(
        "rune-ward", (west + east) / 2, (south + north) / 2, scale, now,
        radius=(abs(east - west) / 2, abs(north - south) / 2),
    )


def _weapon_guard_flash(draw, profile, progress, color, alpha):
    # Guard is a self buff; its symbols rise beside the caster without tracing a hit.
    for side in (-1, 1):
        x = side * (27 + 6 * progress)
        y = 4 + side * 5 + 6 * progress
        if profile == "13-ember-bulwark":
            draw(((x - 7, y), (x - 2, y + 9), (x + 2, y + 17), (x + 7, y + 4), (x + 3, y - 4)), color, alpha)
            _diamond(draw, x + side, y + 2, 2.8, 5.7, HIGHLIGHT, alpha)
            _diamond(draw, x + side * 5, y + 19, 2.2, 3.4, color, round(alpha * .74))
        elif profile == "14-gravity-warden":
            coil = ((x + side * 9, y + 7), (x + side * 5, y + 12), (x - side * 2, y + 10),
                    (x - side * 5, y + 4), (x - side * 4, y - 3), (x + side * 2, y - 4))
            _stroke(draw, coil, 4, color, alpha)
            _stroke(draw, coil[1:5], 1.4, ICE_LIGHT, alpha)
        elif profile == "15-stone-shell":
            draw(((x - 8, y - 6), (x - 5, y + 7), (x + 4, y + 10), (x + 8, y + 4),
                  (x + 7, y - 6)), color, round(alpha * .82))
            _stroke(draw, ((x - 4, y - 4), (x - 2, y + 5), (x + 3, y + 7)), 1.9, HIGHLIGHT, alpha)
            _diamond(draw, x + side * 4, y + 16, 3, 3.5, color, round(alpha * .73))
        elif profile == "16-reprisal-guard":
            sparks = ((x - 5, y - 9), (x + 3, y), (x - 3, y), (x + 5, y + 11))
            _stroke(draw, sparks, 5, color, alpha)
            _stroke(draw, sparks, 1.8, HIGHLIGHT, alpha)
        else:
            _rune_diamond(draw, x, y, 8.5, 11.6, color, alpha)


def _draw_skill_status(renderer, effect, kind, progress, position_on_map):
    if kind == "buff" and getattr(effect, "skill_slot", None) == 2:
        return  # The second-skill pose supplies the activation cue.
    profile = effect.profile
    color = MELEE_COLORS.get(profile, PROJECTILE_COLORS.get(profile, HIGHLIGHT))
    x, y, scale = position_on_map(effect.pos, elevated=kind in ("heal", "buff"))
    if (profile in PROFILE_SKILL or profile in specialist_art.PROFILE_SKILL) and kind == "buff":
        return  # The registered hand opens its focus, then its own orbit takes over.
    size = max(.6, scale)
    alpha = round(255 * min(1, (1 - progress) * 1.65))
    ground = _shape_drawer(renderer, x, y + 5 * scale, size * (1 + .33 * progress))

    if kind == "heal":
        _ring(ground, 33, 10, 3.6, color, round(alpha * .65))
        _ring(ground, 27, 7, 1.8, HIGHLIGHT, round(alpha * .30), start=2.65, sweep=2.95, segments=5)
        lift = 24 + 38 * progress
        center = _shape_drawer(renderer, x, y + lift * scale, size)
        _cross(center, 3, 9, 10, color, alpha)
        if profile == "5-herbalist":
            _particles(center, ((-23, 4, 5, 7), (21, 1, 5, 5), (-8, 21, 3, 5)),
                       progress, color, alpha, rise=10)
            _cross(center, -17, 1, 5, color, alpha)
        else:
            _cross(center, -21, 0, 6, color, alpha)
            _cross(center, 24, 20, 5, color, alpha)
            _particles(center, ((-28, 11, 3, 3), (18, 14, 4, 2), (15, 26, 3, 3)),
                       progress, HIGHLIGHT, alpha, rise=6)
    elif kind == "buff":
        _ring(ground, 35, 11, 3, color, round(alpha * .54), start=.2, sweep=5.8)
        center = _shape_drawer(renderer, x, y + (23 + 34 * progress) * scale, size)
        if profile == "1-guardian":
            _ring(center, 32, 26, 3.2, color, round(alpha * .6), start=.05, sweep=2.95, segments=7)
            _shield_contact(center, progress, color, round(alpha * .85))
        elif profile in DEFENDER_WEAPON_PROFILES:
            _weapon_guard_flash(center, profile, progress, color, alpha)
        else:
            for offset in (-25, 24):
                for height in (-2, 9):
                    center(((offset - 8, height - 4), (offset, height + 4),
                            (offset, height - 2), (offset - 7, height - 8)),
                           color, alpha)
                    center(((offset, height + 4), (offset + 8, height - 4),
                            (offset + 7, height - 8), (offset, height - 2)),
                           color, alpha)
            _particles(center, ((-17, 10, 3, 5), (1, 24, 4, 8), (17, 15, 3, 4)),
                       progress, HIGHLIGHT, alpha, rise=10)
    elif kind == "slow":
        _ring(ground, 39, 13, 3, color, round(alpha * .66))
        _ring(ground, 33, 9, 2, ICE_LIGHT, round(alpha * .35), start=.85, sweep=4.85)
        _ice_shards(ground, progress, color, alpha, spread=1.05)
    else:  # Stun
        if profile == "6-frost-mage":
            _frost_prison(ground, progress, color, alpha)
            return
        elif profile == "1-guardian":
            _ring(ground, 40, 12, 3, color, round(alpha * .64), start=.1, sweep=5.8)
            chest = _shape_drawer(renderer, x, y + (29 + 9 * progress) * scale, size * 1.1)
            _shield_contact(chest, progress, color, round(alpha * .82))
        else:
            _ring(ground, 31, 10, 2.5, color, round(alpha * .49), start=.1, sweep=5.8)
        center = _shape_drawer(renderer, x, y + (55 + 9 * progress) * scale, size)
        _ring(center, 26, 9, 1.8, color, round(alpha * .65), start=progress * tau, sweep=4.38)
        for phase in (0, tau / 3, 2 * tau / 3):
            angle = phase + progress * tau
            sx, sy = 26 * cos(angle), 8 * sin(angle)
            _diamond(center, sx, sy, 8, 5, color, alpha)
            _diamond(center, sx, sy, 3, 8, HIGHLIGHT, alpha)


def _draw_cast(renderer, effect, progress, position_on_map):
    """Make a brief flash on the skill user, separate from its target impact."""
    if getattr(effect, "skill_slot", None) == 2:
        return
    color = MELEE_COLORS.get(effect.profile, PROJECTILE_COLORS.get(effect.profile, HIGHLIGHT))
    x, y, scale = position_on_map(effect.pos, elevated=True)
    size = max(.6, scale)
    pulse = 1 - (1 - progress) ** 2
    alpha = round(255 * (1 - progress) ** 1.28)
    ground = _shape_drawer(renderer, x, y + 4 * scale, size)
    if effect.profile == "22-dawnblade":
        # An opening sun, before the first blade wave; leave the face unobstructed.
        horizon = _shape_drawer(renderer, x, y + (8 + 9 * pulse) * size, size)
        _ring(horizon, 20 + 20 * pulse, 15 + 20 * pulse, 3, DAWN_GOLD, alpha,
              start=.03, sweep=pi - .06, segments=12)
        for side in (-1, 1):
            for ray in range(3):
                start_x = side * (19 + ray * 3 + 7 * pulse)
                start_y = 7 + (2 - ray) * 7
                tip = (start_x + side * (6 + 12 * pulse), start_y + (3 - ray) * (3 + 5 * pulse))
                horizon(((start_x - side * 2, start_y), tip, (start_x + side * 3, start_y - 2)),
                        HIGHLIGHT if ray == 1 else DAWN_GOLD, alpha)
        return
    _ring(ground, 21 + 16 * pulse, 7 + 5 * pulse, 2.6, color, round(alpha * .84))
    _ring(ground, 17 + 10 * pulse, 5 + 4 * pulse, 1.4, HIGHLIGHT, round(alpha * .57),
          start=3, sweep=3.0, segments=5)

    rise = 13 + 29 * pulse
    sides = _shape_drawer(renderer, x, y + rise * scale, size)
    for side in (-1, 1):
        offset = side * (20 + 9 * pulse)
        _diamond(sides, offset, -2, 3.4, 11 - 4 * progress, color, alpha)
        _diamond(sides, offset, -1, 1.6, 7 - 3 * progress, HIGHLIGHT, round(alpha * .84))
        _diamond(sides, offset - 4 * side, 9, 2.4, 4.8, HIGHLIGHT, alpha)
        _diamond(sides, offset + 7 * side, -10, 4, 2.4, color, round(alpha * .72))


def _haste_chevron(draw, x, y, side, color, alpha):
    draw(((x - side * 6, y - 1), (x + side * 2, y + 5), (x + side * 2, y + 2),
          (x - side * 5, y - 4)), color, alpha)
    draw(((x + side * 2, y + 5), (x + side * 7, y - 1), (x + side * 6, y - 4),
          (x + side * 2, y + 2)), color, alpha)


def _draw_first_skill_auras(draw, ground, body, kinds, profile, phase, breath):
    colors = {kind: FIRST_SKILL_COLORS[kind] for kind in kinds}
    if "power" in colors and profile == "9-whitehair":
        colors["power"] = (255, 140, 163)
    elif "power" in colors and profile == "10-arcane-mage":
        colors["power"] = PROJECTILE_COLORS[profile]
    elif profile in ("24-ripple-mage", "25-dream-mage"):
        colors = dict.fromkeys(colors, PROJECTILE_COLORS[profile])
    primary = kinds[0]
    band = 3.8 if primary == "guard" else 3.0
    color = colors[primary]

    # Keep one continuous floor outline and two open side bands. The floor
    # surrounds the feet and the side bands leave the middle of the sprite clear.
    _ring(ground, 35 + breath, 10.5, 3.1, color, round(169 + 37 * breath), segments=10)
    for angle in (0, pi):
        _ring(body, 38 + breath, 29, band, color, round(166 + 38 * breath),
              start=angle - .68, sweep=1.36, segments=5)
        _ring(body, 37 + breath, 28, 1.2, HIGHLIGHT, round(87 + 30 * breath),
              start=angle - .32, sweep=.59, segments=3)

    for side, offset in ((-1, 0.12), (1, .62)):
        if "guard" in colors:
            color = colors["guard"]
            orbit = phase * 2.8 + offset * tau
            sx = side * (35 + 4 * cos(orbit))
            sy = 27 + 13 * sin(orbit)
            _diamond(draw, sx, sy, 4.5, 6, color, round(168 + 47 * breath))
            _diamond(draw, sx, sy + 1, 1.5, 3.4, HIGHLIGHT, round(131 + 45 * breath))
        if "power" in colors:
            color = colors["power"]
            lift = (phase * 1.28 + offset) % 1
            sx, sy = side * (30 + 5 * sin(pi * lift)), 16 + 39 * lift
            alpha = round(151 + 82 * sin(pi * lift))
            _diamond(draw, sx, sy, 3.5, 7, color, alpha)
            _diamond(draw, sx - side * 4, sy - 7, 2.6, 3.8, HIGHLIGHT, round(alpha * .84))
        if "haste" in colors:
            color = colors["haste"]
            lift = (phase * 1.9 + offset) % 1
            sx, sy = side * (26 + 5 * lift), 11 + 29 * lift
            alpha = round(147 + 81 * sin(pi * lift))
            _haste_chevron(draw, sx, sy, side, color, alpha)
            _diamond(draw, sx + 2 * side, sy - 7, 3.4, 2.2, HIGHLIGHT, round(alpha * .74))


def _draw_active_auras(renderer, aura, now, position_on_map):
    x, y, scale = position_on_map(aura.pos, elevated=True)
    size = max(.6, scale)
    enhanced = tuple(kind for kind in FIRST_SKILL_COLORS if kind in aura.first_skill_kinds and kind in aura.kinds)
    if enhanced and aura.profile in sniper_art.PALETTES:
        sniper_art.stamp(aura.profile, x+18*size, y+(38+2*sin(now*3))*size, .78*size, .55,
                         .62+.16*sin(now*3))
    elif enhanced and aura.profile in medic_art.PROFILE_SKILL:
        medic_art.stamp(medic_art.PROFILE_SKILL[aura.profile], x+17*size, y+(32+3*sin(now*3))*size,
                        size*.77, -.18, .66)
    elif enhanced and aura.profile in specialist_art.PROFILE_SKILL:
        specialist_art.stamp(specialist_art.PROFILE_SKILL[aura.profile], x+18*size,
                             y+(32+3*sin(now*4))*size, .65*size, .4, .63)
    elif enhanced and aura.profile in PROFILE_SKILL:
        draw_spell_focus(PROFILE_SKILL[aura.profile], x, y, size, now)
    elif enhanced:
        phase = now + .13 * (aura.pos[0] - aura.pos[1])
        breath = (1 + sin(phase * tau * .7)) / 2
        draw = _shape_drawer(renderer, x, y, size)
        ground = _shape_drawer(renderer, x, y + 4 * scale, size)
        body = _shape_drawer(renderer, x, y + 31 * scale, size)
        _draw_first_skill_auras(draw, ground, body, enhanced, aura.profile, phase, breath)

    for kind in aura.kinds:
        if kind == "rune-ward":
            _draw_rune_field(aura, now, position_on_map)
        elif kind == "regen":
            draw_skill_aura_art("regeneration-potion", x, y, size, now)
        elif kind in DEFENDER_AURAS or kind in GUARD_AURAS:
            limit = _SKILL_STACK_LIMITS.get(kind, 0)
            skill_id = "thunder-forms-charge" if kind == "thunder-forms" and aura.stacks < limit else kind
            draw_skill_aura_art(skill_id, x, y, size, now, stacks=aura.stacks, limit=limit, windup=aura.windup)

    # Sword Dance contributes haste while its power can overlap the first skill.
    if aura.profile == "0-swordsman" and "haste" in aura.kinds:
        draw_skill_aura_art("sword-dance", x, y, size, now)
    # The final slash can finish just before White Storm's invulnerability expires.
    if aura.profile == "9-whitehair" and "guard" in aura.kinds and "white-storm" not in aura.kinds:
        draw_skill_aura_art("white-storm", x, y, size, now)


_SKILL_STACK_LIMITS = {"dawn-charge": 6, "dawn-cleave": 6, "thunder-reprisal": 4,
                       "thunder-forms": 5, "ash-judgment": 8}


def draw_skill_auras(auras, now, *, position_on_map):
    """Draw duration markers only for status effects supplied by combat."""
    if not auras:
        return
    renderer = pico2d.open_canvas.__globals__["renderer"]
    pico2d.SDL_SetRenderDrawBlendMode(renderer, pico2d.SDL_BLENDMODE_BLEND)
    for aura in auras:
        _draw_active_auras(renderer, aura, now, position_on_map)


def draw_attack_effects(projectiles, effects, now, *, position_on_map, monster_position, behind_units=False):
    """Paint active attacks at logical tile positions using the shared battle time."""
    if not projectiles and not effects:
        return
    renderer = pico2d.open_canvas.__globals__["renderer"]
    pico2d.SDL_SetRenderDrawBlendMode(renderer, pico2d.SDL_BLENDMODE_BLEND)
    releases = set()
    for projectile in projectiles:
        cast_away = projectile.direction == "up"
        if cast_away == behind_units:
            cast = (projectile.profile, projectile.source_pos, projectile.launched_at)
            has_flash = projectile.kind == "skill" or projectile.profile in painted_effects.PROFILES
            release = has_flash and cast not in releases
            if release:
                releases.add(cast)
            _draw_projectile(renderer, projectile, now, position_on_map, monster_position, release=release)
    for effect in effects:
        progress = (now - effect.started_at) / effect.duration
        if 0 <= progress < 1:
            kind = effect.kind
            if behind_units:
                continue
            if effect.armor_hits_left is not None:
                impact = (now - effect.started_at - effect.visual_delay) / ARMOR_IMPACT_SECONDS
                if 0 <= impact < 1:
                    _draw_hit_armor(renderer, effect, impact, position_on_map, monster_position)
                if effect.profile not in painted_effects.PROFILES:
                    continue
            if kind in ("dawn-sweep", "sword-rain-wave"):
                continue  # The painted trail is projected onto the resolved cells.
            if effect.profile in sniper_art.PALETTES:
                sniper_art.impact(effect, now-effect.started_at-effect.visual_delay, position_on_map, monster_position)
                continue
            if effect.profile in medic_art.PROFILE_SKILL:
                if (kind == "cast" and effect.skill_slot == 2
                        and medic_art.PROFILE_SKILL[effect.profile] in ("creed-field", "sanctuary-lantern")):
                    x, y, size = position_on_map(effect.pos, elevated=True)
                    painted_effects.draw_contact(effect.profile, x, y+32*size, size, progress, awakened=True)
                    continue
                if kind in ("cast", "buff"):
                    continue
                if effect.target is not None:
                    x, y, size = monster_position(effect.target)
                else:
                    x, y, size = position_on_map(effect.pos, elevated=effect.on_player)
                impact = (now-effect.started_at-effect.visual_delay)/max(.01,effect.duration-effect.visual_delay)
                if kind == "life-burst":
                    # The full dragon is painted at the death site. Only embers reach bystanders.
                    if 0 <= impact < 1:
                        painted_effects.draw_cel(effect.profile, 5, x, y+(26+6*impact)*size,
                                                32*size, opacity=1-impact)
                    continue
                if kind in ("life-flame", "life-burn"):
                    size_multiplier = .72 if kind == "life-flame" else .48
                    painted_effects.draw_contact(effect.profile, x, y+29*size, size*size_multiplier, impact,
                                                 awakened=kind == "life-flame")
                    continue
                medic_art.contact(medic_art.PROFILE_SKILL[effect.profile], x, y, size, impact,
                                  small=effect.skill_slot != 2, cleansed=kind=="medic-cleanse",
                                  restorative=effect.on_player)
                continue
            if effect.profile in painted_effects.PROFILES:
                if kind in ("cast", "buff", "echo-pulse", "dream-mark", "dream-burst",
                            "shadow-mark", "tidal-anchor", "device-placement"):
                    continue
                if kind == "elegy-dispel":
                    x, y, size = position_on_map(effect.pos)
                    draw_spell_contact(PROFILE_SKILL[effect.profile], x, y, size, progress, dispel=True)
                    continue
                if effect.target is not None and (effect.target.airborne or effect.target.hp > 0):
                    x, y, size = monster_position(effect.target)
                else:
                    x, y, size = position_on_map(effect.pos, elevated=effect.on_player)
                age = now - effect.started_at - effect.visual_delay
                duration = min(.38, max(.01, effect.duration - effect.visual_delay))
                # Reserve the full silhouette for the shared field. Each victim gets a compact hit.
                hit_scale = size*.53 if kind in ("tidal-vortex", "resonance-hit", "dream-hit") else size
                painted_effects.draw_contact(effect.profile, x, y+29*size, hit_scale, age/duration,
                                             awakened=effect.skill_slot == 2,
                                             flip="h" if effect.direction == "left" else "")
                continue
            if effect.skill_slot == 2 or kind in DEFENDER_EFFECTS or kind in GUARD_SKILL_COLORS or kind == "skill":
                _draw_second_skill_contact(effect, progress, position_on_map, monster_position)
            elif kind == "cast":
                _draw_cast(renderer, effect, progress, position_on_map)
            elif kind in ("heal", "buff", "slow", "stun"):
                _draw_skill_status(renderer, effect, kind, progress, position_on_map)
            else:
                _draw_impact(renderer, effect, progress, position_on_map, monster_position, strong=False)


def draw_hostile_projectiles(projectiles, *, position_on_map, monster_position):
    """Place hostile darts on their live paths, including the height of flying enemies."""
    if not projectiles:
        return
    renderer = pico2d.open_canvas.__globals__["renderer"]
    pico2d.SDL_SetRenderDrawBlendMode(renderer, pico2d.SDL_BLENDMODE_BLEND)
    for shot in projectiles:
        x, y, scale = position_on_map(shot.pos)
        _, ground_y, _ = position_on_map(shot.source.pos)
        _, monster_y, _ = monster_position(shot.source)
        tx, ty, target_scale = position_on_map(shot.target.pos, elevated=True)
        _, target_ground_y, _ = position_on_map(shot.target.pos)
        travelled = dist(shot.pos, shot.source_pos)
        left = dist(shot.pos, shot.target.pos)
        t = travelled / (travelled + left) if travelled + left else 1
        y += (monster_y - ground_y + 35*scale)*(1-t) + (ty - target_ground_y + 33*target_scale)*t
        angle = atan2(ty + 33*target_scale - y, tx-x)
        dart = _shape_drawer(renderer, x, y, scale, angle)
        dart(((-16, 1), (-6, -2), (-1, -4), (8, 0), (0, 4), (-6, 2)), (64, 42, 46))
        dart(((-12, 0), (-3, -1), (-1, -3), (6, 0), (-1, 3), (-4, 1)), (249, 142, 81))
        dart(((-3, 0), (0, -1), (5, 0), (0, 1)), (255, 228, 161))


def _draw_hit_armor(renderer, effect, progress, position_on_map, monster_position):
    """Flash a barrier facet against the incoming hit, then show its falling shards."""
    target = effect.target
    if target.hp > 0 and not target.reachedGoal:
        x, y, scale = monster_position(target)
    else:
        x, y, scale = position_on_map(effect.pos)
    dx, dy = DIRECTION_VECTORS[effect.direction]
    height = 59 if target.profile == "castle-overlord" else 39
    x -= 13 * dx * scale
    y += (height - 5 * dy) * scale
    scale *= 1.16 if target.profile == "castle-overlord" else 1.0
    strength = (1 - progress) ** .82
    shattered = effect.armor_hits_left == 0
    side = -1 if dx > 0 else 1
    lean = .17 * side
    if shattered:
        # Two pieces of the broken ward lift in opposite directions before fading.
        for sign in (-1, 1):
            pull = progress * 23
            piece = _shape_drawer(renderer, x + sign * pull * scale, y + (8 - 13 * progress) * progress * scale,
                                  scale, sign * (.06 + progress * .60), mirror_y=False)
            edge = ((sign, 18), (sign * 12, 12), (sign * 17, -1),
                    (sign * 9, -13), (sign, -16), (sign * 4, 1), (sign, 18))
            piece((edge[0], edge[1], edge[2], edge[3], edge[5]), ARMOR_PANE, round(137 * strength))
            _stroke(piece, edge, 2.0, ARMOR_AMBER, round(244 * strength))
            _stroke(piece, edge[4:], 1.3, HIGHLIGHT, round(235 * strength))
    else:
        draw = _shape_drawer(renderer, x, y, scale * (1 + .10 * progress), lean)
        face = ((-12, 9), (-6, 16), (6, 17), (13, 9), (12, -3), (6, -13), (0, -16), (-9, -10), (-13, 0))
        draw(face, ARMOR_PANE, round(120 * strength))
        _stroke(draw, face + face[:1], 3.8, ARMOR_PANE, round(230 * strength))
        _stroke(draw, face[1:7], 1.8, ARMOR_LILAC, round(245 * strength))
        _stroke(draw, (face[1], face[2], face[3]), 1.0, HIGHLIGHT, round(242 * strength))
        _stroke(draw, ((-11, 6), (-3, 7), (1, 11)), 1.4, ARMOR_AMBER, round(200 * strength))

    shards = _shape_drawer(renderer, x, y, scale)
    spread = 1 + progress * (1.45 if shattered else .92)
    for index, (sx, sy) in enumerate(((-16, 11), (21, 13), (-20, -4), (11, 19), (20, -9), (-9, -17))):
        sx *= spread
        sy = sy * spread + 8 * progress
        width = (4.7 if shattered else 3.1) * (1 - .44 * progress)
        tint = ARMOR_AMBER if shattered or index % 2 == 0 else ARMOR_LILAC
        shards(((sx - width, sy - 1), (sx + width, sy + 5), (sx + 1, sy - 3)), tint, round(243 * strength))
        if index < 2:
            shards(((sx, sy + 1), (sx + 2, sy + 4), (sx + 3, sy + 2)), HIGHLIGHT, round(235 * strength))


def _draw_second_skill_contact(effect, progress, position_on_map, monster_position):
    kind = effect.kind
    if kind in ("cast", "buff", "stone-shell", "rune-ward", "echo-pulse", "dream-mark", "device-placement") or (
            effect.on_player and kind in ("ember-burst", "flame-twilight")):
        return  # Their painted cast or ongoing aura is attached to the unit.
    skill = character_skill(effect.profile, 2)
    if skill is None:
        return
    if kind == "white-storm":
        if progress >= .30:
            return
        progress /= .30
    if kind in ("heal", "field-aid"):
        variant = "heal"
    elif kind == "gravity-pull":
        variant = "area"
    elif kind == "stone-break":
        variant = "shatter"
    elif skill.id == "thunder-forms":
        progress = (progress * effect.duration - effect.visual_delay) / THUNDER_IMPACT_SECONDS
        if not 0 <= progress < 1:
            return
        variant = "uppercut" if effect.follow_up else "impact"
    elif effect.visual_delay:
        progress = (progress * effect.duration - effect.visual_delay) / (effect.duration - effect.visual_delay)
        if not 0 <= progress < 1:
            return
        variant = "impact"
    else:
        variant = "impact"
    target = effect.target
    if target is not None and (target.airborne or (target.hp > 0 and not target.reachedGoal)):
        x, y, scale = monster_position(target)
    else:
        x, y, scale = position_on_map(effect.pos, elevated=effect.on_player)
    draw_skill_contact_art(skill.id, x, y, scale, effect.direction, progress,
                           variant=variant, compact=target is not None)
