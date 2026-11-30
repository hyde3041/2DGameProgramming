"""Select a single companion with a class recruitment ticket."""

from pico2d import get_canvas_height, get_canvas_width

from character import ANTI_AIR_PROFILES, PURE_MEDICS
from character_skills import character_skill
from formation_ui import BRASS, CLASS_COLORS, EDGE, INK, MUTED, RED, TEAL
from medic_combat import MULTI_HEALERS
from recruitment import recruitment_price
from ui_drawing import draw_centered_text, draw_ui_rect, rect_contains, text_width


RECRUITMENT_BACK_RECT = (24, 25, 82, 36)
RECRUITMENT_CONFIRM_RECT = (514, 518, 251, 43)
_CANDIDATES = (24, 102, 458, 475)
_DETAIL = (494, 102, 282, 475)
_BACKGROUND = (17, 28, 39)
_PANEL = (24, 39, 53)
_CARD = (33, 50, 65)
_HIGHLIGHTED = (47, 70, 82)
_SELECTED = (43, 64, 70)


def recruitment_candidate_rect(index, count=8):
    columns = 5 if count > 8 else 4
    stride = (_CANDIDATES[2] - 14) // columns
    return 34 + index % columns * stride, 142 + index // columns * 173, stride - 6, 155


def recruitment_action_at(x, y, count):
    if rect_contains(RECRUITMENT_BACK_RECT, x, y):
        return "back"
    if rect_contains(RECRUITMENT_CONFIRM_RECT, x, y):
        return "confirm"
    return next((index for index in range(count) if rect_contains(recruitment_candidate_rect(index, count), x, y)), None)


def _box(rect, fill, border=EDGE):
    draw_ui_rect(rect, (*fill, 255))
    draw_ui_rect(rect, (*border, 255), filled=False)


def _label(font, text, x, y, color):
    font.draw(x, get_canvas_height() - 1 - y, text, color)


def _fit(font, text, width):
    if text_width(font, text) <= width:
        return text
    while text and text_width(font, text + "…") > width:
        text = text[:-1]
    return text + "…"


def _lines(font, text, width):
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}" if line else word
        if line and text_width(font, trial) > width:
            lines.append(line)
            line = word
        else:
            line = trial
    return (*lines, line)


def _portrait(portraits, member, x, y, size, *, opacity=1.0):
    image = portraits.get(member.profile)
    if image is None:
        return
    image.opacify(opacity)
    image.draw(x, get_canvas_height() - 1 - y, size, size)
    image.opacify(1.0)


def _button(rect, label, font, mouse, *, enabled=True, primary=False):
    x, y, width, height = rect
    hover = enabled and rect_contains(rect, *mouse)
    color = BRASS if enabled else EDGE
    if primary and enabled:
        fill = (123, 95, 54) if hover else (86, 66, 43)
    else:
        fill = _HIGHLIGHTED if hover else _CARD if enabled else _BACKGROUND
    _box(rect, fill, color)
    draw_centered_text(font, label, x + width // 2, y + height // 2, INK if enabled else MUTED)


def _card(user, rect, member, definition, portraits, font, selected, mouse, accent):
    left, top, width, _ = rect
    center = left + width // 2
    owned = user.owns_champion(member)
    cost = recruitment_price(member, owned=owned)
    available = user.can_acquire_champion(member, cost)
    complete = owned and member.star_level >= 2
    hover = rect_contains(rect, *mouse)
    color = BRASS if selected else accent if hover else EDGE
    fill = _SELECTED if selected else _HIGHLIGHTED if hover else _CARD
    _box(rect, fill, color)
    draw_ui_rect((left + 1, top + 1, width - 2, 2), (*color, 255))
    draw_ui_rect((left + 5, top + 7, width - 10, 98), (*_BACKGROUND, 255))
    _portrait(portraits, member, center, top + 56, min(94, width - 12), opacity=1.0 if available else .68)

    cost_badge = (left + width - 62, top + 8, 54, 20)
    _box(cost_badge, (20, 29, 40), EDGE)
    if complete:
        cost_label, cost_ink = "완료", MUTED
    elif cost == 0:
        cost_label, cost_ink = "무료", TEAL
    else:
        cost_label, cost_ink = f"희망 {cost}", TEAL if available else RED
    draw_centered_text(font, cost_label, left + width - 35, top + 18, cost_ink)
    draw_centered_text(font, _fit(font, definition["name"], width - 10), center, top + 123, INK)
    progress = "각성 완료" if complete else "각성 가능" if owned else "신규 영입"
    draw_centered_text(font, progress, center, top + 141, accent if owned else MUTED)


def _skill_row(member, slot, definition, icons, fonts, y):
    label_font, small_font = fonts
    spec = character_skill(member.profile, slot)
    if spec is None:
        return

    _box((506, y, 258, 89), (31, 47, 62))
    icons = icons.get(member.profile, ()) if icons else ()
    if slot <= len(icons) and icons[slot - 1] is not None:
        icons[slot - 1].draw(531, get_canvas_height() - 1 - (y + 19), 26, 26)
    else:
        draw_centered_text(label_font, str(slot), 531, y + 19, BRASS)
    detail = definition["skills"][slot - 1]
    color = TEAL if slot == 1 or member.star_level >= 2 else BRASS
    availability = f"MP {spec.mp_cost}" if slot == 1 or member.star_level >= 2 else "각성 후 해금"
    availability_left = min(704, 756 - text_width(small_font, availability))
    _label(small_font, _fit(small_font, detail["name"], availability_left - 566), 554, y + 16, INK)
    _label(small_font, availability, availability_left, y + 16, color)
    for index, line in enumerate(_lines(small_font, spec.detail, 237)[:4]):
        _label(small_font, _fit(small_font, line, 237), 516, y + 40 + index * 13, MUTED)


def _detail(user, member, definition, portraits, fonts, skill_icons, mouse, accent):
    _, label_font, small_font = fonts
    owned = user.owns_champion(member)
    cost = recruitment_price(member, owned=owned)
    complete = owned and member.star_level >= 2
    available = user.can_acquire_champion(member, cost)
    _box((506, 117, 104, 104), _BACKGROUND)
    _portrait(portraits, member, 558, 169, 100)
    _label(label_font, _fit(label_font, definition["name"], 150), 620, 135, INK)
    _label(small_font, f"{definition['class']}  ·  배치 {user.deployment_cost(member)}", 620, 161, accent)
    progress = "각성 완료" if complete else "각성 가능" if owned else "신규 영입"
    _label(small_font, progress, 620, 186, TEAL if owned else MUTED)
    if owned and not complete:
        discount = recruitment_price(member) - cost
        if discount:
            _label(small_font, f"희망 {discount} 할인", 620, 205, TEAL)

    _box((506, 232, 258, 32), _CARD)
    combat_power = f"회복 {member.basicHeal}" if member.basicHeal else f"공격 {member.attack_power:g}"
    stats = f"체력 {member.maxHp}  ·  {combat_power}  ·  저지 {member.canStop}"
    draw_centered_text(small_font, stats, 635, 248, INK)
    if member.profile == "44-reed-flame":
        _label(small_font, "공중 공격 · 피해의 절반만큼 아군 회복", 510, 279, TEAL)
    elif member.profile in PURE_MEDICS:
        targets = "최대 3명" if member.profile in MULTI_HEALERS else "1명"
        _label(small_font, f"기본 행동 · 부상자 {targets} 회복", 510, 279, TEAL)
    elif member.profile in ANTI_AIR_PROFILES:
        _label(small_font, "공중 적 공격 가능", 510, 279, TEAL)

    _skill_row(member, 1, definition, skill_icons, (label_font, small_font), 291)
    _skill_row(member, 2, definition, skill_icons, (label_font, small_font), 385)
    if complete:
        summary = "이미 각성한 동료입니다"
    elif user.hope < cost:
        summary = f"희망 {cost - user.hope} 부족"
    elif owned:
        summary = "각성하면 두 번째 스킬 해금" if character_skill(member.profile, 2) else "보유 동료를 각성합니다"
    else:
        summary = "영입하면 보유 동료에 합류"
    summary_color = RED if user.hope < cost and not complete else MUTED
    draw_centered_text(small_font, summary, 639, 491, summary_color)
    action = "각성" if owned else "영입"
    label = f"무료 {action}" if cost == 0 else f"{action} · 희망 {cost}"
    if complete:
        label = "각성 완료"
    _button(RECRUITMENT_CONFIRM_RECT, label, label_font, mouse, enabled=available, primary=True)


def draw_recruitment(user, role, candidates, selected, portraits, definitions, fonts, *, mouse, skill_icons=None):
    title_font, label_font, small_font = fonts
    width, height = get_canvas_width(), get_canvas_height()
    accent = CLASS_COLORS.get(role, TEAL)
    draw_ui_rect((0, 0, width, height), (*_BACKGROUND, 255))
    draw_ui_rect((0, 0, width, 83), (*_PANEL, 255))
    draw_ui_rect((24, 81, 752, 1), (*EDGE, 255))
    draw_ui_rect((24, 81, 167, 2), (*accent, 255))
    _button(RECRUITMENT_BACK_RECT, "‹ 뒤로", label_font, mouse)
    _label(title_font, f"{role} 모집권", 124, 42, INK)
    _box((630, 25, 146, 36), (32, 60, 58), TEAL)
    draw_centered_text(label_font, f"보유 희망 {user.hope}", 703, 43, TEAL)
    _box(_CANDIDATES, _PANEL)
    _box(_DETAIL, _PANEL)
    _label(label_font, "모집 후보", 34, 122, INK)
    _label(small_font, f"{len(candidates)}명", 432, 122, MUTED)
    for index, member in enumerate(candidates):
        definition = definitions[member.profile.split("-", 1)[1]]
        rect = recruitment_candidate_rect(index, len(candidates))
        _card(user, rect, member, definition, portraits, small_font, index == selected, mouse, accent)
    _label(small_font, "모집권 1장으로 한 명 영입 또는 각성", 34, 550, accent)

    if selected is None or not 0 <= selected < len(candidates):
        hint = "목록에서 동료를 선택하세요" if candidates else "모집 가능한 동료가 없습니다"
        draw_centered_text(label_font, hint, 635, 304, MUTED)
        _button(RECRUITMENT_CONFIRM_RECT, "모집", label_font, mouse, enabled=False, primary=True)
    else:
        member = candidates[selected]
        _detail(user, member, definitions[member.profile.split("-", 1)[1]], portraits, fonts, skill_icons, mouse,
                accent)
