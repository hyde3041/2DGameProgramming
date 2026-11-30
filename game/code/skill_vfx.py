"""Render skill releases and painted overlays on the logical battle canvas."""

import json
from dataclasses import dataclass, replace
from functools import lru_cache
from math import atan2, cos, hypot, pi, radians, sin, sqrt
from pathlib import Path

import pico2d
import medic_art
import painted_effects
import sniper_art
import specialist_art

from caster_spell_art import (
    DREAM_GOLD, DREAM_SOCKETS, DREAM_WHITE, ECHO_LIGHT, ECHO_SOCKETS, caster_pose_sockets,
    draw_caster_contact, draw_dream_bud, draw_dream_footprint, draw_echo_footprint, draw_echo_socket,
)
from character import ATTACK_FRAME_COUNT, ATTACK_HIT_FRAMES
from character_skills import (CASTER_PULSE_INTERVALS, CASTER_RELEASE, MEDIC_RELEASE, SWORD_RAIN_INTERVAL,
                             SWORD_RAIN_SECONDS, SWORD_RAIN_WINDUP, character_skill)
from expedition_spell_art import (
    COLORS as SPELL_COLORS, FOCUS_SKILL, PROFILE_SKILL, SOCKET_POSES, SOCKETS, draw_spell_contact, draw_spell_ground,
    draw_pixel_stamp, draw_spell_link, draw_spell_socket, draw_tempest_radius, release_expedition_spell_art,
)
from skill_motion import (
    DAWN_CAST_RELEASE,
    ECHO_CAST_RELEASE,
    SHIELD_BASH_RELEASE,
    SWORD_DANCE_CAST_RELEASES,
    SWORD_DANCE_FOLLOW_THROUGH,
    THUNDER_COMBO_RELEASES,
    THUNDER_FOLLOW_THROUGH,
    THUNDER_SINGLE_RELEASE,
    caster_cast_phase,
    echo_cast_phase,
    sample_skill_pose,
    skill_cast_duration,
)


_ART = Path(__file__).resolve().parents[1] / "asset/pixel/effect/skill-two"
_WIDTH, _HEIGHT = 144, 112


@dataclass(frozen=True)
class _Look:
    atlas: str
    tile: int
    motion: str
    travel: int = 0
    size: float = 1.0


_LOOKS = {
    "sword-dance": _Look("steel-strikes", 0, "sword"),
    "shield-bash": _Look("steel-strikes", 4, "shield"),
    "split-arrows": _Look("cast-a", 2, "shot", 37),
    "weak-point": _Look("cast-a", 3, "shot", 52),
    "sanctuary": _Look("cast-a", 4, "bloom", 15, 1.05),
    "regeneration-potion": _Look("cast-a", 5, "drift", 12, 1.04),
    "frozen-prison": _Look("cast-a", 6, "spires", 7, 1.08),
    "paralysis-needle": _Look("cast-a", 7, "shot", 42, .90),
    "white-storm": _Look("cast-b", 0, "sweep", 19, 1.12),
    "field-aid": _Look("cast-b", 1, "ribbons", 9, .89),
    "bastion-stance": _Look("cast-b", 2, "plates", 10, 1.06),
    "ember-burst": _Look("cast-b", 3, "burst", 16, 1.19),
    "gravity-pull": _Look("cast-b", 4, "pull", 17, 1.13),
    "stone-shell": _Look("cast-b", 5, "plates", 8, .95),
    "thunder-reprisal": _Look("cast-b", 6, "bolt", 14, .98),
    "rune-ward": _Look("cast-b", 7, "ward", 4, 1.06),
    "sun-wheel": _Look("cast-c", 0, "sweep", 14, 1.02),
    "ash-judgment": _Look("cast-c", 2, "sweep", 16, 1.12),
    "flame-twilight": _Look("cast-c", 3, "sweep", 24, 1.12),
    "dawn-cleave": _Look("dawn-wing", 2, "wing"),
    "thunder-forms": _Look("thunder-strike", 1, "punch"),
}

_CONTACTS = {skill: replace(look, atlas="impact-" + look.atlas[-1])
             for skill, look in _LOOKS.items() if look.atlas.startswith("cast-")}
_CONTACTS.update({skill: replace(_LOOKS[skill], tile=5) for skill in ("dawn-cleave", "thunder-forms")})
_CONTACTS["sword-dance"] = replace(_LOOKS["sword-dance"], tile=3)
_CONTACTS["shield-bash"] = replace(_LOOKS["shield-bash"], tile=6)

_AURA_ART = {
    "sword-dance": _Look("steel-strikes", 7, "drift"),
    "ash-judgment": _Look("cast-c", 6, "drift"),
    "bastion-stance": _Look("cast-c", 7, "ward"),
    "stone-shell": _Look("cast-c", 8, "ward"),
    "dawn-cleave": _Look("dawn-wing", 6, "drift"),
    "thunder-forms": _Look("thunder-strike", 6, "drift"),
}
_RUNE_CINDERS = _Look("cast-b", 8, "drift")
_RUNE_FIELD_SPARK = _Look("impact-b", 8, "drift")
_SELF_HEAL = _Look("impact-c", 6, "bloom")
_FLIGHT = {
    "split-arrows": _Look("impact-a", 8, "shot"),
    "weak-point": _Look("impact-c", 7, "shot"),
}
_GROUND_STRIKES = frozenset(("dawn-cleave", "ash-judgment"))
_LOCAL_RELEASES = _GROUND_STRIKES | {"ember-burst", "flame-twilight", "sun-wheel"}

# Source sockets at the release pose, measured from the foot pivot in effect pixels.
# The side socket mirrors with the complete character sprite.
_CAST_POINTS = {
    "shield-bash":      (((24, 29), (-36, 43), (30, 39)), (248, 204, 124)),
    "split-arrows":     (((28, 34), (-29, 34), (34, 35)), (230, 211, 131)),
    "weak-point":       (((34, 42), (25, 45), (48, 42)), (167, 220, 255)),
    "sanctuary":        (((-27, 69), (24, 76), (25, 75)), (124, 245, 194)),
    "regeneration-potion": (((22, 42), (-22, 42), (17, 28)), (200, 239, 132)),
    "frozen-prison":    (((29, 73), (-29, 76), (34, 60)), (127, 213, 255)),
    "paralysis-needle": (((31, 34), (-30, 43), (48, 36)), (186, 133, 247)),
    "arcane-focus":     (((36, 46), (27, 39), (41, 43)), (205, 154, 255)),
    "field-aid":        (((14, 40), (-23, 41), (20, 41)), (137, 239, 172)),
    "bastion-stance":   (((25, 38), (-30, 41), (37, 36)), (242, 181, 117)),
    "ember-burst":      (((33, 24), (-41, 27), (43, 37)), (255, 148, 82)),
    "gravity-pull":     (((36, 41), (-40, 49), (39, 41)), (177, 133, 255)),
    "stone-shell":      (((0, 38), (2, 39), (3, 38)), (193, 217, 148)),
    "thunder-reprisal": (((43, 33), (-51, 34), (41, 32)), (247, 219, 133)),
    "rune-ward":        (((20, 37), (-26, 51), (24, 35)), (177, 154, 255)),
    "resonant-focus":   (ECHO_SOCKETS[0], ECHO_LIGHT),
    "lull-focus":       (DREAM_SOCKETS[0], DREAM_GOLD),
    "echo-wave":        (ECHO_SOCKETS[2], ECHO_LIGHT),
    "dream-seed":       (DREAM_SOCKETS[2], DREAM_GOLD),
    **{skill: (SOCKETS[skill], colors[-1]) for skill, colors in SPELL_COLORS.items()},
    **{focus: (SOCKET_POSES[skill][0], SPELL_COLORS[skill][-1]) for focus, skill in FOCUS_SKILL.items()},
}
_EMIT_DIRECTION = {"down": (.66, -.65), "up": (-.32, .94), "left": (-1, .13), "right": (1, .13)}
_IMMEDIATE_CASTS = {"sanctuary", "regeneration-potion", "field-aid", "frozen-prison",
                    "paralysis-needle", "ember-burst", "gravity-pull"}


def _pose_socket(points, direction, pose):
    x, y = points[0 if direction == "down" else 1 if direction == "up" else 2]
    if direction == "left":
        x = -x
    if pose is not None:
        c, s = cos(pose.angle), sin(pose.angle)
        x, y = x * c - y * s + pose.offset_x, x * s + y * c + pose.offset_y
    return x, y


_WEAPON_SKILLS = {
    "sword-dance": ("swordsman", (144, 211, 255)),
    "white-storm": ("whitehair", (247, 143, 156)),
    "sun-wheel": ("sun-hammer", (255, 170, 78)),
    "sword-rain": ("chainbreaker", (255, 194, 85)),
    "ash-judgment": ("ash-reaper", (183, 156, 244)),
    "flame-twilight": ("flameblade", (255, 125, 76)),
    "dawn-cleave": ("dawnblade", (255, 211, 116)),
    "thunder-forms": ("thunder-fist", (124, 221, 255)),
    **{skill: (slug, _CAST_POINTS[skill][1]) for skill, slug in (
        ("shield-bash", "guardian"), ("field-aid", "field-medic"), ("bastion-stance", "bastion"),
        ("ember-burst", "ember-bulwark"), ("gravity-pull", "gravity-warden"), ("stone-shell", "stone-shell"),
        ("thunder-reprisal", "reprisal-guard"), ("rune-ward", "rune-bastion"),
    )},
}
_SOURCE_SKILLS = _CAST_POINTS.keys() | _WEAPON_SKILLS.keys()


@lru_cache(maxsize=16)
def _weapon_sockets(slug):
    path = Path(__file__).resolve().parents[2] / "metadata/character/sprites" / f"{slug}.json"
    spec = json.loads(path.read_text(encoding="utf-8"))
    px, py = (n / 2 for n in spec["pivot"])
    frames = spec.get("weapon_socket_frames", {})
    return spec["hit_frame"], {
        view: tuple(tuple((x - px, py - y) for x, y in pair) for pair in pairs) for view, pairs in frames.items()
    }


def _weapon_socket(skill_id, direction, pose, attack_frame, endpoint):
    hit, frames = _weapon_sockets(_WEAPON_SKILLS[skill_id][0])
    if not frames:
        return _pose_socket(_CAST_POINTS[skill_id][0], direction, pose)
    frame = hit if attack_frame is None else attack_frame
    if pose is not None and pose.action == "idle":
        frame = 0
    prefix = skill_id.replace("-", "_") + "_"
    if prefix + "front" not in frames:
        prefix = ""
    points = [frames[prefix + view][frame][endpoint] for view in ("front", "back", "side")]
    return _pose_socket(points, direction, pose)


def _cast_socket(skill_id, direction, pose, attack_frame=None):
    if skill_id in _WEAPON_SKILLS:
        return (*_weapon_socket(skill_id, direction, pose, attack_frame, 1), _WEAPON_SKILLS[skill_id][1])
    points, color = _CAST_POINTS[skill_id]
    return (*_pose_socket(points, direction, pose), color)


def _light_pixel(renderer, x, y, size, color, alpha):
    if alpha > 0:
        pico2d.SDL_SetRenderDrawColor(renderer, *color, alpha)
        side = max(1, round(size))
        pico2d.SDL_RenderFillRect(renderer, pico2d.SDL_Rect(
            round(x - side / 2), pico2d.get_canvas_height() - 1 - round(y + side / 2), side, side,
        ))


def _shot_streak(renderer, x, y, dx, dy, scale, age):
    """A brief spray of warm grains, rooted at the painted barrel."""
    fade = 1 - age
    for spread, reach in ((-.21, 13), (-.08, 21), (.09, 24), (.22, 16)):
        vx, vy = dx - dy * spread, dy + dx * spread
        for step in range(5):
            distance = scale * (step + 1) * reach * (.5 + age) / 5
            _light_pixel(renderer, x + vx * distance, y + vy * distance, (4 - .5 * step) * scale,
                         (255, 242, 198) if step < 2 else (245, 174, 95), round(244 * fade))


def draw_skill_origin_art(x, y, scale, skill_id, direction, progress, *, pose=None, socket=None, attack_frame=None):
    """A short burst travels out from the actual hand, tool, or armor socket."""
    if not 0 <= progress < 1:
        return
    dx, dy, color = _cast_socket(skill_id, direction, pose, attack_frame)
    if socket is not None:
        dx, dy = socket
    x += dx * scale
    y += dy * scale
    if skill_id in FOCUS_SKILL:
        draw_spell_socket(FOCUS_SKILL[skill_id], x, y, scale, progress)
        return
    vx, vy = _EMIT_DIRECTION[direction]
    if skill_id in ("resonant-focus", "echo-wave", "lull-focus", "dream-seed"):
        profile = "24-ripple-mage" if skill_id in ("resonant-focus", "echo-wave") else "25-dream-mage"
        painted_effects.draw_source(profile, x, y, scale, progress, angle=atan2(vy, vx))
        return
    if direction == "up":
        vx = -.49 if dx < 0 else .49
    if skill_id in ("sanctuary", "regeneration-potion", "field-aid", "frozen-prison",
                    "arcane-focus", "stone-shell", "rune-ward"):
        vx, vy = vx * .55, .90
    renderer = pico2d.open_canvas.__globals__["renderer"]
    pico2d.SDL_SetRenderDrawBlendMode(renderer, pico2d.SDL_BLENDMODE_BLEND)
    if skill_id == "ash-judgment":
        grip_x, grip_y = _weapon_socket(skill_id, direction, pose, attack_frame, 0)
        length = max(1, hypot(dx - grip_x, dy - grip_y))
        _shot_streak(renderer, x, y, (dx - grip_x) / length, (dy - grip_y) / length, scale, progress)
        return
    glow = min(1.0, (1 - progress) * 1.45) ** .84
    light = (255, 250, 229)
    _light_pixel(renderer, x, y, 8 * scale, color, round(237 * glow))
    _light_pixel(renderer, x, y, 4 * scale, light, round(254 * glow))
    for index, (reach, scatter) in enumerate(((7, 0), (12, -3), (16, 5), (21, -7), (27, 2), (31, 7))):
        distance = (reach * (.35 + .85 * progress)) * scale
        spread = scatter * (.45 + progress) * scale
        px, py = x + vx * distance - vy * spread, y + vy * distance + vx * spread
        _light_pixel(renderer, px, py, (4 if index < 3 else 3) * scale,
                     light if index in (0, 2) else color, round(233 * glow))


def draw_skill_source_events(effects, now, *, position_on_map, monster_position=None, behind_units=False):
    """Show the first-skill release and tie immediate support casts to their resolved recipients."""
    melee_flashes = set()
    for effect in effects:
        if effect.profile in sniper_art.PALETTES:
            age = now - effect.started_at
            if (effect.kind in ("buff", "cast") and 0 <= age < .22
                    and behind_units == (effect.direction == "up")):
                foot = position_on_map(effect.pos, elevated=True)
                ox, oy = _pose_socket(sniper_art.sockets(effect.profile)[0], effect.direction, None)
                vx, vy = _EMIT_DIRECTION[effect.direction]
                painted_effects.draw_source(effect.profile, foot[0]+ox*foot[2], foot[1]+oy*foot[2],
                                            foot[2], age/.22, angle=atan2(vy,vx))
            continue
        age = now - (effect.started_at + effect.visual_delay)
        if effect.profile == "20-ash-reaper" and effect.kind == "hit" and effect.source_pos is not None:
            if behind_units == (effect.direction == "up") and 0 <= age < .14:
                sx, sy, size = position_on_map(effect.source_pos, elevated=True)
                draw_skill_origin_art(sx, sy, size, "ash-judgment", effect.direction, age / .14)
            continue
        if effect.profile in medic_art.PROFILE_SKILL:
            if behind_units != (effect.direction == "up") or not 0 <= age < .30:
                continue
            style = medic_art.PROFILE_SKILL[effect.profile]
            if effect.source_pos is None:
                if effect.skill_slot == 1 and effect.kind in ("buff", "cast"):
                    x, y, size = position_on_map(effect.pos, elevated=True)
                    ox, oy = _pose_socket(medic_art.sockets(effect.profile)[0], effect.direction, None)
                    medic_art.stamp(style, x+ox*size, y+oy*size, size, 0, 1-age/.30)
                continue
            if effect.kind in ("hit", "cast", "buff", "life-burn"):
                continue
            if effect.kind == "life-burst" or (effect.kind == "ember-heal" and effect.skill_slot == 2):
                sx, sy, size = position_on_map(effect.source_pos)
                sy += 22*size
            else:
                sx, sy, size = position_on_map(effect.source_pos, elevated=True)
                pose = None
                if effect.skill_slot == 2:
                    release = 0 if style == "unstable-plasma" else MEDIC_RELEASE / skill_cast_duration(style)
                    pose = sample_skill_pose(style, release, direction=effect.direction,
                                             hit_phase=ATTACK_HIT_FRAMES[effect.profile] / ATTACK_FRAME_COUNT)
                ox, oy = _pose_socket(medic_art.sockets(effect.profile)[2], effect.direction, pose)
                sx, sy = sx+ox*size, sy+oy*size
            if effect.target is not None and monster_position is not None:
                tx, ty, scale = monster_position(effect.target)
            else:
                tx, ty, scale = position_on_map(effect.pos, elevated=effect.on_player)
            medic_art.link(style, (sx, sy), (tx, ty+29*scale), size, age/.30, restorative=effect.on_player)
            continue
        if effect.profile in specialist_art.PROFILE_SKILL:
            if behind_units != (effect.direction == "up") or not 0 <= age < .28:
                continue
            style = specialist_art.PROFILE_SKILL[effect.profile]
            if effect.source_pos is None:
                if effect.skill_slot == 1 and effect.kind in ("buff", "cast"):
                    x, y, size = position_on_map(effect.pos, elevated=True)
                    ox, oy = _pose_socket(specialist_art.sockets(effect.profile)[0], effect.direction, None)
                    specialist_art.stamp(style, x+ox*size, y+oy*size, size*.88, age*3, 1-age/.28)
                continue
            if effect.kind == "hit" and effect.skill_slot != 2:
                swing = (effect.profile, effect.source_pos, effect.started_at)
                if swing not in melee_flashes:
                    melee_flashes.add(swing)
                    sx, sy, size = position_on_map(effect.source_pos, elevated=True)
                    ox, oy = _pose_socket(specialist_art.sockets(effect.profile)[2], effect.direction, None)
                    vx, vy = _EMIT_DIRECTION[effect.direction]
                    painted_effects.draw_source(effect.profile, sx+ox*size, sy+oy*size, size, age/.19,
                                                angle=atan2(vy,vx))
                continue
            if effect.skill_slot != 2 or effect.kind in ("cast", "buff"):
                continue
            remote = effect.kind in specialist_art.GROUND_SOURCES
            sx, sy, size = position_on_map(effect.source_pos, elevated=not remote)
            if remote:
                sy += 8*size
            else:
                placement = effect.kind == "device-placement"
                frame = 0 if placement else 2
                pose = None if placement else sample_skill_pose(
                    style, .25 / skill_cast_duration(style), direction=effect.direction,
                    hit_phase=ATTACK_HIT_FRAMES[effect.profile] / ATTACK_FRAME_COUNT)
                ox, oy = _pose_socket(specialist_art.sockets(effect.profile)[frame], effect.direction, pose)
                sx, sy = sx+ox*size, sy+oy*size
            if effect.target is not None and monster_position is not None:
                tx, ty, scale = monster_position(effect.target)
            else:
                tx, ty, scale = position_on_map(effect.pos)
            specialist_art.link(style, (sx, sy), (tx, ty+(27 if effect.target else 6)*scale), size, age/.28,
                                kind=effect.kind)
            continue
        if effect.profile in PROFILE_SKILL and effect.skill_slot == 2:
            if (not 0 <= age < .26 or effect.source_pos is None or effect.kind == "beacon-hit"
                    or behind_units != (effect.direction == "up")):
                continue
            skill_id = PROFILE_SKILL[effect.profile]
            bounce = effect.kind == "tempest-bounce"
            sx, sy, scale = position_on_map(effect.source_pos, elevated=not bounce)
            if bounce:
                if effect.source_monster is not None and monster_position is not None:
                    sx, sy, scale = monster_position(effect.source_monster)
                sy += 30 * scale
            else:
                phase = CASTER_RELEASE / CASTER_PULSE_INTERVALS[skill_id]
                # The endpoint is recorded when damage resolves. Anchor its filament to that cel.
                count = character_skill(effect.profile, 2).hit_count
                pose = sample_skill_pose(skill_id, phase / count, direction=effect.direction,
                                         hit_phase=ATTACK_HIT_FRAMES[effect.profile] / ATTACK_FRAME_COUNT)
                ox, oy = _pose_socket(SOCKETS[skill_id], effect.direction, pose)
                sx, sy = sx + ox*scale, sy + oy*scale
            target = effect.target
            if (target is not None and monster_position is not None
                    and (target.airborne or (target.hp > 0 and not target.reachedGoal))):
                tx, ty, ts = monster_position(target)
            else:
                tx, ty, ts = position_on_map(effect.pos)
            draw_spell_link(skill_id, (sx,sy), (tx,ty+30*ts), scale, age/.26, bounce=bounce)
            continue
        if effect.profile in PROFILE_SKILL and effect.skill_slot is None:
            continue  # Basics are physical projectiles and already have their own trails.
        if effect.kind in ("echo-pulse", "echo-hit", "dream-hit"):
            continue
        if effect.kind == "dream-mark":
            target = effect.target
            if target is None or target.hp <= 0 or target.reachedGoal:
                continue
            if not behind_units:
                foot = monster_position(target) if monster_position else position_on_map(target.pos)
                draw_dream_bud(*foot, age / effect.duration)
        first_cast = effect.skill_slot == 1 and effect.kind in ("buff", "cast")
        if not (first_cast or effect.source_pos is not None):
            continue
        if behind_units != (effect.direction == "up" and effect.source_pos is not None):
            continue
        if not 0 <= age < .24:
            continue
        skill = character_skill(effect.profile, effect.skill_slot) if first_cast else None
        if skill is None or skill.id not in _SOURCE_SKILLS:
            skill = character_skill(effect.profile, 2) or character_skill(effect.profile, 1)
        if skill is None or skill.id not in _SOURCE_SKILLS:
            continue
        if effect.source_pos is None:
            x, y, scale = position_on_map(effect.pos, elevated=True)
            draw_skill_origin_art(x, y, scale, skill.id, effect.direction, age / .24, attack_frame=0)
            continue
        x, y, scale = position_on_map(effect.source_pos, elevated=True)
        ox, oy, color = _cast_socket(skill.id, effect.direction, None)
        if effect.kind == "dream-mark":
            hit_phase = ATTACK_HIT_FRAMES[effect.profile] / ATTACK_FRAME_COUNT
            pose = sample_skill_pose(skill.id, age / skill_cast_duration(skill.id),
                                     direction=effect.direction, hit_phase=hit_phase)
            frame = int(ATTACK_FRAME_COUNT * pose.frame) if pose.action == "attack" else None
            points = caster_pose_sockets(DREAM_SOCKETS, frame)
            ox, oy = _pose_socket(points, effect.direction, pose)
        x, y = x + ox * scale, y + oy * scale
        target = effect.target
        pos = target.pos if target is not None and target.hp > 0 and not target.reachedGoal else effect.pos
        if target is not None and (target.airborne or effect.kind == "dream-mark") and monster_position is not None:
            end_x, end_y, end_scale = monster_position(target)
        else:
            end_x, end_y, end_scale = position_on_map(pos, elevated=effect.on_player)
        end_y += 30 * end_scale
        length = hypot(end_x - x, end_y - y)
        if length < 12:
            continue
        renderer = pico2d.open_canvas.__globals__["renderer"]
        pico2d.SDL_SetRenderDrawBlendMode(renderer, pico2d.SDL_BLENDMODE_BLEND)
        head = min(1, .08 + age / .18)
        for index in range(5):
            t = head - index * min(.12, 9 * scale / length)
            if t < 0:
                break
            px, py = x + (end_x - x) * t, y + (end_y - y) * t + 9 * scale * sin(pi * t)
            pearl = DREAM_WHITE if effect.kind == "dream-mark" and index == 0 else color
            _light_pixel(renderer, px, py, (4 if index == 0 else 2) * scale, pearl,
                         round((238 - index * 32) * (1 - age / .24)))


@lru_cache(maxsize=9)
def _sheet(name):
    return pico2d.load_image(str(_ART / f"{name}.png"))


def release_skill_vfx():
    """Release textures while their Pico2D canvas is still alive."""
    _sheet.cache_clear()
    painted_effects.release()
    release_expedition_spell_art()


def _sprite(look, x, y, scale, opacity, *, tilt=0.0, flip="", section=(0, _WIDTH), reveal=_HEIGHT):
    if opacity <= 0:
        return
    col, row = look.tile % 3, look.tile // 3
    start, width = section
    bottom = (2 - row) * _HEIGHT
    shift = (start + width / 2 - _WIDTH / 2) * scale * (-1 if "h" in flip else 1)
    vertical_shift = (reveal - _HEIGHT) * scale / 2
    cosine, sine = cos(tilt), sin(tilt)
    sheet = _sheet(look.atlas)
    sheet.opacify(min(1.0, opacity))
    try:
        sheet.clip_composite_draw(col * _WIDTH + start, bottom, width, reveal, tilt, flip,
                                  x + shift * cosine - vertical_shift * sine,
                                  y + shift * sine + vertical_shift * cosine,
                                  width * scale, reveal * scale)
    finally:
        sheet.opacify(1.0)


_RAIN_BLADE = ("...33...", "...35...", "...23...", ".1.34.1.", ".233432.", "..2352..",
               "...45...", "..3452..", "..3452..", "..3452..", "..3452..", "..3452..",
               "..3452..", "...452..", "...45...", "...45...", "....5...")
_RAIN_COLORS = ((98, 59, 45), (172, 104, 49), (227, 151, 61), (255, 207, 107), (255, 248, 201))


def _draw_sword_rain(cells, progress, tile_polygon):
    elapsed = progress * SWORD_RAIN_SECONDS
    canvas_bottom = pico2d.get_canvas_height() - 1
    for cell in cells:
        quad = tile_polygon(cell)
        if not quad:
            continue
        cx, cy = (sum(coords) / len(quad) for coords in zip(*quad))
        width = max(x for x, _ in quad) - min(x for x, _ in quad)
        size = width * .037
        for wave, impact in enumerate((SWORD_RAIN_WINDUP, SWORD_RAIN_WINDUP + SWORD_RAIN_INTERVAL)):
            age = elapsed - impact
            if -.19 <= age < .16:
                sign = 1 if (cell[0] + 2 * cell[1] + wave) % 2 else -1
                height = max(0., -age / .19) * width
                opacity = min(1., (age + .19) / .06, (.16 - age) / .13)
                draw_pixel_stamp("sword-rain", _RAIN_BLADE, _RAIN_COLORS,
                                 cx + sign * (width * .13 + height * .16), canvas_bottom - cy + 8 * size + height,
                                 size, -sign * .16, opacity)


def draw_skill_ground_art(skill_id, cells, direction, progress, *, tile_polygon):
    """Lay the painted strike over the actual hit cells without spilling across an edge."""
    if skill_id == "sword-rain":
        _draw_sword_rain(cells, progress, tile_polygon)
        return
    if skill_id in medic_art.COLORS:
        medic_art.ground(skill_id, cells, progress, tile_polygon)
        return
    if skill_id in specialist_art.MATERIALS:
        specialist_art.ground(skill_id, cells, direction, progress, tile_polygon)
        return
    if skill_id == "elegy-ward":
        # The outline persists throughout the ward; each verse writes fresh ink on its damage tick.
        skill = character_skill("30-elegy-mage", 2)
        age = progress * skill.duration % CASTER_PULSE_INTERVALS[skill.id]
        if age < .36:
            draw_spell_ground(skill.id, cells, direction, age / .36, tile_polygon)
        return
    if skill_id in ("oracle-field", "cinder-lane", "elegy-chorus"):
        draw_spell_ground(skill_id, cells, direction, progress, tile_polygon)
        return
    if skill_id == "echo-wave":
        draw_echo_footprint(cells, direction, progress, tile_polygon=tile_polygon)
        return
    if skill_id not in _GROUND_STRIKES:
        return
    axes = {"down": (0, -1), "up": (0, 1), "right": (1, 0), "left": (-1, 0)}
    dx, dy = axes[direction]
    along = [x * dx + y * dy for x, y in cells]
    across = [x * dy - y * dx for x, y in cells]
    u_min, u_span = min(along) - .5, max(along) - min(along) + 1
    v_min, v_span = min(across) - .5, max(across) - min(across) + 1
    look = _LOOKS[skill_id]
    if skill_id == "dawn-cleave":
        look = replace(look, tile=2 if progress < .33 else 3 if progress < .62 else 4)
    root_v = {2: .77, 3: .66, 4: .75}[look.tile] if skill_id == "dawn-cleave" else None
    col, row = look.tile % 3, look.tile // 3
    alpha = round(230 * (1 - progress ** 1.65))
    reveal = .43 + .57 * min(1, progress / .36)
    opposite = (1, 0, 3, 2) if dx else (3, 2, 1, 0)
    vertices, first, second = [], [], []
    for x, y in cells:
        quad = tile_polygon((x, y))
        if quad is None:
            continue
        if (x * dx + y * dy - .5 - u_min) / u_span >= reveal:
            continue
        start = len(vertices)
        for index, (point, (ox, oy)) in enumerate(zip(
                quad, ((-.5, .5), (.5, .5), (.5, -.5), (-.5, -.5)), strict=True)):
            wx, wy = x + ox, y + oy
            u = (wx * dx + wy * dy - u_min) / u_span
            v = (wx * dy - wy * dx - v_min) / v_span
            if root_v is not None:
                # Keep the base of the feather on the middle stripe across every facing.
                if 0 < v < .5:
                    v = root_v - .14
                elif .5 < v < 1:
                    v = root_v + .14
            if u > reveal:
                left, top = quad[opposite[index]]
                inset = (u - reveal) * u_span
                point = (point[0] + (left - point[0]) * inset, point[1] + (top - point[1]) * inset)
                u = reveal
            vertices.append(pico2d.SDL_Vertex(
                pico2d.SDL_FPoint(*point), pico2d.SDL_Color(255, 255, 255, alpha),
                pico2d.SDL_FPoint((col + u) / 3, (row + v) / 3),
            ))
        first.extend((start, start + 1, start + 2))
        second.extend((start, start + 2, start + 3))
    if not vertices:
        return
    renderer = pico2d.open_canvas.__globals__["renderer"]
    index_type = pico2d.SDL_RenderGeometry.argtypes[4]._type_
    vertex_data = (pico2d.SDL_Vertex * len(vertices))(*vertices)
    texture = _sheet(look.atlas).texture
    # Separate the two triangles per tile to preserve rotated UVs on SDL's software backend.
    for indices in (first, second):
        if pico2d.SDL_RenderGeometry(renderer, texture, vertex_data, len(vertices),
                                     (index_type * len(indices))(*indices), len(indices)) != 0:
            raise RuntimeError("Cannot draw the painted skill footprint")


def draw_skill_radius_art(skill_id, center, radius, progress, *, ground_position):
    if skill_id == "fixed-barrage":
        sniper_art.barrage_blast(center, radius, progress, ground_position)
    elif skill_id == "life-ember":
        medic_art.burst(center, radius, progress, ground_position)
    elif skill_id == "shadow-spread":
        specialist_art.radius_art("shadow-corrosion", center, radius, progress, ground_position)
    elif skill_id in specialist_art.MATERIALS:
        specialist_art.radius_art(skill_id, center, radius, progress, ground_position)
    elif skill_id == "dream-seed":
        draw_dream_footprint(center, radius, progress, ground_position=ground_position)
    elif skill_id == "tempest-chain":
        draw_tempest_radius(center, radius, progress, ground_position)


def _draw_directional(look, x, y, scale, direction, age, alpha, socket):
    on_side = direction in ("left", "right")
    ahead = -1 if direction in ("left", "down") else 1
    hand = ahead if on_side else (-1 if socket[0] < 0 else 1)
    shot = look.motion == "shot"
    bash = look.motion == "bash"
    heading = 0 if on_side else radians((69 if shot else 32 if bash else 38) * ahead)
    fx_x = x + (socket[0] + hand * look.travel * age * cos(heading)) * scale
    fx_y = y + (socket[1] + look.travel * age * sin(heading)) * scale
    flip = "h" if hand < 0 else ""
    lead = hand * (heading + (radians(17 * (age - .35)) if look.motion == "sweep" else 0))
    # The edge reveals along the weapon path, holds for impact, then leaves a short echo.
    section = (0, min(_WIDTH, round(91 + 240 * age)))
    if not (shot or bash) and age > .14:
        _sprite(look, fx_x - hand * 11 * scale, fx_y + 4 * scale, scale * look.size * .54,
                alpha * .30, tilt=lead - hand * .14, flip=flip)
    _sprite(look, fx_x, fx_y, scale * look.size * .68, alpha, tilt=lead, flip=flip, section=section)


def _draw_field(look, x, y, scale, direction, age, alpha):
    motion = look.motion
    size = scale * look.size
    if motion == "spires":
        rise = min(1.0, age * 5)
        _sprite(look, x, y + 24 * scale, size, alpha, reveal=round(_HEIGHT * (.45 + .55 * rise)))
    elif motion == "bolt":
        fall = min(1.0, age * 6)
        side = -1 if direction == "left" else 1
        _sprite(look, x + side * (22 + 11 * age) * scale, y + (89 - 39 * fall) * scale,
                size, alpha, flip="h" if side < 0 else "")
    elif motion == "burst":
        _sprite(look, x, y + (14 + 9 * age) * scale, size * (.75 + .42 * sqrt(age)), alpha)
    elif motion in ("bloom", "drift", "ribbons", "pull", "plates"):
        spreads = {"bloom": age, "drift": .6 * age, "ribbons": sqrt(age),
                   "pull": (1 - age) ** 2, "plates": (1 - age) ** 3}
        heights = {"bloom": 20 + 21 * age, "drift": 18 + 10 * age, "ribbons": 16 + 7 * age,
                   "pull": 30, "plates": 20 + 12 * (1 - age) ** 3}
        for side, start in ((-1, 0), (1, _WIDTH // 2)):
            _sprite(look, x + side * look.travel * spreads[motion] * scale, y + heights[motion] * scale,
                    size, alpha, tilt=side * .18 * age if motion == "ribbons" else 0,
                    section=(start, _WIDTH // 2))
    else:  # The ward's two painted seals settle without sliding to the sides.
        _sprite(look, x, y + 29 * scale, size * (.86 + .16 * min(1, age * 5)), alpha)


def _draw_thunder_strike(look, x, y, scale, direction, progress, phase, release, mastered, pose,
                         *, source_only=False, attack_frame=None):
    if phase == "attack":
        contacts = (release, release + (1 - release) * THUNDER_FOLLOW_THROUGH)
    else:
        contacts = THUNDER_COMBO_RELEASES if mastered else (THUNDER_SINGLE_RELEASE,)
    uppercut = len(contacts) == 2 and progress >= contacts[1] - .10
    age = progress - contacts[1 if uppercut else 0]
    if not -.12 < age < .26:
        return

    outward = -1 if direction == "left" else 1
    side = direction in ("left", "right")
    knuckle_x, knuckle_y, _ = _cast_socket("thunder-forms", direction, pose, attack_frame)
    heading = {"left": 0.0, "right": 0.0, "down": -.54, "up": .56}[direction]
    if uppercut:
        heading += .12
    if source_only:
        draw_skill_origin_art(x, y, scale, "thunder-forms", direction, age / .26,
                              socket=(knuckle_x, knuckle_y))
        return
    flip = "h" if outward < 0 else ""
    charge = age < 0
    tiles = (2, 4, 7) if uppercut else (1, 3, 6)
    tile = 0 if charge else tiles[0] if age < .079 else tiles[1] if age < .17 else tiles[2]
    recoil = max(0, age)
    fx_x = x + (knuckle_x + (0 if charge else outward * 5 * cos(heading))) * scale
    fx_y = y + (knuckle_y + (0 if charge else 5 * sin(heading))) * scale
    size = (.28 if charge else .39 + recoil * .16) * (1 if side else .91)
    alpha = .43 * (1 + age / .12) if charge else (1 - recoil / .26) ** .84
    _sprite(replace(look, tile=tile), fx_x, fx_y, size * scale, alpha, tilt=outward * heading, flip=flip)


def _draw_dawn_wing(look, x, y, scale, direction, progress, release, pose, attack_frame):
    age = progress - release
    if not -.24 <= age < 0:
        return

    half_open = age >= -.11
    tile, size, opacity = (1, .43, .63) if half_open else (0, .34, .43)

    blade_x, blade_y, _ = _cast_socket("dawn-cleave", direction, pose, attack_frame)
    aim = {"left": .10, "right": .10, "down": -.42, "up": .38}[direction]
    sign = -1 if blade_x < 0 else 1
    root_x, root_y = (-51, -25) if half_open else (-41, -14)
    along, lift = -size * root_x, -size * root_y
    travel_x = blade_x + sign * (along * cos(aim) - lift * sin(aim))
    travel_y = blade_y + along * sin(aim) + lift * cos(aim)
    _sprite(replace(look, tile=tile), x + travel_x * scale, y + travel_y * scale,
            size * scale, opacity, tilt=sign * aim, flip="h" if sign < 0 else "")


def _draw_sword_dance(look, x, y, scale, direction, progress, phase, contact, pose, attack_frame,
                      *, source_only=False):
    first, second = SWORD_DANCE_CAST_RELEASES if phase == "cast" else (
        contact, contact + (1 - contact) * SWORD_DANCE_FOLLOW_THROUGH,
    )
    returning = progress >= second - .045
    age = progress - (second if returning else first)
    if not -.045 <= age < .19:
        return

    frame = 12 if attack_frame is None and returning else 10 if attack_frame is None else attack_frame
    hilt_x, hilt_y = _weapon_socket("sword-dance", direction, pose, frame, 0)
    blade_x, blade_y = _weapon_socket("sword-dance", direction, pose, frame, 1)
    if source_only:
        draw_skill_origin_art(x, y, scale, "sword-dance", direction, age / .18, socket=(blade_x, blade_y))
        return

    sign = -1 if blade_x < hilt_x else 1
    heading = atan2(blade_y - hilt_y, abs(blade_x - hilt_x))
    flip = "h" if sign < 0 else ""
    if age < 0:
        tile, size, opacity, tip = 8, .49, .45 * (1 + age / .045), (0, 0)
        angle = sign * heading
    elif age < (.08 if returning else .095):
        tile, size, tip = (1, .81, (34, 6)) if returning else (0, .84, (35, -34))
        opacity = 1 - age * 3
        angle = sign * max(-.65, min(.65, heading + (0 if returning else .58)))
    else:
        tile, size, tip = 2, .79, (4, 0)
        opacity = .65 * (1 - age / .19)
        angle = sign * heading
        blade_x += sign * (5 + 43 * age)
    t_x, t_y = tip[0] * sign * size, tip[1] * size
    center_x = blade_x - t_x * cos(angle) + t_y * sin(angle)
    center_y = blade_y - t_x * sin(angle) - t_y * cos(angle)
    _sprite(replace(look, tile=tile), x + center_x * scale, y + center_y * scale,
            size * scale, opacity, tilt=angle, flip=flip)


def _draw_shield_pressure(look, x, y, scale, direction, progress, pose, attack_frame):
    age = (progress - SHIELD_BASH_RELEASE) / .28
    if not 0 <= age < 1:
        return
    shield_x, shield_y, _ = _cast_socket("shield-bash", direction, pose, attack_frame)
    aim = {"left": 0.0, "right": 0.0, "down": -.63, "up": .49}[direction]
    sign = {"left": -1, "right": 1}.get(direction, -1 if shield_x < 0 else 1)
    shock = age < .37
    distance = 8 + 31 * age
    _sprite(replace(look, tile=4 if shock else 5),
            x + (shield_x + sign * distance * cos(aim)) * scale,
            y + (shield_y + distance * sin(aim)) * scale,
            scale * (.73 if shock else .84), (1 - age) ** 1.3,
            tilt=sign * aim, flip="h" if sign < 0 else "")


def draw_skill_contact_art(skill_id, x, y, scale, direction, progress, *, variant="impact", compact=False):
    """Paint a hit or healing pulse at its actual recipient."""
    if skill_id == "sword-rain":
        if 0 <= progress < .46:
            age = progress / .46
            for sign in (-1, 1):
                draw_pixel_stamp("sword-rain", _RAIN_BLADE, _RAIN_COLORS,
                                 x + sign * (4 + age * 6) * scale, y + (26 + age * 5) * scale,
                                 .85 * scale, sign * (.25 + .4 * age), 1 - age)
        return
    if skill_id in medic_art.COLORS:
        medic_art.contact(skill_id, x, y, scale, progress, small=compact, cleansed=variant=="medic-cleanse")
        return
    if skill_id in specialist_art.MATERIALS:
        specialist_art.contact(skill_id, x, y, scale, progress, small=compact)
        return
    if skill_id in SPELL_COLORS:
        draw_spell_contact(skill_id, x, y, scale, progress)
        return
    if skill_id in ("echo-wave", "dream-seed"):
        draw_caster_contact(skill_id, x, y, scale, progress, bloom=variant == "bloom")
        return
    look = _CONTACTS.get(skill_id)
    if look is None:
        return
    left = direction == "left"
    angle = .06 if direction == "up" else -.08 if direction == "down" else 0.0
    opacity = (1 - progress) ** 1.45
    if variant == "area":
        # Separate fragments travel across the ground, leaving a view of the squad.
        radius = (85 - 64 * progress if skill_id == "gravity-pull" else 24 + 52 * progress) * scale
        for side in (-1, 1):
            _sprite(look, x + side * radius, y + (9 + 10 * progress) * scale,
                    scale * (.68 if skill_id == "gravity-pull" else .55), opacity * .72,
                    flip="h" if side < 0 else "", tilt=side * .29)
        return
    if variant == "heal":
        if skill_id == "ash-judgment":
            look = _SELF_HEAL
        base, lift = {"field-aid": (21, 12), "regeneration-potion": (22, 20)}.get(skill_id, (27, 24))
        _sprite(look, x, y + (base + lift * progress) * scale, scale * (.81 + .12 * progress), opacity)
        return
    if variant == "shatter":
        for side, start in ((-1, 0), (1, _WIDTH // 2)):
            _sprite(look, x + side * 14 * sqrt(progress) * scale, y + (29 + 13 * progress) * scale,
                    scale * .75, opacity, tilt=-side * .37 * progress, section=(start, _WIDTH // 2))
        return
    if skill_id == "thunder-forms":
        uppercut = variant == "uppercut"
        tile = 8 if uppercut else 5
        _sprite(replace(look, tile=tile), x, y + (37 if uppercut else 28) * scale,
                (.52 if uppercut else .46) * scale, opacity, flip="h" if left else "")
        return
    size, height = {
        "thunder-reprisal": (.97, 51), "frozen-prison": (1.02, 21), "sun-wheel": (.91, 24),
        "ember-burst": (.83, 23), "flame-twilight": (.83, 29),
        "bastion-stance": (.96, 12), "sword-dance": (.77, 27), "shield-bash": (.75, 25),
    }.get(skill_id, (.79, 29))
    if compact:
        size *= .62
    _sprite(look, x, y + height * scale, scale * size * (.87 + .21 * sqrt(progress)),
            opacity, tilt=angle, flip="h" if left else "")
    if skill_id == "white-storm" and progress > .08:
        _sprite(look, x + (-1 if left else 1) * 12 * progress * scale, y + (height + 5) * scale,
                scale * size * .84, opacity * .28, tilt=-angle, flip="h" if left else "")


def draw_skill_aura_art(skill_id, x, y, scale, now, *, radius=None, stacks=0, windup=0.0, limit=None):
    """Paint a quiet status loop while leaving the body, feet, and UI readable."""
    charge_only = skill_id in ("dawn-charge", "thunder-forms-charge")
    if charge_only:
        skill_id = "dawn-cleave" if skill_id == "dawn-charge" else "thunder-forms"
    look = _AURA_ART.get(skill_id, _CONTACTS[skill_id])
    pulse = .5 + .5 * cos(now * 4.8)
    if radius is not None:
        rx, ry = radius
        for index in range(6):
            theta = index * pi / 3 + now * .34
            _sprite(_RUNE_FIELD_SPARK, x + rx * cos(theta), y + 8 * scale + ry * sin(theta),
                    .27 * scale, .29 + .17 * pulse, tilt=.55 * sin(theta))
    if not charge_only:
        if skill_id == "regeneration-potion":
            age = now % 1.2 / 1.2
            _sprite(look, x, y + (15 + 24 * age) * scale, scale * .67, .70 * sin(pi * age))
        elif look.motion == "ward":
            _sprite(look, x, y + 23 * scale, scale * .91, .32 + .12 * pulse)
            if skill_id == "rune-ward":
                _sprite(_RUNE_CINDERS, x, y + (24 + 14 * pulse) * scale, .53 * scale, .38 * pulse)
        else:
            for side in (-1, 1):
                age = (now * .78 + .25 * side) % 1
                opacity = (.37 + .28 * windup) * sin(pi * age)
                _sprite(look, x + side * (27 + 9 * age) * scale, y + (12 + 29 * age) * scale,
                        scale * .31, opacity, flip="h" if side < 0 else "")
    if limit and (stacks or skill_id == "thunder-reprisal"):
        for index in range(limit):
            width = (index - (limit - 1) / 2) * 9 * scale
            _sprite(look, x + width, y + (85 + (index % 2) * 2) * scale, .126 * scale,
                    .89 if index < stacks else .23, flip="h" if index % 2 else "")


def draw_skill_two_motion(x, y, scale, direction, skill_id, progress, *, phase="cast",
                          release=None, alternate=False, behind=False, pose=None, attack_frame=None,
                          source_only=False):
    """Draw the overlay at the foot anchor in the appropriate depth pass."""
    if skill_id in sniper_art.PROFILES:
        return  # The physical projectile, orbit or device is drawn once from combat state.
    if skill_id == "sword-rain":
        if phase == "cast" and (behind if direction == "up" else source_only):
            elapsed = progress * SWORD_RAIN_SECONDS
            beat = SWORD_RAIN_WINDUP if elapsed < SWORD_RAIN_WINDUP + .11 else SWORD_RAIN_WINDUP + SWORD_RAIN_INTERVAL
            draw_skill_origin_art(x, y, scale, skill_id, direction, (elapsed - beat + .16) / .27,
                                  pose=pose, attack_frame=attack_frame)
        return
    if skill_id in medic_art.COLORS:
        if phase in ("cast", "attack") and (behind if direction == "up" else source_only):
            profile = medic_art.SKILL_PROFILE[skill_id]
            points = caster_pose_sockets(medic_art.sockets(profile), attack_frame)
            ox, oy = _pose_socket(points, direction, pose)
            lift = sin(pi*max(0,min(1,progress)))
            medic_art.stamp(skill_id, x+ox*scale, y+oy*scale, scale*(.67+.52*lift), 0, .33+.62*lift)
        return
    if skill_id in specialist_art.MATERIALS:
        if phase in ("cast", "attack") and (behind if direction == "up" else source_only):
            profile = specialist_art.SKILL_PROFILE[skill_id]
            points = caster_pose_sockets(specialist_art.sockets(profile), attack_frame)
            ox, oy = _pose_socket(points, direction, pose)
            specialist_art.stamp(skill_id, x+ox*scale, y+oy*scale, scale*.85, progress*.8,
                                 sin(pi*min(1,max(0,progress))))
        return
    if skill_id in SPELL_COLORS:
        if phase == "cast" and (behind if direction == "up" else source_only):
            cycle = caster_cast_phase(skill_id, progress)
            points = caster_pose_sockets(SOCKET_POSES[skill_id], attack_frame)
            ox, oy = _pose_socket(points, direction, pose)
            draw_spell_socket(skill_id, x + ox*scale, y + oy*scale, scale, cycle)
        return
    if skill_id == "echo-wave":
        if phase == "cast" and (behind if direction == "up" else source_only):
            points = caster_pose_sockets(ECHO_SOCKETS, attack_frame)
            ox, oy = _pose_socket(points, direction, pose)
            cycle = echo_cast_phase(progress)
            if cycle >= ECHO_CAST_RELEASE:
                draw_echo_socket(x + ox * scale, y + oy * scale, scale, direction,
                                 (cycle - ECHO_CAST_RELEASE) / (1 - ECHO_CAST_RELEASE))
            elif cycle >= .24:
                draw_skill_origin_art(x, y, scale, skill_id, direction, .80, socket=(ox, oy))
        return
    if skill_id == "dream-seed":
        if source_only and phase == "cast":
            points = caster_pose_sockets(DREAM_SOCKETS, attack_frame)
            socket = _pose_socket(points, direction, pose)
            draw_skill_origin_art(x, y, scale, skill_id, direction, progress / .55, socket=socket)
        return
    look = _LOOKS.get(skill_id)
    if look is None or phase == "stance" or not 0 <= progress < 1:
        return
    if skill_id in ("split-arrows", "weak-point"):
        return  # The actual, individually aimed projectiles already leave their own wakes.
    if look.motion == "sword":
        if behind or source_only:
            contact = release if release is not None else 10 / 16
            _draw_sword_dance(look, x, y, scale, direction, progress, phase, contact, pose, attack_frame,
                              source_only=source_only)
        return
    if look.motion == "shield":
        if source_only:
            draw_skill_origin_art(x, y, scale, skill_id, direction,
                                  (progress - SHIELD_BASH_RELEASE) / .28, pose=pose, attack_frame=attack_frame)
        elif behind == (direction == "up"):
            _draw_shield_pressure(look, x, y, scale, direction, progress, pose, attack_frame)
        return
    if look.motion in ("wing", "punch"):
        if not source_only and behind != (direction == "up"):
            return
        contact = release if release is not None else 7 / 16
        if look.motion == "wing":
            trigger = contact if phase == "attack" else DAWN_CAST_RELEASE
            if source_only:
                draw_skill_origin_art(x, y, scale, skill_id, direction, (progress - trigger) / .28,
                                      pose=pose, attack_frame=attack_frame)
            else:
                _draw_dawn_wing(look, x, y, scale, direction, progress, trigger, pose, attack_frame)
        else:
            _draw_thunder_strike(look, x, y, scale, direction, progress, phase, contact, alternate, pose,
                                 source_only=source_only, attack_frame=attack_frame)
        return

    trigger = (release if release is not None else .45) if phase == "attack" else (
        0.0 if skill_id in _IMMEDIATE_CASTS else .42
    )
    if source_only:
        interval = .62 if skill_id == "white-storm" else .38
        draw_skill_origin_art(x, y, scale, skill_id, direction, (progress - trigger) / interval,
                              pose=pose, attack_frame=attack_frame)
        return
    if skill_id == "ash-judgment":
        return  # The source pass paints the discharge on the barrel.
    field = look.motion not in ("sweep", "shot", "bash")
    if behind != (field or direction == "up"):
        return
    ox, oy, _ = _cast_socket(skill_id, direction, pose, attack_frame)
    if progress < trigger:
        charge = max(0.0, 1 - (trigger - progress) / .12)
        if charge:
            _sprite(look, x + ox * scale, y + oy * scale, scale * (.23 + charge * .12),
                    charge * .44, flip="h" if direction == "left" else "")
        return

    age = (progress - trigger) / (1 - trigger)
    alpha = (1 - age ** 1.8) ** 1.75
    if skill_id in _LOCAL_RELEASES:
        _sprite(look, x + ox * scale, y + oy * scale, scale * .38, alpha * .62,
                flip="h" if direction == "left" else "")
        return
    if field:
        if skill_id in _IMMEDIATE_CASTS or skill_id == "thunder-reprisal":
            _sprite(look, x + ox * scale, y + (oy + 12 * age) * scale, scale * .44, alpha * .84,
                    flip="h" if direction == "left" else "")
            return
        _draw_field(look, x, y, scale, direction, age, alpha)
    else:
        _draw_directional(look, x, y, scale, direction, age, alpha, (ox, oy))


def draw_skill_projectile_art(skill_id, x, y, scale, angle, progress):
    """Keep one painted projectile moving with each resolved target."""
    look = _FLIGHT.get(skill_id)
    if look is None:
        return False
    fan = skill_id == "split-arrows"
    size = scale * (.51 if fan else .56) * (.86 + .14 * min(1, progress * 5))
    tip = (43 if fan else 46) * size
    _sprite(look, x - tip * cos(angle), y - tip * sin(angle), size, 1, tilt=angle)
    return True
