"""Pixel medallions, expedition lantern, and the regional coin toss."""

from functools import lru_cache
from itertools import groupby, islice
from math import cos, floor, hypot, pi, sin

import pico2d

from expedition_fortune import COIN_POOL, MAX_LIGHT, lantern_penalties
from ui_drawing import draw_centered_text, draw_ui_rect, rect_contains, text_width


_COIN_CENTERS = (170, 400, 630)
_TRAY_SLOTS = tuple((x, y) for x in (144, 272, 400, 528, 656) for y in (172, 263))
LAND_SECONDS = .94
FOCUS_START = LAND_SECONDS + .52
FLIP_SECONDS = FOCUS_START + .60
_BUTTON = (297, 501, 206, 45)
_TRAY = (56, 92, 688, 240)
_INK = (243, 235, 216)
_MUTED = (177, 190, 194)
_PAPER = (20, 28, 36)
_BOON = (144, 214, 185)
_CURSE = (243, 154, 140)
_BARGAIN = (234, 189, 125)
_CURSED_METAL = ((51, 33, 39), (104, 53, 58), (151, 75, 76), (206, 112, 99), (255, 185, 151))
_BARGAIN_METAL = ((57, 38, 32), (118, 76, 45), (180, 125, 70), (227, 173, 100), (255, 224, 153),
                  (52, 38, 57), (91, 65, 102), (136, 95, 138), (187, 139, 181), (235, 189, 217))
_REGIONS = {
    # Region name, sky, far silhouette, foreground, engraving, metal (dark to light)
    "cave": ("광산", (31, 44, 59), (42, 61, 76), (19, 33, 44), (92, 131, 149),
             ((59, 40, 36), (115, 69, 43), (173, 110, 61), (220, 164, 94), (255, 219, 151))),
    "forest": ("숲", (31, 50, 49), (43, 70, 63), (20, 39, 38), (95, 144, 119),
               ((41, 51, 39), (76, 98, 65), (130, 153, 91), (192, 201, 121), (240, 236, 173))),
    "castle": ("마왕성", (44, 37, 54), (65, 54, 73), (31, 27, 41), (141, 110, 148),
               ((61, 45, 57), (111, 79, 92), (162, 119, 126), (217, 171, 156), (255, 225, 189))),
}
_SYMBOLS = {
    "back": ("....#....", "...###...", "...#.#...", "..##.##..", "##..#..##",
             "..##.##..", "...#.#...", "...###...", "....#...."),
    "gear": ("...###...", ".#.###.#.", ".#######.", "###...###", "###.#.###",
             "###...###", ".#######.", ".#.###.#.", "...###..."),
    "fuse": ("....#....", ".#..#..#.", "..#...#..", "....##...", "...#.....",
             "..#####..", ".#.#.##..", ".#.#.##..", ".######.."),
    "leaf": ("......###", "....#####", "..#####.#", ".####..##", "####..##.",
             "##..###..", ".#.###...", "..##.....", ".#......."),
    "dew": ("....#....", "...###...", "...###...", "..#####..", ".#.#####.",
            "##.######", "##..#####", ".#######.", "..#####.."),
    "crown": ("....#....", "#..###..#", "##..#..##", ".##.#.##.", ".#######.",
              ".##.#.##.", "..#####..", ".........", "..#####.."),
    "seal": ("#..#.#..#", "#########", ".#######.", ".##...##.", ".##.#.##.",
             ".##.#.##.", ".##.#.##.", ".##...##.", "###...###"),
    "toll": ("##.....##", ".#.....#.", ".#######.", ".#..##.#.", ".#.##..#.",
             ".#..##.#.", ".#.##..#.", "##.....##", "##.....##"),
    "shackle": (".....###.", "....##.##", "....#...#", "...###.##", "..##.###.",
                ".###.##..", "##.###...", "#...#....", ".###....."),
    "crack": ("....#....", "..#####..", "####.####", ".###..##.", ".##..###.",
              ".###..##.", "..##.##..", "...#.#...", "....#...."),
    "tithe": ("..#.#.#..", "...###...", "..#####..", "...###...", "..##.##..",
              ".##.####.", ".###..##.", ".##..###.", "..#####.."),
}
_BARGAIN_GLYPHS = {
    "laststand": ("....#....", "...###...", "...###...", "...###...", "#...#...#",
                  "#########", "...###...", "....#....", "...###..."),
    "loan": (".....##..", "....#..#.", ".####.##.", ".#..###..", ".#..#..#.",
             ".#...#..#", ".#..###..", ".#.#.##..", ".######.."),
    "bloodbell": ("...###...", "..#####..", "..#...#..", ".##...##.", ".#.....#.",
                  "#########", "....#....", "...###...", "....#...."),
    "hourglass": (".#######.", ".#.....#.", "..##.##..", "...###...", "....#....",
                  "...#.#...", "..#####..", ".#######.", ".#######."),
    "twins": ("..#...#..", ".###.###.", "##.###.##", "#...#...#", "##.###.##",
              ".###.###.", "..#...#..", ".###.###.", "..#...#.."),
    "smuggler": ("...###...", "..#...#..", "..#####..", ".#.....#.", ".#.###.#.",
                 ".#.##..#.", ".#..##.#.", ".#######.", "..#####.."),
    "wager": ("..##.##..", ".#######.", "##..#..##", "##.....##", ".#.....#.",
              ".##...##.", ".##.#.##.", "..#.#.#..", "..#...#.."),
    "oath": ("....#....", "...#.#...", "..#...#..", ".#..#..#.", "#..#.#..#",
             ".#..#..#.", "..#...#..", "...#.#...", "....#...."),
    "ballast": ("...###...", "..#...#..", "...###...", "..#####..", ".##...##.",
                ".#.#.#.#.", ".##...##.", "#########", ".#######."),
    "chalice": ("#.......#", "#########", ".#.....#.", "..#...#..", "...###...",
                "....#....", "....#....", "...###...", ".#######."),
    "martyr": (".##...##.", "#..#.#..#", "#.#####.#", ".##...##.", "..#.#.#..",
               "..#...#..", "...#.#...", "...###...", "....#...."),
    "glassfang": ("......###", "....#####", ".#####.##", "###...##.", "..#..##..",
                  "..#.##...", "..###....", ".###.....", ".#......."),
}
_SYMBOLS.update(_BARGAIN_GLYPHS)
_SYMBOL_REGION = {"gear": "cave", "fuse": "cave", "leaf": "forest", "dew": "forest",
                  "crown": "castle", "seal": "castle"}
_LANTERN = (
    ".....ddddd.....", "....ds...sd....", "....ds...sd....", ".....ddddd.....",
    "...ddhhhhsdd...", "..dhsbbbbsbsd..", "...ddddddddd...", "...dsbbbbbsd...",
    "...dsgggggsd...", "...dsggffgsd...", "...dsgfffgsd...", "...dsffwffsd...",
    "...dsffwwfsd...", "...dsfwwwfsd...", "...dsgfffgsd...", "...dshhhhssd...",
    "..dsbbbbbbbsd..", "..ddsssssssdd..", "....ddddddd....",
)
_LANTERN_METAL = {"d": (32, 29, 32), "s": (119, 91, 65), "b": (183, 135, 75),
                  "h": (246, 210, 139)}
_FLAMES = (((41, 51, 56), (58, 68, 70), (77, 85, 84)),
           ((89, 54, 39), (184, 98, 53), (255, 190, 106)),
           ((140, 82, 44), (249, 163, 61), (255, 236, 169)))


@lru_cache(maxsize=24)
def _sprite_runs(rows):
    runs = {}
    for y, row in enumerate(rows):
        x = 0
        for tone, span in groupby(row):
            end = x + sum(1 for _ in span)
            if tone != ".":
                runs.setdefault(tone, []).append((x, end, y))
            x = end
    return runs


def _paint(rows, palette, cx, cy, sx, sy):
    """Blit horizontal runs on a shared rounded grid, including compressed flip frames."""
    renderer = pico2d.open_canvas.__globals__["renderer"]
    xs = [floor(cx + (x - len(rows[0]) / 2) * sx + .5) for x in range(len(rows[0]) + 1)]
    ys = [floor(cy + (y - len(rows) / 2) * sy + .5) for y in range(len(rows) + 1)]
    for tone, runs in _sprite_runs(rows).items():
        rects = [pico2d.SDL_Rect(xs[x], ys[y], xs[end] - xs[x], ys[y+1] - ys[y])
                 for x, end, y in runs if xs[end] > xs[x] and ys[y+1] > ys[y]]
        if rects:
            pico2d.SDL_SetRenderDrawColor(renderer, *palette[tone], 255)
            pico2d.SDL_RenderFillRects(renderer, (pico2d.SDL_Rect * len(rects))(*rects), len(rects))


@lru_cache(maxsize=len(_SYMBOLS))
def _minted_face(symbol):
    rows = []
    for y in range(-11, 12):
        row = []
        for x in range(-11, 12):
            distance = hypot(x, y)
            lit = x + y < 1
            if distance > 11.5:
                tone = "."
            elif distance > 10.5:
                tone = "0"
            elif distance > 9:
                tone = "4" if lit else "2"
            elif distance > 8:
                tone = "1"
            elif distance > 7 and (x == 0 or y == 0 or abs(x) == abs(y)):
                tone = "4" if lit else "3"
            else:
                tone = "3" if x + y < -5 else "2"
            if symbol in _BARGAIN_GLYPHS and tone != "." and x > y + 1:
                tone = str(5 + int(tone))
            row.append(tone)
        rows.append(row)
    glyph = _SYMBOLS[symbol]
    for dx, dy, tone in ((1, 1, "4"), (0, 0, "0")):
        for y, row in enumerate(glyph):
            for x, mark in enumerate(row):
                if mark == "#":
                    rows[7 + y + dy][7 + x + dx] = tone
    return tuple("".join(row) for row in rows)


def draw_fortune_coin(symbol, cx, cy, scale=1, *, region=None, squash=1):
    mint = region if symbol == "back" else _SYMBOL_REGION.get(symbol)
    colors = _BARGAIN_METAL if symbol in _BARGAIN_GLYPHS else _REGIONS[mint][5] if mint else _CURSED_METAL
    metal = dict(zip("0123456789", colors))
    _paint(_minted_face(symbol), metal, cx, cy, scale * squash, scale)


def draw_lantern(cx, cy, scale=1, *, light=MAX_LIGHT):
    fire = _FLAMES[0 if light <= 0 else 1 if light <= 2 else 2]
    palette = {**_LANTERN_METAL, **dict(zip("gfw", fire))}
    _paint(_LANTERN, palette, cx, cy, scale, scale)


def lantern_penalty_text(light):
    defense, cost = lantern_penalties(light)
    parts = []
    if cost:
        parts.append(f"시작 코스트 -{cost}")
    if defense:
        parts.append(f"방어 -{defense}")
    return " · ".join(parts)


def coin_action(elapsed):
    if elapsed is None:
        return "draw"
    return "continue" if elapsed >= FLIP_SECONDS else None


def coin_action_at(x, y, elapsed):
    if rect_contains(_BUTTON, x, y) or elapsed is None and rect_contains(_TRAY, x, y):
        return coin_action(elapsed)
    return None


# Silhouettes on the coin's presentation tray. Each side is stamped at two depths.
_LANDMARKS = {
    "cave": (
        "...........#........", "..#.......###.......", ".###......###.......",
        ".####....#####...#..", ".####....#####..###.", "..####..######.####.",
        "..#####.######.####.", "...###########.###..", "...###############..",
        "....#############...", "....#############...", "...###############..",
    ),
    "forest": (
        ".......#............", "......###.....#.....", ".....#####...###....",
        "....#######..###....", ".....#####..#####...", "...#########.###....",
        "....#######.######..", "..##########.#####..", "...########.#######.",
        ".############.###...", ".....#####....##....", ".......##.....##....",
    ),
    "castle": (
        ".....#..........#...", ".....###........###.", ".....#..........#...",
        "....###........###..", "...#####......#####.", "..#######....#######",
        "...#####......#####.", "...##.##.#.#.###.##.", "...#####.##########.",
        "...######.#########.", "...#########..#####.", "...#########..#####.",
    ),
}


def _horizon(region):
    _, sky, far, near, engraving, _ = _REGIONS[region]
    draw_ui_rect((57, 93, 686, 238), (*sky, 255))
    # Offset ink bands and distant stars give depth without competing with the relief.
    for x, y, width in ((76, 126, 71), (85, 132, 28), (216, 167, 49), (605, 152, 92),
                        (638, 158, 49), (180, 213, 47), (532, 203, 77), (79, 238, 30)):
        draw_ui_rect((x, y, width, 2), (*far, 255))
    for x, y in ((180, 143), (238, 115), (309, 135), (497, 140), (573, 119), (711, 184)):
        draw_ui_rect((x, y, 2, 2), (*engraving, 190))
    glyph = _LANDMARKS[region]
    for cx, scale, color in ((132, 4, far), (227, 3, far), (589, 3, far), (669, 5, far),
                             (112, 5, near), (687, 5, near)):
        _paint(glyph, {"#": color}, cx, 307 - len(glyph)*scale/2, scale, scale)
    draw_ui_rect((57, 306, 686, 25), (*near, 255))
    for x, width in ((58, 99), (162, 42), (241, 71), (469, 46), (553, 87), (665, 77)):
        draw_ui_rect((x, 310, width, 1), (*far, 255))
    for left in (57, 727):
        draw_ui_rect((left, 93, 16, 2), (*engraving, 255))
        draw_ui_rect((left, 329, 16, 2), (*engraving, 255))


def wrap_fortune_text(font, text, width):
    line = ""
    for word in text.split():
        candidate = f"{line} {word}" if line else word
        if line and text_width(font, candidate) > width:
            yield line
            line = word
        else:
            line = candidate
    yield line


def coin_polarity(coin):
    if coin.bargain:
        return "±", "양날", _BARGAIN
    return ("−", "해로움", _CURSE) if coin.harmful else ("+", "이로움", _BOON)


def coin_effect_lines(coin, font, width):
    if coin.bargain:
        benefit, drawback = coin.description.split(" / ", 1)
        parts = ((f"이득  {benefit}", _BOON), (f"대가  {drawback}", _CURSE))
    else:
        parts = ((coin.description, _INK),)
    return [(line, color) for text, color in parts for line in wrap_fortune_text(font, text, width)]


def _draw_revealed_card(coin, cx, fonts):
    title, label, small = fonts
    sign, kind, accent = coin_polarity(coin)
    surface = (40, 36, 38) if coin.bargain else (39, 32, 37) if coin.harmful else (27, 39, 41)
    border = (103, 82, 64) if coin.bargain else (96, 62, 63) if coin.harmful else (54, 80, 76)
    draw_ui_rect((cx - 113, 337, 226, 144), (*surface, 255))
    draw_ui_rect((cx - 113, 337, 226, 144), (*border, 255), filled=False)
    draw_ui_rect((cx - 20, 337, 40, 2), (*accent, 255))
    draw_centered_text(small, f"{sign} {kind}", cx, 354, accent)
    draw_centered_text(title, coin.name, cx, 382, _INK)
    lines = coin_effect_lines(coin, label, 206)
    font = label
    if len(lines) > 4:
        font = small
        lines = coin_effect_lines(coin, font, 206)
    for index, (line, color) in enumerate(lines):
        draw_centered_text(font, line, cx, 409 + index * (15 if font is small else 18), color)


@lru_cache(maxsize=1)
def _toss_slots(hand, purse):
    if purse is None:
        extras = islice((coin for coin in COIN_POOL if coin not in hand), len(_TRAY_SLOTS) - len(hand))
        available = {*hand, *extras}
        purse = tuple(coin for coin in COIN_POOL if coin in available)
    return tuple((x, y, candidate if candidate in hand else None)
                 for (x, y), candidate in zip(_TRAY_SLOTS, purse))


def _tray_coin(region, symbol, x, y, scale, *, lift=0, squash=1):
    near = _REGIONS[region][3]
    radius = round(7 * scale - lift * .18)
    draw_ui_rect((round(x) - radius, round(y + 11 * scale), radius * 2, 3), (*near, 255))
    draw_fortune_coin(symbol, x, y - lift, scale, region=region, squash=squash)


def _draw_toss(region, hand, elapsed, purse):
    slots = _toss_slots(hand, purse)
    if elapsed < FOCUS_START:
        for i, (x, y, coin) in enumerate(slots):
            duration = LAND_SECONDS - (3 * i % 5) * .025
            t = min(1., elapsed / duration)
            arc = 4 * t * (1 - t)
            half_turns = 4 + (i % 2) * 2 + int(coin is not None)
            rotation = half_turns * t * (2 - t)
            turn = cos(pi * rotation)
            symbol = coin.symbol if coin is not None and rotation >= half_turns - .5 else "back"
            drift = (1 if i % 2 else -1) * (4 + i % 3) * arc
            _tray_coin(region, symbol, x + drift, y, 3, lift=(27 + 7 * i % 10) * arc,
                       squash=max(.10, abs(turn)))
        return

    t = min(1., (elapsed - FOCUS_START) / (FLIP_SECONDS - FOCUS_START))
    ease = t * t * (3 - 2 * t)
    backs = [(x, y) for x, y, coin in slots if coin is None]
    heads = {coin: (x, y) for x, y, coin in slots if coin is not None}
    for i, (x, y) in enumerate(backs):
        target_x = 400 + (i - (len(backs) - 1) / 2) * 31
        _tray_coin(region, "back", x + (target_x - x) * ease, y + (302 - y) * ease, 3 - 2 * ease)
    for target_x, coin in zip(_COIN_CENTERS, hand):
        x, y = heads[coin]
        _tray_coin(region, coin.symbol, x + (target_x - x) * ease, y + (195 - y) * ease,
                   3 + 3 * ease, lift=8 * sin(pi * t))


def draw_coin_draw(region, coins, fonts, mouse, elapsed, *, purse=None):
    title, label, small = fonts
    name, _, _, near, engraving, metal = _REGIONS[region]
    action = coin_action(elapsed)
    draw_ui_rect((0, 0, 800, 600), (16, 23, 30, 255))
    draw_ui_rect((56, 27, 4, 37), (*engraving, 255))
    small.draw(71, 599 - 30, f"{name} 탐험", metal[3])
    title.draw(69, 599 - 55, "운명의 동전", _INK)
    pool_label = (f"앞면 {len(coins)}  ·  뒷면 {len(_TRAY_SLOTS) - len(coins)}"
                  if elapsed is not None and elapsed >= LAND_SECONDS else f"동전 {len(_TRAY_SLOTS)}개")
    label.draw(743 - text_width(label, pool_label), 599 - 54, pool_label, _MUTED)
    draw_ui_rect((57, 76, 686, 1), (62, 76, 86, 255))
    draw_ui_rect(_TRAY, (*engraving, 255), filled=False)
    _horizon(region)

    _draw_toss(region, tuple(coins), max(0., elapsed or 0.), purse)
    if action == "continue":
        for coin, cx in zip(coins, _COIN_CENTERS):
            _draw_revealed_card(coin, cx, fonts)
    elif elapsed is None or elapsed < LAND_SECONDS:
        draw_centered_text(label, "동전 10개를 던지면 3개가 앞면으로 남습니다.", 400, 390, _INK)
        draw_centered_text(label, "앞면에 새겨진 이로운 효과와 해로운 효과가 함께 적용됩니다.", 400, 421, _MUTED)
    else:
        draw_centered_text(label, "앞면이 나온 세 동전", 400, 402, _INK)
    draw_centered_text(small, "앞면 동전 세 개로 시작하고 전투가 끝날 때마다 하나를 교환합니다.", 400, 570, (145, 162, 168))

    hovered = action and rect_contains(_BUTTON, *mouse)
    fill = metal[4] if hovered else metal[3] if action else (49, 60, 66)
    draw_ui_rect(_BUTTON, (*fill, 255))
    draw_ui_rect((298, 543, 204, 2), (*(metal[1] if action else near), 255))
    if action == "continue":
        caption = "약도로 이동"
    elif action == "draw":
        caption = "동전 10개 던지기"
    else:
        caption = "동전이 도는 중" if elapsed < LAND_SECONDS else "앞면 확인 중"
    draw_centered_text(label, caption, 400, 523, _PAPER if action else _MUTED)
