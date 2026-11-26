"""Edit the party using horizontal companion cards and a roster of portraits."""

from pico2d import get_canvas_height, get_canvas_width

from ui_drawing import draw_centered_text, draw_ui_rect, rect_contains, text_width
from user import FORMATION_SIZE


ROUTE_FORMATION_RECT = (630, 26, 146, 42)
BACK_RECT = (24, 22, 42, 36)
QUICK_FILL_RECT = (518, 22, 146, 36)
CLEAR_RECT = (676, 22, 100, 36)
SAVE_RECT = (610, 539, 166, 40)
PREV_RECT = (514, 469, 34, 23)
NEXT_RECT = (728, 469, 34, 23)
ROSTER_PAGE_SIZE = 9

INK = (240, 234, 217)
MUTED = (161, 181, 198)
BRASS = (227, 190, 121)
TEAL = (137, 208, 191)
RED = (233, 154, 144)
EDGE = (74, 99, 117)
SLATE = (29, 46, 60)
CLASS_COLORS = {"디펜더": (231, 188, 116), "가드": (211, 156, 121), "원거리": (139, 183, 221),
                "마법사": (154, 173, 233), "힐러": TEAL, "특수": (188, 164, 214)}


def slot_rect(index):
    return 24 + index % 2 * 234, 126 + index // 2 * 94, 222, 82


def remove_rect(index):
    left, top, width, _ = slot_rect(index)
    return left + width - 28, top + 7, 22, 22


def roster_rect(index):
    return 514 + index % 3 * 84, 139 + index // 3 * 107, 80, 100


def _block(rect, color):
    draw_ui_rect(rect, (*color, 255))


def _card_shell(rect, fill, edge):
    left, top, width, height = rect
    _block((left + 3, top, width - 6, height), edge)
    _block((left, top + 3, width, height - 6), edge)
    _block((left + 4, top + 1, width - 8, height - 2), fill)
    _block((left + 1, top + 4, width - 2, height - 8), fill)


def _button(rect, text, font, mouse, *, accent=BRASS, enabled=True, primary=False):
    left, top, width, height = rect
    hovering = enabled and rect_contains(rect, *mouse)
    fill = (65, 57, 40) if hovering else SLATE
    if primary and enabled:
        fill = (130, 100, 58) if hovering else (96, 73, 44)
    _card_shell(rect, fill, accent if enabled else EDGE)
    draw_centered_text(font, text, left + width // 2, top + height // 2,
                       INK if primary and enabled else accent if enabled else MUTED)


def _label(font, text, left, top, color):
    font.draw(left, get_canvas_height() - 1 - top, text, color)


def _picture(image, center_x, center_y, size, *, opacity=1.0):
    image.opacify(opacity)
    image.draw(center_x, get_canvas_height() - 1 - center_y, size, size)
    image.opacify(1.0)


def _portrait_details(character, definitions):
    return definitions[character.profile.split("-", 1)[1]]


def _skill(icon, x, y, unlocked):
    _block((x, y, 30, 30), (19, 30, 42))
    if icon is not None:
        _picture(icon, x + 15, y + 15, 28, opacity=1.0 if unlocked else .32)
    draw_ui_rect((x, y, 30, 30), (*(BRASS if unlocked else EDGE), 255), filled=False)
    if icon is None:
        _block((x + 11, y + 14, 8, 2), EDGE)
    elif not unlocked:
        _block((x + 11, y + 11, 8, 7), INK)
        _block((x + 13, y + 8, 4, 4), INK)
        _block((x + 14, y + 9, 2, 3), (26, 38, 51))
        _block((x + 14, y + 13, 2, 3), (26, 38, 51))


def _draw_slot(index, character, portraits, skill_icons, definitions, label_font, small_font, mouse, *, selected):
    rect = slot_rect(index)
    left, top, width, height = rect
    hovered = rect_contains(rect, *mouse)
    _card_shell((left, top + 3, width, height), (13, 24, 34), (13, 24, 34))
    if character is None:
        _card_shell(rect, (27, 44, 55), TEAL if selected else BRASS if hovered else EDGE)
        _block((left + 72, top + 40, 11, 1), MUTED)
        _block((left + 77, top + 35, 1, 11), MUTED)
        _label(label_font, "빈 슬롯", left + 92, top + 41, MUTED)
        return

    definition = _portrait_details(character, definitions)
    class_label = definition["class"]
    accent = CLASS_COLORS.get(class_label, MUTED)
    _card_shell(rect, (39, 57, 71), TEAL if selected else BRASS if hovered else EDGE)
    _block((left + 7, top + 6, 71, 70), (21, 35, 47))
    _picture(portraits[character.profile], left + 42, top + 41, 70)
    _block((left + 7, top + 6, 2, 70), accent)
    _card_shell((left + 10, top + 57, 47, 18), (22, 29, 39), accent)
    draw_centered_text(small_font, f"배치 {character.cost}", left + 33, top + 66, INK)
    _label(label_font, definition["name"], left + 86, top + 21, INK)
    _label(small_font, class_label, left + 86, top + 45, accent)
    _label(small_font, f"{character.star_level}성", left + 86, top + 64,
           BRASS if character.star_level > 1 else MUTED)
    icons = skill_icons[character.profile]
    for slot in (1, 2):
        icon = icons[slot - 1] if slot <= len(icons) else None
        _skill(icon, left + 137 + (slot - 1) * 38, top + 39, character.is_skill_unlocked(slot))
    close = remove_rect(index)
    _button(close, "×", small_font, mouse, accent=RED if rect_contains(close, *mouse) else MUTED)


def _draw_roster(index, portrait, definition, small_font, mouse, *, assigned):
    rect = roster_rect(index)
    left, top, width, _ = rect
    hovered = rect_contains(rect, *mouse)
    _card_shell(rect, SLATE, BRASS if hovered else TEAL if assigned else EDGE)
    name = definition["name"]
    parts = name.rsplit(" ", 1) if text_width(small_font, name) > width - 10 else [name]
    split_name = len(parts) == 2
    _picture(portrait, left + width // 2, top + 36, 66)
    if assigned:
        _block((left + 53, top + 6, 21, 16), (25, 56, 59))
        for x, y in ((59, 14), (61, 16), (63, 14), (65, 12), (67, 10)):
            _block((left + x, top + y, 2, 2), TEAL)
    first_top = top + (77 if split_name else 85)
    for line, label in enumerate(parts):
        draw_centered_text(small_font, label, left + width // 2, first_top + line * 14, INK)


def draw_route_formation_button(user, font, mouse):
    _button(ROUTE_FORMATION_RECT, f"편성  {len(user.battle_party)}/{FORMATION_SIZE}", font, mouse, primary=True)


class FormationScreen:
    def __init__(self):
        self.selected_slot = None
        self.page = 0
        self.notice = ""

    def _roster_page_count(self, user):
        return max(1, (len(user.character) + ROSTER_PAGE_SIZE - 1) // ROSTER_PAGE_SIZE)

    def _roster_page(self, user):
        start = self.page * ROSTER_PAGE_SIZE
        return user.character[start:start + ROSTER_PAGE_SIZE]

    def confirm(self, user):
        if not user.close_formation(save=True):
            self.notice = "동료를 한 명 이상 편성하세요"

    def _choose_character(self, user, character):
        slots = user.formation_slots
        if self.selected_slot is not None:
            user.set_formation_slot(self.selected_slot, character)
            self.selected_slot = None
        elif character in slots:
            self.selected_slot = slots.index(character)
        elif None in slots:
            user.set_formation_slot(slots.index(None), character)
        else:
            self.notice = "교체할 슬롯을 먼저 선택하세요"

    def click(self, user, x, y):
        self.notice = ""
        if rect_contains(BACK_RECT, x, y):
            user.close_formation()
            return
        if rect_contains(SAVE_RECT, x, y):
            self.confirm(user)
            return
        if rect_contains(QUICK_FILL_RECT, x, y):
            user.quick_fill_formation()
            self.selected_slot = None
            return
        if rect_contains(CLEAR_RECT, x, y):
            user.clear_formation()
            self.selected_slot = None
            return
        if rect_contains(PREV_RECT, x, y) and self.page > 0:
            self.page -= 1
            return
        if rect_contains(NEXT_RECT, x, y) and self.page + 1 < self._roster_page_count(user):
            self.page += 1
            return
        for index, character in enumerate(user.formation_slots):
            if character is not None and rect_contains(remove_rect(index), x, y):
                user.set_formation_slot(index, None)
                self.selected_slot = index
                return
            if rect_contains(slot_rect(index), x, y):
                self.selected_slot = None if self.selected_slot == index else index
                return
        for index, character in enumerate(self._roster_page(user)):
            if rect_contains(roster_rect(index), x, y):
                self._choose_character(user, character)
                return

    def draw(self, user, portraits, skill_icons, definitions, fonts, *, mouse):
        title_font, label_font, small_font = fonts
        width, height = get_canvas_width(), get_canvas_height()
        _block((0, 0, width, height), (22, 35, 47))
        _block((0, 0, width, 79), (17, 27, 39))
        _block((0, 78, width, 1), EDGE)
        _block((24, 77, 151, 2), BRASS)
        _label(title_font, "전투 편성", 84, 41, INK)
        slots = user.formation_slots
        count = sum(character is not None for character in slots)
        _button(BACK_RECT, "‹", title_font, mouse, accent=MUTED)
        _button(QUICK_FILL_RECT, "빠른 편성", label_font, mouse, accent=TEAL,
                enabled=count < min(FORMATION_SIZE, len(user.character)))
        _button(CLEAR_RECT, "비우기", label_font, mouse, accent=RED, enabled=count > 0)
        _label(label_font, "편성 인원", 24, 103, INK)
        _card_shell((110, 91, 65, 24), (46, 44, 41), (119, 99, 72))
        draw_centered_text(label_font, f"{count} / {FORMATION_SIZE}", 142, 103, BRASS)
        _card_shell((500, 87, 276, 415), (26, 41, 54), EDGE)
        _label(label_font, f"보유 동료  {len(user.character)}", 514, 109, INK)
        _block((514, 126, 248, 1), EDGE)
        for index, character in enumerate(slots):
            _draw_slot(index, character, portraits, skill_icons, definitions, label_font, small_font, mouse,
                       selected=index == self.selected_slot)
        for index, character in enumerate(self._roster_page(user)):
            _draw_roster(index, portraits[character.profile], _portrait_details(character, definitions),
                         small_font, mouse, assigned=character in slots)
        pages = self._roster_page_count(user)
        if pages > 1:
            _button(PREV_RECT, "‹", label_font, mouse, enabled=self.page > 0)
            _button(NEXT_RECT, "›", label_font, mouse, enabled=self.page + 1 < pages)
            draw_centered_text(small_font, f"{self.page + 1} / {pages}", 638, 481, MUTED)

        _block((0, 520, width, height - 520), (16, 26, 38))
        _block((0, 520, width, 1), EDGE)
        hint = "슬롯을 선택한 뒤 오른쪽 동료를 누르면 교체해요"
        if self.selected_slot is not None:
            hint = "선택한 슬롯에 넣을 동료를 고르세요"
        elif count < FORMATION_SIZE:
            hint = "오른쪽에서 동료를 눌러 빈 슬롯에 추가하세요"
        _label(label_font, self.notice or hint, 24, 558, RED if self.notice else MUTED)
        _button(SAVE_RECT, "편성 완료", label_font, mouse, primary=True, enabled=count > 0)
