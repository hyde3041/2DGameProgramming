"""Choose which active coin to give up and which unused coin to carry."""

from fortune_ui import coin_effect_lines, coin_polarity, draw_fortune_coin
from ui_drawing import draw_centered_text, draw_pixel_glyph, draw_ui_rect, rect_contains, text_width


_LANES = (("out", 32), ("in", 410))
_ROW_Y = (127, 249, 371)
_CARD_SIZE = (358, 114)
_CONFIRM = (562, 523, 206, 49)
_BG = (16, 23, 30)
_PANEL = (27, 37, 46)
_SEL = (38, 50, 58)
_BORDER = (57, 72, 83)
_INK = (244, 235, 217)
_MUTED = (165, 181, 190)
_GIVE = (216, 174, 129)
_TAKE = (149, 217, 196)
_ARROW = ("....#..", ".....#.", "#######", ".....#.", "....#..")


def exchange_action_at(x, y):
    for side, left in _LANES:
        for index, top in enumerate(_ROW_Y):
            if rect_contains((left, top, *_CARD_SIZE), x, y):
                return side, index
    return ("confirm", None) if rect_contains(_CONFIRM, x, y) else (None, None)


def _label(font, text, x, y, color):
    font.draw(x, 599 - y, text, color)


def _exchange_card(coin, left, top, key, selected, hovered, side_color, fonts):
    _, label, small = fonts
    width, height = _CARD_SIZE
    rect = left, top, width, height
    draw_ui_rect(rect, (*(_SEL if selected or hovered else _PANEL), 255))
    draw_ui_rect(rect, (*(side_color if selected or hovered else _BORDER), 255), filled=False)
    if selected:
        draw_ui_rect((left, top, 4, height), (*side_color, 255))
    draw_fortune_coin(coin.symbol, left + 38, top + 30, scale=2)
    _label(label, coin.name, left + 73, top + 22, _INK)
    sign, kind, accent = coin_polarity(coin)
    _label(small, f"{sign} {kind}", left + 73, top + 42, accent)

    keycap = left + width - 33, top + 10, 23, 23
    draw_ui_rect(keycap, (*(side_color if selected else _BG), 255))
    draw_ui_rect(keycap, (*(side_color if selected else _BORDER), 255), filled=False)
    draw_centered_text(small, str(key), keycap[0] + 12, keycap[1] + 12, _BG if selected else _MUTED)
    lines = coin_effect_lines(coin, label, width - 32)
    body = label
    if len(lines) > 3:
        body = small
        lines = coin_effect_lines(coin, small, width - 32)
    spacing = 15 if body is small else 17
    for index, (line, color) in enumerate(lines):
        y = top + 82 + (index - (len(lines) - 1) / 2) * spacing
        _label(body, line, left + 15, round(y), color)


def draw_coin_exchange(held, offers, fonts, mouse, out_index, in_index, *, carry=False, outcome=""):
    title, label, small = fonts
    draw_ui_rect((0, 0, 800, 600), (*_BG, 255))
    draw_ui_rect((32, 26, 4, 31), (*_GIVE, 255))
    _label(title, "동전 교환", 48, 42, _INK)
    if outcome:
        _label(label, outcome, 606, 44, _MUTED)
    _label(label, "내놓을 동전과 받을 동전을 하나씩 고르세요.", 33, 76, _MUTED)

    hovered = exchange_action_at(*mouse)
    sides = ((_LANES[0], "내놓을 동전", held, out_index, 1, _GIVE),
             (_LANES[1], "받을 동전", offers, in_index, 4, _TAKE))
    for (side, left), caption, coins, selected, first_key, color in sides:
        draw_ui_rect((left, 98, _CARD_SIZE[0], 1), (*_BORDER, 255))
        _label(label, caption, left, 111, color)
        for index, (top, coin) in enumerate(zip(_ROW_Y, coins)):
            _exchange_card(coin, left, top, first_key + index, index == selected,
                           hovered == (side, index), color, fonts)

    draw_ui_rect((32, 503, 736, 1), (*_BORDER, 255))
    give = held[out_index].name if out_index is not None else "내놓을 동전 선택"
    take = offers[in_index].name if in_index is not None else "받을 동전 선택"
    _label(label, give, 33, 536, _INK)
    arrow_x = 44 + text_width(label, give)
    draw_pixel_glyph(_ARROW, arrow_x, 531, _MUTED)
    _label(label, take, arrow_x + 26, 536, _INK)
    if carry:
        _label(small, "여기서 받은 동전은 다음 지역에도 앞면으로 남습니다.", 33, 562, _TAKE)
    ready = out_index is not None and in_index is not None
    fill = (185, 239, 215) if ready and hovered[0] == "confirm" else _TAKE if ready else _PANEL
    draw_ui_rect(_CONFIRM, (*fill, 255))
    draw_ui_rect(_CONFIRM, (*(_TAKE if ready else _BORDER), 255), filled=False)
    draw_centered_text(label, "교환 확정  Enter", 665, 548, _BG if ready else _MUTED)
