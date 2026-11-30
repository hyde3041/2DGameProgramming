"""Scout an encounter before starting its battle clock."""

from collections import Counter

from pico2d import get_canvas_height, get_canvas_width

import map as dungeon
from boss_phases import CASTLE_OVERLORD, FOREST_SPLIT_BOSS
from character import ANTI_AIR_PROFILES
from enemy_route_ui import draw_enemy_lanes, prepare_enemy_lanes
from expedition_fortune import MAX_LIGHT
from fortune_ui import coin_effect_lines, coin_polarity, draw_fortune_coin, draw_lantern, lantern_penalty_text
from monster import SPLIT_BLOOM
from ui_drawing import draw_centered_text, draw_pixel_glyph, draw_ui_rect, rect_contains, text_width


_BACK_RECT = (24, 22, 42, 36)
_FORMATION_RECT = (458, 511, 146, 44)
_START_RECT = (616, 511, 160, 44)
_MAP_RECT = (62, 126, 400, 300)
_COIN_RECTS = tuple((24 + 130 * i, 570, 126, 26) for i in range(3))
_PORTRAIT_SIZE = 48
_BASE = (18, 24, 32)
_HEADER = (23, 32, 42)
_PANEL = (23, 33, 43)
_RECESS = (14, 22, 30)
_CARD = (29, 43, 53)
_INK = (240, 234, 217)
_MUTED = (169, 186, 195)
_BRASS = (231, 184, 112)
_TEAL = (134, 216, 194)
_AIR = (133, 202, 244)
_EDGE = (58, 77, 92)
_DIVIDER = (40, 56, 69)
_SPLIT = (172, 215, 136)
_ARMOR = (203, 166, 236)
_ENTRANCE = (254, 179, 112)
_GOAL = (132, 226, 252)
_BOSSES = frozenset((*dungeon.CAVE_BOSS_HP, *dungeon.FOREST_BOSS_HP, CASTLE_OVERLORD))
_REGION_NAMES = {
    dungeon.CAVE_REGION: "광산", dungeon.FOREST_REGION: "숲", dungeon.CASTLE_REGION: "마왕성",
}
_GLYPHS = {
    "back": ("....#..", "...##..", "..##...", ".##....", "..##...", "...##..", "....#.."),
    "forward": ("..#....", "..##...", "...##..", "....##.", "...##..", "..##...", "..#...."),
    "shield": (".#####.", "##...##", "#.....#", "#.....#", ".#...#.", "..#.#..", "...#..."),
    "cost": ("....#..", "...##..", "..##...", ".#####.", "...##..", "..##...", "..#...."),
    "air": ("...#...", "..###..", ".##.##.", "#..#..#", "...#...", "#..#..#", ".#####."),
    "boss": ("#..#..#", "##.#.##", ".#####.", ".#.#.#.", ".#####.", ".......", ".#####."),
    "split": ("#.....#", "##...##", ".##.##.", "..###..", "...#...", "...#...", "...#..."),
    "ground": ("...#...", "..###..", ".#####.", "...#...", "...#...", ".#####.", ".#####."),
    "entry": (".......", ".......", "#.....#", "#.....#", "#######", ".......", "......."),
    "goal": ("...#...", "..#.#..", ".#...#.", "#.....#", ".#...#.", "..#.#..", "...#..."),
}


def operation_action_at(x, y):
    for rect, action in ((_BACK_RECT, "back"), (_FORMATION_RECT, "formation"), (_START_RECT, "start")):
        if rect_contains(rect, x, y):
            return action
    return None


def prepare_operation_lanes(schedule):
    """Reuse the battle's paths and portal pairs in miniature coordinates."""
    left, top, width, height = _MAP_RECT
    paths = tuple(dict.fromkeys(tuple(map(tuple, path)) for _, _, _, path in schedule))
    grid_width, grid_height = get_canvas_width(), get_canvas_height()
    cells = {}
    for path in paths:
        for tile in path:
            cell = dungeon.battle_cells.get(tile)
            if cell is not None and tile not in cells:
                x, y = cell["canvas_center"]
                cells[tile] = {"canvas_center": (left + x * width / grid_width, top + y * height / grid_height)}
    return prepare_enemy_lanes(paths, cells, teleports_for=dungeon.monster_teleports)


def _label(font, text, x, y, color):
    font.draw(x, get_canvas_height() - 1 - y, text, color)


def _fit(font, text, width):
    if text_width(font, text) <= width:
        return text
    while text and text_width(font, text + "…") > width:
        text = text[:-1]
    return text + "…"


def _box(rect, fill, border):
    draw_ui_rect(rect, (*fill, 255))
    draw_ui_rect(rect, (*border, 255), filled=False)


def _glyph(name, x, y, color, *, scale=2):
    draw_pixel_glyph(_GLYPHS[name], x, y, color, scale=scale)


def _button(rect, text, font, mouse, *, primary=False, enabled=True):
    left, top, width, height = rect
    hovered = enabled and rect_contains(rect, *mouse)
    accent = (_BRASS if primary else _TEAL) if enabled else _EDGE
    if primary and enabled:
        fill = (247, 206, 139) if hovered else _BRASS
        ink = _BASE
    else:
        fill = (35, 62, 67) if hovered else _CARD
        ink = _INK if enabled else _MUTED
    _box(rect, fill, accent)
    if primary:
        _glyph("forward", left + width - 26, top + height // 2 - 7, ink)
    if text:
        draw_centered_text(font, text, left + width // 2 - (8 if primary else 0), top + height // 2, ink)
    else:
        _glyph("back", left + width // 2 - 7, top + height // 2 - 7, _TEAL)


def _resource(rect, glyph, caption, amount, label_font, small_font, accent):
    left, top, _, _ = rect
    _box(rect, _RECESS, _EDGE)
    _glyph(glyph, left + 9, top + 12, accent)
    _label(small_font, caption, left + 30, top + 11, _MUTED)
    _label(label_font, str(amount), left + 30, top + 27, accent)


def _draw_coins(coins, font, mouse):
    default = next((coin for coin in coins if coin.harmful or coin.bargain), coins[0])
    selected = next((coin for coin, rect in zip(coins, _COIN_RECTS) if rect_contains(rect, *mouse)), default)
    for coin, rect in zip(coins, _COIN_RECTS):
        left, top, _, height = rect
        center_y = top + height // 2
        polarity, _, color = coin_polarity(coin)
        _box(rect, _CARD if coin is selected else _RECESS, color if coin is selected else _EDGE)
        draw_fortune_coin(coin.symbol, left + 13, center_y)
        _label(font, polarity, left + 26, center_y, color)
        _label(font, coin.name, left + 37, center_y, _INK)

    _, _, color = coin_polarity(selected)
    draw_ui_rect((417, 570, 2, 25), (*color, 255))
    lines = coin_effect_lines(selected, font, 350)
    for index, (line, ink) in enumerate(lines):
        _label(font, line, 426, 583 + (2 * index - len(lines) + 1) * 7, ink)


def _threats(enemies, can_hit_air):
    rows = []
    boss = next((profile for profile in enemies if profile in _BOSSES), None)
    if boss is not None:
        name = dungeon.MONSTER_MOTION["monsters"].get(boss, {}).get("name", "보스")
        rows.append(("boss", _BRASS, name, "체력 절반에서 강화 패턴"))
    airborne_count = sum(count for profile, count in enemies.items() if profile in dungeon.AIRBORNE_STATS)
    split_count = enemies[SPLIT_BLOOM] + enemies[FOREST_SPLIT_BOSS]
    armor_count = sum(count for profile, count in enemies.items()
                      if dungeon.CASTLE_MONSTER_STATS.get(profile, {}).get("hit_armor", 0) > 0)
    if airborne_count:
        hint = "원거리 동료로 요격" if can_hit_air else "현재 편성에 대공 동료 없음"
        rows.append(("air", _AIR, f"공중 적 ×{airborne_count}", hint))
    if split_count:
        rows.append(("split", _SPLIT, f"분열 적 ×{split_count}", "광역 공격으로 후속 적 정리"))
    if armor_count:
        rows.append(("shield", _ARMOR, f"타수 방어막 ×{armor_count}", "연타로 방어막부터 파괴"))
    if not rows and enemies:
        rows.append(("ground", _TEAL, "지상 적", "디펜더로 통로 저지"))
    return rows


def _draw_intel(enemies, threats, label_font, small_font, *, elite):
    _box((512, 96, 264, 382), _PANEL, _EDGE)
    _label(label_font, "등장 적", 526, 119, _INK)
    draw_centered_text(label_font, f"{sum(enemies.values())}마리", 725, 119, _BRASS)
    draw_ui_rect((526, 138, 236, 1), (*_DIVIDER, 255))
    for index, (glyph, color, name, hint) in enumerate(threats):
        top = 149 + index * 45
        draw_ui_rect((526, top, 236, 40), (*_CARD, 255))
        draw_ui_rect((526, top, 2, 40), (*color, 255))
        _glyph(glyph, 536, top + 13, color)
        _label(label_font, _fit(label_font, name, 196), 558, top + 11, color)
        _label(small_font, _fit(small_font, hint, 196), 558, top + 29, _MUTED)

    if enemies:
        top = 155 + 45 * len(threats)
        _label(small_font, "적 구성", 526, top, _MUTED)
        list_end = 431 if elite else 469
        capacity = (list_end - (top + 19)) // 20 + 1
        entries = list(enemies.items())
        shown = entries if len(entries) <= capacity else entries[:capacity - 1]
        for index, (profile, count) in enumerate(shown):
            y = top + 19 + index * 20
            name = dungeon.MONSTER_MOTION["monsters"].get(profile, {}).get("name", profile)
            draw_ui_rect((526, y + 9, 236, 1), (*_DIVIDER, 255))
            _label(small_font, _fit(small_font, name, 202), 530, y, _INK)
            draw_centered_text(small_font, f"×{count}", 742, y, _MUTED)
        if len(shown) < len(entries):
            _label(small_font, f"외 {len(entries) - len(shown)}종", 530, top + 19 + len(shown) * 20, _MUTED)
    else:
        _label(small_font, "등록된 적이 없습니다", 526, 158, _MUTED)

    if elite:
        extra_health = round(100 * (dungeon.ELITE_HP_MULTIPLIER - 1))
        draw_ui_rect((526, 441, 236, 25), (59, 46, 35, 255))
        _label(small_font, f"적 체력 +{extra_health}% · 유물 선택 +1", 535, 453, _BRASS)


def draw_operation_preview(image, room, schedule, party, portraits, fonts, *, mouse, elite=False, lanes=None,
                           starting_resources=None, expedition=None, room_number=None):
    title_font, label_font, small_font = fonts
    canvas_width, canvas_height = get_canvas_width(), get_canvas_height()
    starts = {tuple(path[0]) for _, _, _, path in schedule if path}
    goals = {tuple(path[-1]) for _, _, _, path in schedule if path}
    enemies = Counter(profile for _, profile, _, _ in schedule)
    can_hit_air = any(member.profile in ANTI_AIR_PROFILES for member in party)
    threats = _threats(enemies, can_hit_air)
    is_boss = room.map_type == dungeon.MapType.BOSS
    region = _REGION_NAMES.get(room.region, "던전")
    kind = "보스전" if is_boss else "정예전" if elite else "일반전"
    stage_title = room.title or f"{region} 전투"

    draw_ui_rect((0, 0, canvas_width, canvas_height), (*_BASE, 255))
    draw_ui_rect((0, 0, canvas_width, 79), (*_HEADER, 255))
    draw_ui_rect((0, 78, canvas_width, 1), (*_EDGE, 255))
    accent = _BRASS if elite or is_boss else _TEAL
    draw_ui_rect((24, 77, 152, 2), (*accent, 255))
    _button(_BACK_RECT, "", label_font, mouse)
    _label(small_font, f"{region} · {kind}", 82, 23, accent)
    _label(title_font, _fit(title_font, stage_title, 442), 82, 50, _INK)
    if starting_resources is not None:
        defense, cost = starting_resources
        _resource((544, 21, 110, 38), "shield", "방어 포인트", defense, label_font, small_font, _TEAL)
        _resource((664, 21, 112, 38), "cost", "배치 코스트", cost, label_font, small_font, _BRASS)

    _box((24, 96, 476, 382), _RECESS, _EDGE)
    if expedition is not None:
        light = expedition.light if room_number is None else expedition.projected_light(room_number)
        penalty = lantern_penalty_text(light)
        light_text = f"입장 등불  {expedition.light}"
        draw_lantern(45, 111, light=light)
        _label(label_font, light_text, 61, 111, _BRASS)
        if light != expedition.light:
            arrow_x = 66 + text_width(label_font, light_text)
            _glyph("forward", arrow_x, 108, _BRASS, scale=1)
            _label(label_font, str(light), arrow_x + 13, 111, _BRASS)
        if room_number is not None:
            distance = expedition.travel_distance(room_number)
            if distance is not None:
                _label(small_font, f"이동 {distance}칸" if distance else "현재 방", 220, 111, _MUTED)
        if penalty:
            _label(small_font, penalty, 487 - text_width(small_font, penalty), 111, _ENTRANCE)
        if light == MAX_LIGHT:
            visibility = "전장 전체가 밝습니다."
        elif light == 0:
            visibility = "등불이 꺼졌습니다. 배치한 대원 주변만 보입니다."
        else:
            visibility = "대원을 배치하면 어두운 전장에서 주변을 밝힙니다."
        _label(small_font, visibility, 40, 441, _MUTED)
    left, top, width, height = _MAP_RECT
    draw_ui_rect((left - 1, top - 1, width + 2, height + 2), (*_EDGE, 255), filled=False)
    if image is not None:
        image.draw(left + width / 2, canvas_height - top - height / 2, width, height)
    if lanes is None:
        lanes = prepare_operation_lanes(schedule)
    draw_enemy_lanes(lanes)
    for x, glyph, color, text in ((40, "entry", _ENTRANCE, f"입구 {len(starts)}"),
                                  (131, "goal", _GOAL, f"거점 {len(goals)}")):
        _glyph(glyph, x, 457, color)
        _label(small_font, text, x + 19, 464, _INK)
    _glyph("forward", 386, 461, _MUTED, scale=1)
    _label(small_font, "적 이동 경로", 400, 464, _MUTED)
    _draw_intel(enemies, threats, label_font, small_font, elite=elite)

    draw_ui_rect((0, 489, canvas_width, canvas_height - 489), (*_HEADER, 255))
    draw_ui_rect((24, 489, 752, 1), (*_EDGE, 255))
    _label(label_font, f"편성 {len(party)}명", 24, 502, _INK)
    if can_hit_air:
        draw_ui_rect((345, 499, 7, 7), (*_AIR, 255), filled=False)
        _label(small_font, "대공 가능", 359, 502, _AIR)
    if not party:
        _label(small_font, "편성 변경에서 동료를 추가하세요", 24, 540, _MUTED)
    for i, member in enumerate(party):
        size = _PORTRAIT_SIZE
        x, y = 24 + i * (size + 4), 517
        _box((x, y, size + 2, size + 2), _RECESS, _AIR if member.profile in ANTI_AIR_PROFILES else _EDGE)
        portrait = portraits.get(member.profile)
        if portrait is not None:
            portrait.draw(x + 1 + size // 2, canvas_height - y - 1 - size // 2, size, size)
    _button(_FORMATION_RECT, "편성 변경", label_font, mouse)
    _button(_START_RECT, "작전 시작", label_font, mouse, primary=True, enabled=bool(schedule) and bool(party))
    if expedition is not None and expedition.coins:
        _draw_coins(expedition.coins, small_font, mouse)
