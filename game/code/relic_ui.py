"""Relic offers, the relic shop, and expedition inventory."""

from pico2d import get_canvas_height, get_canvas_width

from formation_ui import BRASS, EDGE, INK, MUTED, RED, SLATE, TEAL
from relics import RELICS
from ui_drawing import draw_centered_text, draw_pixel_glyph, draw_room_art, draw_ui_rect, rect_contains, text_width
from user import SHOP_XP_AMOUNT, SHOP_XP_PRICE


RELIC_SHOP_BACK_RECT = (24, 544, 123, 36)
RELIC_SHOP_XP_RECT = (594, 544, 182, 36)
RELIC_SHOP_BUY_RECT = (601, 471, 157, 35)
_SHOP_SHELF = (330, 107, 446, 242)
_SHOP_PORTRAIT = (24, 82, 286, 438)
_SHOP_DETAIL = (330, 361, 446, 159)
_SHOP_INK = (17, 27, 35)
_SHOP_LINE = (61, 79, 83)
_SHOP_GOLD = (230, 187, 114)
_SHOP_IVORY = (244, 235, 213)
_GOLD_MARK = ("..###..", ".#...#.", "#..#..#", "#.###.#", "#..#..#", ".#...#.", "..###..")
BACK_RECT = (64, 497, 115, 38)
REROLL_RECT = (566, 497, 170, 38)
PREVIOUS_RECT = (548, 497, 56, 38)
NEXT_RECT = (680, 497, 56, 38)
INVENTORY_PAGE_SIZE = 5
PANEL_RECT = (44, 70, 712, 480)
PANEL = (22, 35, 48)
RECESS = (16, 27, 40)
OFFER_WIDTH = 214
OFFER_GAP = 14
HEADINGS = {
    "reward": ("전투 유물 보상", "유물 하나를 골라 가져갑니다."),
    "treasure": ("보물 상자", "유물 하나를 골라 가져갑니다."),
    "inventory": ("보유 유물", ""),
}


def relic_page_count(owned_ids):
    return max(1, (len(owned_ids) + INVENTORY_PAGE_SIZE - 1) // INVENTORY_PAGE_SIZE)


def _offer_rect(index, count):
    group_width = count * OFFER_WIDTH + (count - 1) * OFFER_GAP
    start = PANEL_RECT[0] + (PANEL_RECT[2] - group_width) // 2
    return start + index * (OFFER_WIDTH + OFFER_GAP), 169, OFFER_WIDTH, 306


def relic_action_at(owned_ids, offers, mode, x, y, *, rerolls=0, scroll=0):
    if rect_contains(BACK_RECT, x, y):
        return "back", None
    if mode == "inventory":
        if scroll > 0 and rect_contains(PREVIOUS_RECT, x, y):
            return "page-prev", None
        if scroll + 1 < relic_page_count(owned_ids) and rect_contains(NEXT_RECT, x, y):
            return "page-next", None
    elif mode in ("reward", "treasure"):
        if offers and rerolls > 0 and rect_contains(REROLL_RECT, x, y):
            return "reroll", None
        for index, number in enumerate(offers):
            if number is not None and number not in owned_ids and rect_contains(_offer_rect(index, len(offers)), x, y):
                return "select", number
    return None, None


def relic_shop_offer_rect(index, count):
    left, top, width, height = _SHOP_SHELF
    gap = 4
    row_height = (height - gap * (count - 1)) // max(1, count)
    return left, top + index * (row_height + gap), width, row_height


def relic_shop_action_at(x, y, count):
    for rect, action in ((RELIC_SHOP_BACK_RECT, "back"), (RELIC_SHOP_XP_RECT, "xp"),
                         (RELIC_SHOP_BUY_RECT, "buy")):
        if rect_contains(rect, x, y):
            return action
    return next((index for index in range(count) if rect_contains(relic_shop_offer_rect(index, count), x, y)),
                None)


def _fill(rect, color):
    draw_ui_rect(rect, (*color, 255))


def _panel(rect, fill, edge):
    _fill(rect, fill)
    draw_ui_rect(rect, (*edge, 255), filled=False)


def _label(font, text, x, top, color):
    font.draw(x, get_canvas_height() - 1 - top, text, color)


def _button(rect, text, font, mouse, *, accent=BRASS, enabled=True):
    x, y, width, height = rect
    hovered = enabled and rect_contains(rect, *mouse)
    fill = (60, 56, 47) if hovered else SLATE
    _panel(rect, fill, accent if enabled else EDGE)
    draw_centered_text(font, text, x + width // 2, y + height // 2, accent if enabled else MUTED)


def _wrap(font, text, width):
    lines = []
    current = ""
    for word in text.replace(" → ", "에서 ").split():
        joined = f"{current} {word}" if current else word
        if current and text_width(font, joined) > width:
            lines.append(current)
            current = word
        else:
            current = joined
    if current:
        lines.append(current)
    return lines


def _draw_icon(icon, x, y, size):
    if icon is not None:
        icon.draw(x, get_canvas_height() - 1 - y, size, size)


def _draw_shop_card(rect, relic, icon, user, label_font, small_font, mouse, selected):
    x, y, width, height = rect
    cy = y + height // 2
    if relic is None:
        _fill(rect, (22, 33, 39))
        _fill((x + 14, cy, 24, 1), _SHOP_LINE)
        _label(small_font, "판매 완료", x + 54, cy, MUTED)
        return
    hovered = rect_contains(rect, *mouse)
    _fill(rect, (44, 61, 59) if selected else (35, 52, 58) if hovered else (25, 39, 46))
    _fill((x, y + height - 1, width, 1), _SHOP_GOLD if selected else _SHOP_LINE)
    size = min(72, height)
    _draw_icon(icon, x + 46, cy, size)
    _label(label_font, relic.name, x + 92, cy - 9, _SHOP_IVORY)
    _label(small_font, relic.category, x + 92, cy + 13, TEAL)
    price = f"{relic.price} 골드"
    price_color = _SHOP_GOLD if user.can_buy_relic(relic.number) else RED
    price_x = x + width - 17 - text_width(label_font, price)
    draw_pixel_glyph(_GOLD_MARK, price_x - 18, cy - 6, price_color, scale=2)
    _label(label_font, price, price_x, cy, price_color)
    if selected:
        _fill((x, y, 3, height), _SHOP_GOLD)


def _draw_shop_detail(user, relic, icon, label_font, small_font, mouse, *, selected):
    x, y, width, height = _SHOP_DETAIL
    _fill(_SHOP_DETAIL, (22, 36, 42))
    _fill((x, y, width, 1), _SHOP_LINE)
    if relic is None:
        draw_centered_text(label_font, "진열된 유물이 없습니다.", x + width // 2, y + height // 2, MUTED)
        return
    _draw_icon(icon, x + 48, y + 48, 86)
    _label(label_font, relic.name, x + 99, y + 26, _SHOP_IVORY)
    for i, line in enumerate(_wrap(small_font, relic.effect, width - 116)):
        _label(small_font, line, x + 99, y + 51 + 17 * i, (196, 211, 209))
    _fill((x + 16, y + 98, width - 32, 1), _SHOP_LINE)
    balance = user.money - relic.price
    status = f"구매 후 {balance} 골드" if balance >= 0 else f"{-balance} 골드 부족"
    _label(small_font, status, x + 18, y + 127, MUTED if balance >= 0 else RED)
    bx, by, bw, bh = RELIC_SHOP_BUY_RECT
    enabled = selected and user.can_buy_relic(relic.number)
    if enabled:
        hovered = rect_contains(RELIC_SHOP_BUY_RECT, *mouse)
        _fill(RELIC_SHOP_BUY_RECT, (252, 216, 151) if hovered else _SHOP_GOLD)
        _fill((bx, by + bh - 3, bw, 3), (158, 118, 67))
        draw_centered_text(label_font, f"구매 · {relic.price} 골드", bx + bw // 2, by + bh // 2, _SHOP_INK)
    else:
        text = "골드 부족" if balance < 0 else "진열품 선택"
        _button(RELIC_SHOP_BUY_RECT, text, label_font, mouse, enabled=False)


def draw_relic_shop(user, offers, fonts, icons, *, mouse, selected=None, notice="", art=None):
    title_font, label_font = fonts[:2]
    small_font = fonts[2] if len(fonts) > 2 else label_font
    _fill((0, 0, get_canvas_width(), get_canvas_height()), _SHOP_INK)
    _label(title_font, "유물 상점", 24, 40, _SHOP_IVORY)
    balance = f"보유 {user.money} 골드"
    balance_x = 774 - text_width(label_font, balance)
    draw_pixel_glyph(_GOLD_MARK, balance_x - 24, 32, _SHOP_GOLD)
    _label(label_font, balance, balance_x, 39, _SHOP_GOLD)
    _fill((24, 68, 752, 1), _SHOP_LINE)
    _fill((24, 68, 64, 2), _SHOP_GOLD)

    px, py, pw, ph = _SHOP_PORTRAIT
    _panel(_SHOP_PORTRAIT, (25, 44, 47), (124, 104, 74))
    if art is not None:
        draw_room_art(art, (px + 1, py + 1, pw - 2, ph - 2))
    relics = tuple(RELICS[number] if number is not None and not user.has_relic(number) else None
                  for number in offers)
    selected_relic = relics[selected] if selected is not None and 0 <= selected < len(relics) else None
    draw_ui_rect((px + 1, py + ph - 59, pw - 2, 58), (12, 24, 29, 235))
    _label(label_font, "유물 감정사 셀레네", px + 14, py + ph - 40, _SHOP_GOLD)
    dialogue = "무얼 보여 드릴까요?" if any(relics) else "오늘 진열한 물건은 다 나갔군요."
    if selected_relic:
        dialogue = "자, 가까이서 보시죠." if user.can_buy_relic(selected_relic.number) else "다음에 오셔도 이 자리에 있을 겁니다."
    _label(small_font, notice or dialogue, px + 14, py + ph - 17, _SHOP_IVORY)

    _label(small_font, "진열 유물", 330, 91, _SHOP_IVORY)
    stock_label = f"{sum(relic is not None for relic in relics)}개 남음"
    _label(small_font, stock_label, 776 - text_width(small_font, stock_label), 91, MUTED)
    preview = selected_relic
    for index, relic in enumerate(relics):
        rect = relic_shop_offer_rect(index, len(relics))
        icon = icons.get(relic.number) if relic is not None else None
        _draw_shop_card(rect, relic, icon, user, label_font, small_font, mouse, index == selected)
        if selected_relic is None and rect_contains(rect, *mouse):
            preview = relic
    if preview is None:
        preview = next((relic for relic in relics if relic is not None), None)
    _draw_shop_detail(user, preview, icons.get(preview.number) if preview else None,
                      label_font, small_font, mouse, selected=selected_relic is not None)
    _fill((24, 531, 752, 1), _SHOP_LINE)
    _button(RELIC_SHOP_BACK_RECT, "약도로", label_font, mouse, accent=TEAL)
    xp_remaining = user.xp_to_next_level
    xp_cost = f"XP +{SHOP_XP_AMOUNT} · {SHOP_XP_PRICE} 골드" if xp_remaining else "최대 레벨"
    xp_status = f"레벨 {user.level} · 다음까지 XP {xp_remaining}" if xp_remaining else f"레벨 {user.level}"
    _label(small_font, xp_status, 578 - text_width(small_font, xp_status), 562, MUTED)
    _button(RELIC_SHOP_XP_RECT, xp_cost, label_font, mouse, accent=TEAL, enabled=user.can_buy_shop_xp())


def _draw_offer(rect, relic, icon, label_font, small_font, mouse, *, bought):
    x, y, width, height = rect
    center = x + width // 2
    hovered = not bought and rect_contains(rect, *mouse)
    accent = BRASS if hovered else (TEAL if bought else EDGE)
    _panel(rect, (45, 58, 65) if hovered else SLATE, accent)
    _fill((x + 10, y + 10, width - 20, 132), RECESS)
    if relic is None:
        draw_centered_text(label_font, "보유 중", center, y + 178, TEAL)
        return

    _draw_icon(icon, center, y + 75, 128)
    draw_centered_text(small_font, relic.category, center, y + 156, BRASS)
    draw_centered_text(label_font, relic.name, center, y + 181, INK)
    _fill((x + 14, y + 196, width - 28, 1), EDGE)
    for index, line in enumerate(_wrap(small_font, relic.effect, width - 24)):
        draw_centered_text(small_font, line, center, y + 215 + index * 17, INK)

    status = "보유 중" if bought else "획득"
    status_color = TEAL if bought else BRASS
    foot = (x + 16, y + height - 43, width - 32, 29)
    _panel(foot, RECESS, status_color if hovered else EDGE)
    draw_centered_text(label_font, status, center, y + height - 29, status_color)


def _draw_inventory(catalog, owned_ids, icons, label_font, small_font, mouse, scroll):
    total_pages = relic_page_count(owned_ids)
    page = max(0, min(scroll, total_pages - 1))
    first = page * INVENTORY_PAGE_SIZE
    if not owned_ids:
        draw_centered_text(label_font, "아직 획득한 유물이 없습니다.", 400, 300, MUTED)
        return

    for index, number in enumerate(owned_ids[first:first + INVENTORY_PAGE_SIZE]):
        relic = catalog[number]
        top = 164 + index * 62
        _panel((64, top, 672, 56), SLATE, EDGE)
        _fill((70, top + 5, 47, 46), RECESS)
        _draw_icon(icons.get(number), 94, top + 28, 44)
        _label(label_font, relic.name, 132, top + 19, INK)
        _label(small_font, relic.category, 132, top + 39, BRASS)
        lines = _wrap(small_font, relic.effect, 371)
        start = top + 28 - (len(lines) - 1) * 8
        for line_index, line in enumerate(lines):
            _label(small_font, line, 346, start + line_index * 16, INK)

    if total_pages > 1:
        _button(PREVIOUS_RECT, "이전", small_font, mouse, accent=TEAL, enabled=page > 0)
        _button(NEXT_RECT, "다음", small_font, mouse, accent=TEAL, enabled=page + 1 < total_pages)
        draw_centered_text(small_font, f"{page + 1} / {total_pages}", 642, 516, MUTED)


def draw_relic_screen(catalog, owned_ids, offers, mode, fonts, icons, *, rerolls=0, mouse=(0, 0),
                      scroll=0, notice=""):
    title_font, label_font = fonts[:2]
    small_font = fonts[2] if len(fonts) > 2 else label_font
    width, height = get_canvas_width(), get_canvas_height()
    owned_ids = tuple(owned_ids)
    title, subtitle = HEADINGS[mode]

    draw_ui_rect((0, 0, width, height), (8, 15, 24, 185))
    _fill((49, 76, 712, 480), (11, 19, 31))
    _panel(PANEL_RECT, PANEL, EDGE)
    _fill((44, 70, 712, 3), BRASS)
    _label(title_font, title, 65, 108, INK)
    if subtitle:
        _label(label_font, subtitle, 67, 142, MUTED)
    _fill((64, 151, 672, 1), EDGE)
    _panel((576, 90, 160, 36), RECESS, EDGE)
    draw_centered_text(label_font, f"{len(owned_ids)}개 보유", 656, 108, BRASS)
    _button(BACK_RECT, "돌아가기", label_font, mouse)

    if mode == "inventory":
        _draw_inventory(catalog, owned_ids, icons, label_font, small_font, mouse, scroll)
    else:
        for index, number in enumerate(offers):
            relic = catalog[number] if number is not None else None
            _draw_offer(_offer_rect(index, len(offers)), relic, icons.get(number), label_font,
                        small_font, mouse, bought=number in owned_ids)
        if not offers:
            draw_centered_text(label_font, "획득할 유물이 없습니다.", 400, 306, MUTED)
        if offers and rerolls > 0:
            _button(REROLL_RECT, f"후보 바꾸기 {rerolls}회", label_font, mouse, accent=TEAL)
    if notice:
        draw_centered_text(small_font, notice, 378, 517, INK)
