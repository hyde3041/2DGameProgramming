"""Choose the companions who join the player at the start of a run."""

from pico2d import get_canvas_height, get_canvas_width

from character import ANTI_AIR_PROFILES
from formation_ui import BRASS, CLASS_COLORS, EDGE, INK, MUTED, SLATE, TEAL
from ui_drawing import draw_centered_text, draw_ui_rect, rect_contains
from user import STARTER_COUNT


BACK_RECT = (28, 28, 90, 36)
CONFIRM_RECT = (590, 520, 182, 46)
BACKGROUND = (16, 27, 39)
PANEL = (24, 39, 53)


def _card_rect(index):
    return 28 + index % 4 * 189, 119 + index // 4 * 188, 177, 176


def _selection_slot(selected, member):
    return next((index for index, picked in enumerate(selected, 1) if picked is member), None)


def starter_action_at(user, x, y):
    selected = user.starter_selection
    if rect_contains(BACK_RECT, x, y):
        return "back", None
    if len(selected) == STARTER_COUNT and rect_contains(CONFIRM_RECT, x, y):
        return "confirm", None
    for index, member in enumerate(user.starter_candidates):
        if rect_contains(_card_rect(index), x, y):
            if len(selected) < STARTER_COUNT or _selection_slot(selected, member) is not None:
                return "toggle", member
            break
    return None, None


def _fill(rect, color):
    draw_ui_rect(rect, (*color, 255))


def _panel(rect, fill, border):
    _fill(rect, fill)
    draw_ui_rect(rect, (*border, 255), filled=False)


def _draw_card(index, member, portrait, definition, label_font, small_font, selected, mouse):
    slot = _selection_slot(selected, member)
    rect = _card_rect(index)
    left, top, width, height = rect
    center = left + width // 2
    available = slot is not None or len(selected) < STARTER_COUNT
    hovered = available and rect_contains(rect, *mouse)
    accent = TEAL if slot is not None else BRASS if hovered else EDGE
    fill = (34, 59, 64) if slot is not None else SLATE if available else PANEL
    class_label = definition["class"]
    class_color = CLASS_COLORS.get(class_label, MUTED)

    _panel(rect, fill, accent)
    _fill((left + 1, top + 1, width - 2, 2), accent)
    _fill((left + 5, top + 6, width - 10, 116), BACKGROUND)
    _fill((left + 1, top + 122, width - 2, 1), accent)
    if portrait is not None:
        portrait.draw(center, get_canvas_height() - top - 65, 116, 116)
    draw_centered_text(label_font, definition["name"], center, top + height - 36, INK)
    draw_centered_text(small_font, class_label, center, top + height - 15, class_color)
    if slot is not None:
        _fill((left + width - 30, top + 12, 19, 19), TEAL)
        draw_centered_text(small_font, str(slot), left + width - 21, top + 21, BACKGROUND)


def draw_starter_selection(user, portraits, definitions, fonts, *, mouse):
    title_font, label_font = fonts[:2]
    small_font = fonts[2] if len(fonts) > 2 else label_font
    width, height = get_canvas_width(), get_canvas_height()
    selected = user.starter_selection
    count = len(selected)

    _fill((0, 0, width, height), BACKGROUND)
    _fill((0, 0, width, 102), PANEL)
    _fill((28, 101, width - 56, 1), EDGE)
    _fill((width // 2 - 16, 100, 32, 3), BRASS)
    back_hover = rect_contains(BACK_RECT, *mouse)
    _panel(BACK_RECT, SLATE, BRASS if back_hover else EDGE)
    draw_centered_text(label_font, "뒤로", 73, 46, BRASS if back_hover else MUTED)
    draw_centered_text(title_font, "시작 동료 선택", width // 2, 39, INK)
    draw_centered_text(label_font, f"함께 출발할 동료 {STARTER_COUNT}명을 선택하세요.", width // 2, 72, MUTED)

    hovered_member = None
    for index, member in enumerate(user.starter_candidates):
        definition = definitions[member.profile.split("-", 1)[1]]
        _draw_card(index, member, portraits.get(member.profile), definition, label_font, small_font, selected, mouse)
        if rect_contains(_card_rect(index), *mouse):
            hovered_member = member

    _fill((28, 506, 744, 1), EDGE)
    if hovered_member is None:
        draw_centered_text(small_font, "저지와 대공을 함께 편성하면 첫 전투가 쉬워져요.", 350, 543, MUTED)
    else:
        member = hovered_member
        stats = (f"체력 {member.maxHp}  ·  공격 {member.damage}  ·  초당 {member.attackSpeed:g}회"
                 f"  ·  배치 {member.cost}")
        roles = []
        if member.canStop and 1 in member.allowedTiles:
            roles.append(f"저지 {member.canStop}")
        if member.profile in ANTI_AIR_PROFILES:
            roles.append("대공")
        if member.basicHeal:
            roles.append(f"기본 회복 {member.basicHeal}")
        draw_centered_text(small_font, stats, 350, 533, INK)
        draw_centered_text(small_font, "  ·  ".join(roles), 350, 553, TEAL)

    draw_centered_text(label_font, f"선택 {count} / {STARTER_COUNT}", 70, 531, INK)
    for index in range(STARTER_COUNT):
        occupied = index < count
        _panel((28 + index * 30, 549, 24, 9), TEAL if occupied else PANEL, TEAL if occupied else EDGE)

    ready = count == STARTER_COUNT
    confirm_hover = ready and rect_contains(CONFIRM_RECT, *mouse)
    button_fill = (115, 84, 47) if confirm_hover else (83, 63, 41) if ready else PANEL
    _panel(CONFIRM_RECT, button_fill, BRASS if ready else EDGE)
    draw_centered_text(label_font, "탐험 시작", 681, 543, INK if ready else MUTED)
