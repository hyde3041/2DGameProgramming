"""Navigation and expedition resources above the route board."""

from pico2d import get_canvas_height

from fortune_ui import coin_polarity, draw_fortune_coin, draw_lantern, lantern_penalty_text, wrap_fortune_text
from ui_drawing import draw_centered_text, draw_pixel_glyph, draw_ui_rect, rect_contains
from user import FORMATION_SIZE


ROUTE_FULLSCREEN_RECT = (441, 21, 40, 34)
LAB_ROUTE_RECT = (491, 21, 121, 34)
ROUTE_FORMATION_RECT = (622, 19, 154, 38)
ROUTE_RELIC_RECT = (657, 62, 119, 30)
_GOLD_RECT = (441, 64, 94, 26)
_HOPE_RECT = (546, 64, 100, 26)
_LANTERN_RECT = (228, 21, 82, 34)
_COIN_RECTS = tuple((314 + 39 * i, 21, 36, 34) for i in range(3))
_BACKGROUND = (18, 24, 32)
_PANEL = (25, 34, 43)
_EDGE = (61, 78, 91)
_INK = (244, 236, 218)
_GOLD = (242, 195, 117)
_MINT = (155, 226, 209)
_VIOLET = (212, 180, 237)
_EMBER = (255, 160, 119)
_REGIONS = {
    "cave": ("광산 탐험 약도", (145, 201, 217)),
    "forest": ("숲 탐험 약도", (150, 203, 164)),
    "castle": ("마왕성 탐험 약도", (213, 181, 218)),
}
_RESOURCE_ICONS = {
    "gold": ("...###...", "..#####..", ".##...##.", "##..#..##", "##.###.##", "##..#..##",
             ".##...##.", "..#####..", "...###..."),
    "hope": ("....#....", "....#....", "...###...", "..#####..", "#########", "..#####..",
             "...###...", "....#....", "....#...."),
    "relic": ("..#####..", ".#######.", "###...###", "##..#..##", ".##.#.##.", "..#####..",
              "...###...", "....#....", "........."),
}


def _box(rect, fill, edge):
    draw_ui_rect(rect, (*fill, 255))
    draw_ui_rect(rect, (*edge, 255), filled=False)


def _label(font, value, left, top, color):
    font.draw(left, get_canvas_height() - 1 - top, value, color)


def _button(rect, label, font, mouse, *, primary=False):
    left, top, width, height = rect
    active = rect_contains(rect, *mouse)
    if primary:
        fill = (166, 231, 214) if active else _MINT
        _box(rect, fill, (183, 237, 225))
        draw_ui_rect((left + 1, top + height - 3, width - 2, 2), (88, 150, 143, 255))
        ink = (21, 42, 43)
    else:
        _box(rect, (39, 57, 68) if active else _PANEL, _MINT if active else _EDGE)
        ink = _INK
    draw_centered_text(font, label, left + width // 2, top + height // 2, ink)


def _draw_fullscreen(mouse, fullscreen):
    rect = ROUTE_FULLSCREEN_RECT
    left, top, width, height = rect
    active = rect_contains(rect, *mouse)
    _box(rect, (39, 57, 68) if active else _PANEL, _MINT if active else _EDGE)
    color = (*(_MINT if active else _INK), 255)
    x, y = left + width // 2 - 8, top + height // 2 - 8
    for dx in (0, 14):
        for dy in (0, 14):
            px, py = x + dx, y + dy
            horizontal_x = px - 4 if bool(dx) != fullscreen else px
            vertical_y = py - 4 if bool(dy) != fullscreen else py
            draw_ui_rect((horizontal_x, py, 6, 2), color)
            draw_ui_rect((px, vertical_y, 2, 6), color)


def _draw_resource(rect, kind, text, font, color, *, active=False):
    left, top, width, height = rect
    _box(rect, (42, 44, 61) if active else (23, 31, 39), color if active else _EDGE)
    center_y = top + height // 2
    draw_pixel_glyph(_RESOURCE_ICONS[kind], left + 5, center_y - 9, color)
    draw_centered_text(font, text, left + (width + 25) // 2, center_y, color)


def _coin_hint(coin):
    _, kind, _ = coin_polarity(coin)
    return f"{kind} · {coin.name}  |  {coin.description}"


def header_hint_at(mouse, fullscreen, *, user=None):
    if user is not None:
        if rect_contains(_LANTERN_RECT, *mouse):
            return ("돌아가는 길도 한 칸당 등불 -1 · 새 지역에서 회복\n"
                    "등불이 줄수록 대원에게서 먼 곳은 어두워집니다.")
        for coin, rect in zip(user.expedition.coins, _COIN_RECTS):
            if rect_contains(rect, *mouse):
                return _coin_hint(coin)
    for rect, hint in (
        (ROUTE_FULLSCREEN_RECT, "창 모드 전환 · F11" if fullscreen else "전체 화면 전환 · F11"),
        (_GOLD_RECT, "골드 · 유물과 경험치 구매"),
        (_HOPE_RECT, "희망 · 동료 영입과 각성"),
        (ROUTE_RELIC_RECT, "보유 유물 보기"),
    ):
        if rect_contains(rect, *mouse):
            return hint
    return None


def _draw_fortune(expedition, font, mouse):
    light = expedition.light
    left, top, _, height = _LANTERN_RECT
    center_y = top + height // 2
    color = _EMBER if light <= 2 else _GOLD
    hovered = rect_contains(_LANTERN_RECT, *mouse)
    _box(_LANTERN_RECT, (43, 44, 42) if hovered else _PANEL, color if hovered else _EDGE)
    draw_lantern(left + 11, center_y, light=light)
    _label(font, f"등불 {light}", left + 20, center_y, color)

    selected = None
    for coin, rect in zip(expedition.coins, _COIN_RECTS):
        left, top, width, height = rect
        sign, _, color = coin_polarity(coin)
        hovered = rect_contains(rect, *mouse)
        _box(rect, (42, 54, 59) if hovered else _PANEL, color if hovered else _EDGE)
        draw_fortune_coin(coin.symbol, left + 16, center_y - 1)
        # Polarity stays legible even when the two coin metals look alike.
        x, y = left + width - 11, top + height - 11
        draw_ui_rect((x - 1, y - 1, 10, 10), (*_PANEL, 255))
        draw_ui_rect((x, y + 3, 8, 2), (*color, 255))
        if sign != "−":
            draw_ui_rect((x + 3, y, 2, 8), (*color, 255))
        if coin.bargain:
            draw_ui_rect((x, y + 9, 8, 1), (*color, 255))
        if hovered:
            selected = coin
    return selected


def _draw_hint(font, hint, accent):
    lines = [line for paragraph in hint.splitlines() for line in wrap_fortune_text(font, paragraph, 400)]
    draw_ui_rect((24, 63, 3, 29), (*accent, 255))
    for index, line in enumerate(lines):
        _label(font, line, 37, (68 + index * 18) if len(lines) > 1 else 77, accent)


def draw_route_header(region, title_font, label_font, *, hint=None, user=None, mouse=(0, 0), fullscreen=False):
    title, accent = _REGIONS[region]
    draw_ui_rect((0, 0, 800, 97), (*_BACKGROUND, 255))
    draw_ui_rect((24, 20, 3, 36), (*accent, 255))
    draw_ui_rect((34, 56, 181, 1), (*_EDGE, 255))
    _label(title_font, title, 37, 38, _INK)

    if user is not None:
        selected_coin = _draw_fortune(user.expedition, label_font, mouse)
        if selected_coin is not None:
            hint = _coin_hint(selected_coin)
            _, _, accent = coin_polarity(selected_coin)
        elif not hint:
            penalty = lantern_penalty_text(user.expedition.light)
            hint = f"등불 경고 · {penalty}" if penalty else "길 한 칸마다 등불 1 소모 · 돌아오는 길도 포함"
            if penalty:
                accent = _EMBER
        _draw_fullscreen(mouse, fullscreen)
        _button(LAB_ROUTE_RECT, "실험실  F2", label_font, mouse)
        _button(ROUTE_FORMATION_RECT, f"편성  {len(user.battle_party)}/{FORMATION_SIZE}",
                label_font, mouse, primary=True)
        _draw_resource(_GOLD_RECT, "gold", f"골드 {user.money}", label_font, _GOLD)
        _draw_resource(_HOPE_RECT, "hope", f"희망 {user.hope}", label_font, _MINT)
        _draw_resource(ROUTE_RELIC_RECT, "relic", f"유물 {len(user.item)}", label_font, _VIOLET,
                       active=rect_contains(ROUTE_RELIC_RECT, *mouse))
    if hint:
        _draw_hint(label_font, hint, accent)
