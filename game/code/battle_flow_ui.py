"""Battle controls, incoming enemy cues, and victory presentation."""

from dataclasses import dataclass
from math import ceil, cos, tau

import pico2d

import map as dungeon
from boss_phases import CASTLE_OVERLORD
from monster import SPLIT_BLOOM
from ui_drawing import draw_centered_text, draw_ui_rect, rect_contains


VICTORY_SECONDS = .70
THREAT_LEAD_SECONDS = 3.5
_GROUP_SECONDS = 1.2
_CONTROL_RECTS = {"pause": (636, 54, 90, 28), "speed": (732, 54, 48, 28)}
_THREAT_RECT = (572, 88, 208, 26)
_ARMOR_PROFILES = frozenset(profile for profile, stats in dungeon.CASTLE_MONSTER_STATS.items()
                           if stats.get("hit_armor"))
_BOSS_PROFILES = frozenset((*dungeon.CAVE_BOSS_HP, *dungeon.FOREST_BOSS_HP, CASTLE_OVERLORD))
_THREATS = {
    "boss": ("보스", (251, 151, 131)),
    "air": ("공중 적", (150, 222, 245)),
    "armor": ("방어막 적", (220, 190, 247)),
    "split": ("분열 적", (168, 222, 166)),
    "elite": ("정예전 적", (245, 196, 123)),
}


@dataclass(frozen=True)
class ThreatCue:
    at: float
    kind: str
    entrance: tuple[int, int]
    count: int


def _threat_kind(profile):
    if profile in _BOSS_PROFILES:
        return "boss"
    if profile in dungeon.AIRBORNE_STATS:
        return "air"
    if profile in _ARMOR_PROFILES:
        return "armor"
    if profile == SPLIT_BLOOM:
        return "split"
    return None


def next_threat(pending_monsters, now, *, elite=False):
    """Pick the next significant spawn and group close arrivals from the same gate."""
    upcoming = []
    latest = now + THREAT_LEAD_SECONDS
    for at, profile, _, lane in pending_monsters:
        if at > latest + _GROUP_SECONDS:
            break
        if at < now or not lane:
            continue
        kind = _threat_kind(profile)
        if kind is not None or elite:
            upcoming.append((at, kind or "elite", tuple(lane[0])))
    if not upcoming:
        return None

    priority = tuple(_THREATS)
    at, kind, entrance = min(upcoming, key=lambda entry: (entry[0], priority.index(entry[1])))
    if at > latest:
        return None
    count = sum(other_kind == kind and gate == entrance and other_at <= at + _GROUP_SECONDS
                for other_at, other_kind, gate in upcoming)
    return ThreatCue(at, kind, entrance, count)


def battle_flow_action_at(x, y):
    for action, rect in _CONTROL_RECTS.items():
        if rect_contains(rect, x, y):
            return action
    return None


def draw_battle_controls(font, mouse, *, paused, speed):
    hovered = battle_flow_action_at(*mouse)
    for action, label in (("pause", "재개" if paused else "일시정지"), ("speed", f"{speed:g}×")):
        left, top, width, height = _CONTROL_RECTS[action]
        active = paused if action == "pause" else speed == 2
        emphasis = active or hovered == action
        ink = (246, 218, 167) if emphasis else (188, 207, 218)
        fill = (68, 52, 35, 246) if emphasis else (23, 36, 51, 246)
        draw_ui_rect(_CONTROL_RECTS[action], (15, 22, 30, 255))
        draw_ui_rect((left + 2, top + 2, width - 4, height - 4), fill)
        draw_ui_rect((left + 2, top + 2, width - 4, height - 4), (*ink, 198), filled=False)
        draw_centered_text(font, label, left + width // 2, top + height // 2, ink)


def _draw_entrance(cell, now, color):
    x, y, width, height = cell["surface_rect"]
    left, top, right, bottom = (round(x - 3), round(y - 3), round(x + width + 3), round(y + height + 3))
    pulse = round(204 + 48 * cos(now * tau * 2.25))
    length = 9
    for corner_x, dx in ((left, 1), (right, -1)):
        for corner_y, dy in ((top, 1), (bottom, -1)):
            horizontal = (corner_x if dx > 0 else corner_x - length, corner_y - 1, length + 1, 3)
            vertical = (corner_x - 1, corner_y if dy > 0 else corner_y - length, 3, length + 1)
            draw_ui_rect(horizontal, (*color, pulse))
            draw_ui_rect(vertical, (*color, pulse))


def draw_next_threat(font, pending_monsters, now, *, cells, elite=False):
    cue = next_threat(pending_monsters, now, elite=elite)
    if cue is None:
        return

    label, color = _THREATS[cue.kind]
    if cue.entrance in cells:
        _draw_entrance(cells[cue.entrance], now, color)
    left, top, width, height = _THREAT_RECT
    draw_ui_rect(_THREAT_RECT, (22, 29, 40, 241))
    draw_ui_rect(_THREAT_RECT, (*color, 201), filled=False)
    draw_ui_rect((left + 3, top + 4, 3, height - 8), (*color, 238))
    seconds = max(1, ceil(cue.at - now))
    draw_centered_text(font, f"{label} {cue.count}마리 · {seconds}초", left + width // 2,
                       top + height // 2, color)


def _victory_plate(renderer, left, top, width, height, opacity):
    points = ((left + 16, top), (left + width, top), (left + width, top + height - 16),
              (left + width - 16, top + height), (left, top + height), (left, top + 16))
    fill = pico2d.SDL_Color(20, 32, 47, round(247 * opacity))
    vertices = (pico2d.SDL_Vertex * 6)(*(
        pico2d.SDL_Vertex(pico2d.SDL_FPoint(*point), fill, pico2d.SDL_FPoint(0, 0)) for point in points
    ))
    index_type = pico2d.SDL_RenderGeometry.argtypes[4]._type_
    indices = (index_type * 12)(0, 1, 2, 0, 2, 3, 0, 3, 4, 0, 4, 5)
    pico2d.SDL_RenderGeometry(renderer, None, vertices, len(vertices), indices, len(indices))
    outline = (pico2d.SDL_Point * 7)(*(pico2d.SDL_Point(*point) for point in (*points, points[0])))
    pico2d.SDL_SetRenderDrawColor(renderer, 241, 202, 126, round(239 * opacity))
    pico2d.SDL_RenderDrawLines(renderer, outline, len(outline))


def draw_victory(renderer, title_font, label_font, elapsed, defense_points, defense_capacity):
    """Hold the battlefield briefly and display the surviving defense points."""
    if not 0 <= elapsed < VICTORY_SECONDS:
        return
    width, height = pico2d.get_canvas_width(), pico2d.get_canvas_height()
    appearance = min(1.0, elapsed / .13, (VICTORY_SECONDS - elapsed) / .12)
    opacity = 1 - (1 - appearance) ** 2
    plate_width, plate_height = 470, 104
    left = (width - plate_width) // 2 + round(34 * (1 - min(1.0, elapsed / .13)) ** 2)
    top = (height - plate_height) // 2
    draw_ui_rect((0, 0, width, height), (7, 12, 22, round(103 * opacity)))
    _victory_plate(renderer, left, top, plate_width, plate_height, opacity)
    if opacity >= .45:
        center = left + plate_width // 2
        draw_centered_text(title_font, "거점 방어 성공", center, top + 36, (254, 231, 179))
        draw_centered_text(label_font, f"남은 방어 포인트 {defense_points}/{defense_capacity}",
                           center, top + 75, (193, 220, 227))
