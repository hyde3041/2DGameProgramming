"""Controls and roster display for the standalone combat lab."""

import pico2d

from character import PURE_MEDICS
from character_skills import character_skill
from ui_drawing import draw_centered_text, draw_ui_rect, rect_contains, text_width


LAB_ENTRY_RECT = (626, 26, 150, 42)
LAB_EXIT_RECT = (650, 14, 130, 34)
LAB_ARENA_RECT = (250, 72, 530, 386)
LAB_TILE_SIZE = (57, 42)

PAGE_SIZE = 9
ROSTER_RECT = (20, 72, 216, 512)
ROSTER_PREV_RECT = (32, 537, 34, 31)
ROSTER_NEXT_RECT = (190, 537, 34, 31)

FACING_LABELS = {"down": "정면", "up": "후면", "left": "왼쪽", "right": "오른쪽"}
FACING_RECTS = {facing: (304 + index * 60, 478, 56, 30)
                for index, facing in enumerate(FACING_LABELS)}
STAR_RECTS = {1: (551, 478, 39, 30), 2: (594, 478, 39, 30)}
STAR_LABELS = {1: "기본", 2: "각성"}
TARGET_RECTS = {count: (680 + (count - 1) * 29, 478, 25, 30) for count in (1, 2, 3)}
SPEED_RECTS = {0: (618, 91, 47, 27), .5: (669, 91, 47, 27), 1: (720, 91, 47, 27)}
SPEED_LABELS = {0: "정지", .5: "0.5배", 1: "1배"}
ACTION_RECTS = {
    "basic": (262, 517, 89, 35),
    "skill1": (356, 517, 75, 35),
    "skill2": (436, 517, 75, 35),
    "repeat": (516, 517, 74, 35),
    "enemy_attack": (595, 517, 90, 35),
    "reset": (690, 517, 78, 35),
}
ACTION_LABELS = {
    "basic": "기본 공격", "skill1": "스킬 1", "skill2": "스킬 2",
    "repeat": "반복", "enemy_attack": "적 공격", "reset": "초기화",
}
FACING_KEYS = {pico2d.SDLK_DOWN: "down", pico2d.SDLK_UP: "up",
               pico2d.SDLK_LEFT: "left", pico2d.SDLK_RIGHT: "right"}

BACKGROUND = (17, 25, 35)
PANEL = (24, 37, 50)
CONTROL = (32, 49, 63)
EDGE = (66, 86, 104)
INK = (239, 239, 224)
MUTED = (171, 188, 203)
TEAL = (143, 223, 203)
GOLD = (239, 199, 119)
RED = (248, 174, 161)
CLASS_COLORS = {"디펜더": GOLD, "가드": (233, 170, 136), "원거리": (155, 195, 238),
                "마법사": (186, 179, 255), "힐러": TEAL, "특수": (221, 177, 222)}


def roster_row_rect(index):
    return 32, 111 + index * 46, 192, 42


def lab_cell_center(pos):
    left, top, width, height = LAB_ARENA_RECT
    tile_width, tile_height = LAB_TILE_SIZE
    return (left + width / 2 + (pos[0] - 3) * tile_width,
            top + height - 23 - (pos[1] + .5) * tile_height)


def lab_cell_at(x, y):
    center_x, center_y = lab_cell_center((0, 0))
    width, height = LAB_TILE_SIZE
    return int((x - center_x + width / 2) // width), int((center_y - y + height / 2) // height)


def _fill(rect, color):
    draw_ui_rect(rect, (*color, 255))


def _outline(rect, color):
    draw_ui_rect(rect, (*color, 255), filled=False)


def _label(font, text, left, top, color):
    font.draw(left, pico2d.get_canvas_height() - 1 - top, text, color)


def _clip_text(font, text, width):
    if text_width(font, text) <= width:
        return text
    while text and text_width(font, text + "…") > width:
        text = text[:-1]
    return text.rstrip() + "…"


def _button(rect, label, font, mouse, *, accent=TEAL, enabled=True, active=False):
    left, top, width, height = rect
    hovered = enabled and rect_contains(rect, *mouse)
    fill = (48, 74, 81) if hovered else (34, 67, 72) if active else CONTROL if enabled else PANEL
    _fill(rect, fill)
    _outline(rect, accent if active or hovered else EDGE)
    if active:
        _fill((left + 1, top + height - 3, width - 2, 2), accent)
    draw_centered_text(font, label, left + width // 2, top + height // 2,
                       accent if enabled else MUTED)


def draw_lab_entry(font, mouse):
    _button(LAB_ENTRY_RECT, "전투 실험실  F2", font, mouse, active=True)


def _character_definition(definitions, profile):
    return definitions[profile.split("-", 1)[1]]


def _meter(font, label, value, capacity, left, top, color):
    _label(font, f"{label}  {value:g}/{capacity:g}", left, top, INK)
    width = 117
    _fill((left, top + 9, width, 3), CONTROL)
    fraction = max(0, min(1, value / capacity)) if capacity else 0
    if fraction:
        _fill((left, top + 9, max(1, round(width * fraction)), 3), color)


class CombatLabScreen:
    def __init__(self):
        self.page = 0

    def _page_count(self, lab):
        return max(1, (len(lab.roster) + PAGE_SIZE - 1) // PAGE_SIZE)

    def _page_profiles(self, lab):
        start = self.page * PAGE_SIZE
        return lab.roster[start:start + PAGE_SIZE]

    def scroll(self, lab, delta):
        if delta:
            step = -1 if delta > 0 else 1
            self.page = min(self._page_count(lab) - 1, max(0, self.page + step))

    def key(self, lab, key):
        if key == pico2d.SDLK_ESCAPE:
            if lab.cancel_device():
                return
            return "exit"
        if key in FACING_KEYS:
            lab.set_direction(FACING_KEYS[key])
        elif key == pico2d.SDLK_SPACE:
            lab.basic_attack()
        elif key == pico2d.SDLK_1:
            lab.cast_skill(1)
        elif key == pico2d.SDLK_2:
            lab.cast_skill(2)
        elif key == pico2d.SDLK_r:
            lab.reset()
        elif key == pico2d.SDLK_p:
            lab.set_speed(0 if lab.speed else 1)

    def click(self, lab, x, y):
        if rect_contains(LAB_EXIT_RECT, x, y):
            return "exit"
        if lab.device_slot is not None and rect_contains(LAB_ARENA_RECT, x, y) and y > 128:
            lab.cast_skill(lab.device_slot, target_cell=lab_cell_at(x, y))
            return
        if rect_contains(ROSTER_PREV_RECT, x, y):
            self.scroll(lab, 1)
            return
        if rect_contains(ROSTER_NEXT_RECT, x, y):
            self.scroll(lab, -1)
            return
        for index, profile in enumerate(self._page_profiles(lab)):
            if rect_contains(roster_row_rect(index), x, y):
                lab.select(profile)
                return
        for rectangles, handler in ((FACING_RECTS, lab.set_direction), (STAR_RECTS, lab.set_stars),
                                    (TARGET_RECTS, lab.set_target_count), (SPEED_RECTS, lab.set_speed)):
            for setting, rect in rectangles.items():
                if rect_contains(rect, x, y):
                    handler(setting)
                    return
        actions = {
            "basic": lab.basic_attack, "skill1": lambda: lab.cast_skill(1),
            "skill2": lambda: lab.cast_skill(2), "repeat": lab.toggle_auto,
            "enemy_attack": lab.receive_hit, "reset": lab.reset,
        }
        for action, rect in ACTION_RECTS.items():
            if rect_contains(rect, x, y):
                actions[action]()
                return

    def _draw_roster(self, lab, portraits, definitions, label_font, small_font, mouse):
        _fill(ROSTER_RECT, PANEL)
        _outline(ROSTER_RECT, EDGE)
        _label(label_font, "캐릭터", 34, 92, INK)
        _label(small_font, f"{len(lab.roster)}명", 178, 92, MUTED)
        for index, profile in enumerate(self._page_profiles(lab)):
            rect = roster_row_rect(index)
            left, top, width, height = rect
            selected = profile == lab.player.profile
            hovered = rect_contains(rect, *mouse)
            _fill(rect, (32, 67, 71) if selected else (43, 60, 73) if hovered else CONTROL)
            _outline(rect, TEAL if selected else EDGE)
            definition = _character_definition(definitions, profile)
            class_name = definition["class"]
            accent = CLASS_COLORS.get(class_name, MUTED)
            _fill((left + 3, top + 4, 3, height - 8), accent)
            if portrait := portraits.get(profile):
                portrait.draw(left + 26, pico2d.get_canvas_height() - 1 - top - height // 2, 34, 34)
            name = _clip_text(label_font, definition["name"], width - 54)
            _label(label_font, name, left + 48, top + 13, INK)
            _label(small_font, class_name, left + 48, top + 30, accent)
        count = self._page_count(lab)
        _button(ROSTER_PREV_RECT, "‹", label_font, mouse, enabled=self.page > 0)
        _button(ROSTER_NEXT_RECT, "›", label_font, mouse, enabled=self.page + 1 < count)
        draw_centered_text(small_font, f"{self.page + 1} / {count}", 128, 552, MUTED)

    def _draw_unit_details(self, lab, definition, label_font, small_font, mouse):
        draw_ui_rect((262, 82, 506, 46), (20, 32, 44, 237))
        player = lab.player
        _label(label_font, definition["name"], 272, 95, INK)
        _label(small_font, f"{FACING_LABELS[player.direction]} · {STAR_LABELS[player.star_level]}", 272, 114, TEAL)
        _meter(small_font, "HP", player.hp, player.maxHp, 438, 91, TEAL)
        _meter(small_font, "MP", round(player.mp), player.maxMp, 438, 113, (134, 186, 247))
        for speed, rect in SPEED_RECTS.items():
            _button(rect, SPEED_LABELS[speed], small_font, mouse, active=lab.speed == speed)

    def _draw_actions(self, lab, definition, label_font, small_font, mouse):
        _fill((250, 469, 530, 115), PANEL)
        _outline((250, 469, 530, 115), EDGE)
        _label(small_font, "방향", 265, 493, MUTED)
        healing = lab.player.profile in PURE_MEDICS
        _label(small_font, "아군" if healing else "표적", 644, 493, MUTED)
        for facing, rect in FACING_RECTS.items():
            _button(rect, FACING_LABELS[facing], small_font, mouse, active=lab.player.direction == facing)
        for stars, rect in STAR_RECTS.items():
            _button(rect, STAR_LABELS[stars], small_font, mouse, active=lab.player.star_level == stars, accent=GOLD)
        for count, rect in TARGET_RECTS.items():
            _button(rect, str(count), small_font, mouse, active=lab.target_count == count)

        basic_label = "기본 치유" if healing else ACTION_LABELS["basic"]
        hint = f"Space {basic_label} · 1/2 스킬 (MP 자동 충전) · 방향키 회전"
        for action, rect in ACTION_RECTS.items():
            slot = {"skill1": 1, "skill2": 2}.get(action)
            enabled = slot is None or lab.player.is_skill_unlocked(slot)
            accent = RED if action == "enemy_attack" else GOLD if action == "basic" else TEAL
            label = basic_label if action == "basic" else ACTION_LABELS[action]
            _button(rect, label, label_font, mouse, accent=accent, enabled=enabled,
                    active=action == "repeat" and lab.auto_attack)
            if slot is not None and rect_contains(rect, *mouse):
                spec = character_skill(lab.player.profile, slot)
                if spec is None:
                    hint = f"스킬 {slot} 미설정"
                elif not enabled:
                    hint = "각성 후 스킬 2 해금"
                else:
                    name = definition["skills"][slot - 1]["name"]
                    hint = f"{name} · {spec.detail}"
        _label(small_font, _clip_text(small_font, lab.status, 506), 262, 561, TEAL)
        _label(small_font, _clip_text(small_font, hint, 506), 262, 575, MUTED)

    def draw(self, lab, portraits, definitions, fonts, *, mouse, draw_arena):
        title_font, label_font, small_font = fonts
        _fill((0, 0, pico2d.get_canvas_width(), pico2d.get_canvas_height()), BACKGROUND)
        _fill((0, 0, pico2d.get_canvas_width(), 61), PANEL)
        _fill((0, 60, pico2d.get_canvas_width(), 1), EDGE)
        _fill((20, 59, 168, 2), TEAL)
        _label(title_font, "전투 실험실", 20, 32, INK)
        _button(LAB_EXIT_RECT, "나가기  Esc", label_font, mouse)

        _fill(LAB_ARENA_RECT, (29, 41, 49))
        draw_arena()
        _outline(LAB_ARENA_RECT, EDGE)
        self._draw_roster(lab, portraits, definitions, label_font, small_font, mouse)
        definition = _character_definition(definitions, lab.player.profile)
        self._draw_unit_details(lab, definition, label_font, small_font, mouse)
        self._draw_actions(lab, definition, label_font, small_font, mouse)
