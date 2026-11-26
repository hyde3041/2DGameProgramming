import json
from collections import deque
from math import ceil, cos, sin
from pathlib import Path
from time import monotonic

import pico2d
from pico2d import (
    SDL_BUTTON_LEFT,
    SDL_BUTTON_RIGHT,
    SDL_GetKeyboardFocus,
    SDL_KEYDOWN,
    SDL_MOUSEBUTTONDOWN,
    SDL_MOUSEBUTTONUP,
    SDL_MOUSEMOTION,
    SDL_MOUSEWHEEL,
    SDL_QUIT,
    SDLK_ESCAPE,
    SDLK_F2,
    SDLK_F11,
    SDLK_RETURN,
    SDLK_SPACE,
    SDLK_q,
    close_canvas,
    delay,
    draw_line,
    draw_rectangle,
    get_events,
    load_image,
    open_canvas,
)

import map as dungeon
from attack_effects import draw_attack_effects, draw_contact_shadow, draw_skill_auras
from background_music import BackgroundMusic
from boss_effects import draw_boss_effects
from boss_motion import antler_echo_pose, boss_pose
from boss_patterns import CaveBossPatterns
from boss_phases import BossPhases
from character import DEFENDER_BASE_STATS, DEPLOYMENT_COSTS, DEPLOYMENT_TILES, GUARD_BASE_STATS, Player
from character_skills import character_skill
from combat_audio import CombatAudio
from combat_lab import CombatLab
from combat_lab_ui import LAB_ARENA_RECT, LAB_ENTRY_RECT, LAB_ROUTE_RECT, CombatLabScreen, draw_lab_entry
from formation_ui import FormationScreen, ROUTE_FORMATION_RECT, draw_route_formation_button
from forest_boss_patterns import ForestBossPatterns
from monster import split_defeated_monsters, update_monsters
from pixel_assets import battle_atlas, pixel_asset
from pixel_scale import PixelPresenter
from player_combat import PlayerCombat
from skill_motion import sample_skill_pose, skill_motion_style
from skill_range_render import draw_skill_cells, draw_skill_hit_confirm, draw_skill_radius
from skill_vfx import draw_skill_ground_art, draw_skill_source_events, draw_skill_two_motion, release_skill_vfx
from synergy import PASSIVE_THRESHOLD, SKILL_THRESHOLD, SYNERGIES, champion_synergies, synergy_counts
from ui_drawing import draw_centered_text, draw_ui_rect, rect_contains, text_width
from user import (
    BATTLE_REWARD_SCENE,
    CHAMPION_CLEAR_GOLD,
    CHAMPION_SHOP_REFRESH_COST,
    CHAMPION_SHOP_SCENE,
    FORMATION_SCENE,
    SHOP_XP_AMOUNT,
    SHOP_XP_PRICE,
    User,
    champion_shop_price,
)


WIDTH = 800
HEIGHT = 600
TIME_SCALE = 1.0  # Battle speed: 0 pauses, 2 runs at double speed.
DRAG_TIME_SCALE = 0.2  # Five times slower while placing or inspecting a character.
CHARACTER_SCALE = 0.5
CHARACTER_FOOT_OFFSET = 0.18  # Downward shift as a fraction of the projected tile height.
FLIGHT_LIFT = 18  # Logical display pixels above the ground route at base scale.
SKILL_HIT_CONFIRM_SECONDS = .24
MONSTER_SPLIT_SECONDS = .34
CARD_SIZE = 56
CARD_SPACING = 61
CARD_FIRST_X = 218
CARD_ROW_RIGHT = 673  # Keep the portrait strip clear of the cost display.
CARD_Y = 40
DIRECTION_SIZE = 192
DIRECTION_DEAD_ZONE = 20
CHARACTER_ACTION_SIZE = 44
CHARACTER_ACTION_GAP = 7
CHARACTER_ACTION_HEAD_GAP = 12
UNIT_BAR_WIDTH = 38
HP_BAR_HEIGHT = 5
MP_BAR_HEIGHT = 2
ASSET_DIRECTORY = dungeon.GAME_DIRECTORY / "asset"
TITLE_PATH = ASSET_DIRECTORY / "etc/title/title-screen.png"
UI_DIRECTORY = ASSET_DIRECTORY / "etc/ui"
DIRECTION_DIRECTORY = ASSET_DIRECTORY / "etc/direction"
PROFILE_DIRECTORY = ASSET_DIRECTORY / "character/player/main"
RANGE_OVERLAY_PATH = ASSET_DIRECTORY / "map/stage/main/range-overlay.png"
SHOP_CONTINUE_RECT = (626, 520, 136, 38)
SHOP_REFRESH_RECT = (38, 520, 150, 38)
SHOP_XP_RECT = (198, 520, 150, 38)
SHOP_PRICE_COLORS = {
    1: (167, 185, 202),
    2: (121, 208, 160),
    3: (194, 151, 250),
    4: (245, 193, 107),
    5: (248, 151, 120),
}
SYNERGY_COLORS = {
    "attack": (237, 167, 115),
    "ranged": (136, 199, 243),
    "support": (126, 221, 173),
    "tactics": (194, 151, 244),
}
SYNERGY_SYMBOLS = {
    "attack": (
        ".........###", "........####", ".......####.", "......####..",
        ".....####...", ".#..####....", "..#####.....", "...###......",
        "..#####.....", ".###..##....", "###.........", "##..........",
    ),
    "ranged": (
        "..###.......", "..#..##.....", "..#....#....", "..#.....#...",
        "..#......##.", "############", "..#......##.", "..#.....#...",
        "..#....#....", "..#...#.....", "..#..#......", "..###.......",
    ),
    "support": (
        "............", "....####....", "....####....", "....####....",
        ".##########.", ".##########.", ".##########.", ".##########.",
        "....####....", "....####....", "....####....", "............",
    ),
    "tactics": (
        ".......###..", "......###...", ".....###....", "....###.....",
        "...#######..", "..#######...", ".....###....", "....###.....",
        "...###......", "..###.......", ".###........", ".#..........",
    ),
}


def load_pixel_image(path):
    return load_image(str(pixel_asset(path)))


def load_battle_sprite(path, *, prefer_sd=False):
    return load_pixel_image(battle_atlas(path, prefer_sd=prefer_sd))


def set_fullscreen(window, enabled: bool):
    mode = pico2d.SDL_WINDOW_FULLSCREEN_DESKTOP if enabled else 0
    if pico2d.SDL_SetWindowFullscreen(window, mode) != 0:
        error = pico2d.SDL_GetError().decode("utf-8", errors="replace")
        print(f"Could not change fullscreen mode: {error}")


def draw_number(digits, number, right, y, width):
    x = right - width / 2
    for digit in reversed(str(number)):
        digits.clip_draw(int(digit) * 20, 0, 20, 32, x, y, width, width * 1.6)
        x -= width


def load_character_definitions():
    metadata = json.loads((dungeon.METADATA_DIRECTORY / "character/skills.json").read_text(encoding="utf-8"))
    return {entry["id"]: entry for entry in metadata["characters"]}


def load_skill_icons(characters, definitions=None):
    if definitions is None:
        definitions = load_character_definitions()
    return {
        character.profile: [load_pixel_image(dungeon.GAME_DIRECTORY / skill["icon_file"])
                            for skill in definitions[character.profile.split("-", 1)[1]]["skills"]]
        for character in characters
    }


def character_skill_name(character, slot, definitions):
    return definitions[character.profile.split("-", 1)[1]]["skills"][slot - 1]["name"]


def character_action_rects(character):
    """Anchor two skills below the separate retreat action, above the character."""
    cell = dungeon.battle_cells.get(tuple(character.pos))
    if not character.deployed or cell is None:
        return {}
    size, gap = CHARACTER_ACTION_SIZE, CHARACTER_ACTION_GAP
    width = height = size * 2 + gap
    center_x, foot_y = cell["canvas_center"]
    foot_y += cell["surface_rect"][3] * CHARACTER_FOOT_OFFSET
    character_size = dungeon.battle_grid["cell_size"][0] * cell.get("perspective_scale", 1.0)
    head_y = foot_y - character_size * 1.3
    center_x = max(8 + width / 2, min(WIDTH - 8 - width / 2, center_x))
    top = max(8, min(HEIGHT - 80 - height, head_y - CHARACTER_ACTION_HEAD_GAP - height))
    left = round(center_x - width / 2)
    top = round(top)
    return {
        "skill1": (left, top + size + gap, size, size),
        "skill2": (left + size + gap, top + size + gap, size, size),
        "withdraw": (round(center_x - size / 2), top, size, size),
    }


def character_action_at(character, x, y):
    return next((action for action, rect in character_action_rects(character).items()
                 if rect_contains(rect, x, y)
                 and (action != "skill2" or character.is_skill_unlocked(2))), None)


def draw_character_actions(character, skill_icons, font, definitions, *, mouse):
    rects = character_action_rects(character)
    if not rects:
        return
    tooltip = None
    gold = (241, 213, 158, 255)
    for action, rect in rects.items():
        left, top, width, height = rect
        slot = None if action == "withdraw" else int(action[-1])
        spec = character_skill(character.profile, slot) if slot else None
        locked = spec is not None and not character.is_skill_unlocked(slot)
        ready = spec is not None and not locked and character.mp >= spec.mp_cost
        hovered = rect_contains(rect, *mouse)
        draw_ui_rect((left, top + 3, width, height), (8, 12, 18, 135))
        fill = (84, 54, 50, 255) if action == "withdraw" else (23, 36, 47, 255)
        border = (204, 149, 125, 255) if action == "withdraw" else (114, 133, 150, 255)
        draw_ui_rect(rect, fill)
        draw_ui_rect(rect, gold if ready or (hovered and slot is None) else border, filled=False)
        if slot and spec is None:
            draw_centered_text(font, "–", left + width // 2, top + height // 2, (114, 133, 150))
            if hovered:
                tooltip = [("준비 중인 스킬", (171, 193, 212))]
        elif spec is not None:
            icon = skill_icons[character.profile][slot - 1]
            icon.opacify(0.34 if locked else 1.0 if ready else 0.57)
            icon.draw(left + width / 2, HEIGHT - 1 - (top + height / 2), width - 8, height - 8)
            if locked:
                x, y = left + width // 2, top + height // 2
                draw_ui_rect((x - 5, y - 9, 10, 10), (225, 203, 159, 255), filled=False)
                draw_ui_rect((x - 8, y - 2, 16, 11), (225, 203, 159, 255))
                draw_ui_rect((x - 1, y + 1, 2, 5), (52, 47, 42, 255))
            draw_ui_rect((left + width - 22, top + height - 16, 21, 15), (11, 22, 33, 244))
            mp_color = gold[:3] if ready else (171, 193, 212)
            draw_centered_text(font, str(spec.mp_cost), left + width - 12, top + height - 9, mp_color)
            if hovered:
                requirement = "2성에서 해금" if locked else f"현재 MP {int(character.mp)}"
                tooltip = [
                    (character_skill_name(character, slot, definitions), gold[:3]),
                    (spec.detail, (220, 231, 240)),
                    (f"{requirement} · 소모 MP {spec.mp_cost}", mp_color),
                ]

    left, top, _, _ = rects["withdraw"]
    ink = (243, 228, 203, 255)
    for x, y, width, height in ((12, 10, 2, 24), (14, 10, 10, 2), (14, 32, 10, 2), (20, 21, 15, 2)):
        draw_ui_rect((left + x, top + y, width, height), ink)
    for offset in range(2):
        draw_line(left + 28, HEIGHT - 1 - (top + 16 + offset), left + 35, HEIGHT - 1 - (top + 22 + offset), *ink[:3])
        draw_line(left + 28, HEIGHT - 1 - (top + 28 + offset), left + 35, HEIGHT - 1 - (top + 22 + offset), *ink[:3])
    if tooltip:
        skill_left, skill_top, width, _ = rects["skill2"]
        draw_battle_tooltip(font, skill_left + width + 8, skill_top, tooltip, left_of=rects["skill1"][0] - 8)


def card_layout(count):
    gap = CARD_SPACING - CARD_SIZE
    left = CARD_FIRST_X - CARD_SIZE / 2
    size = min(CARD_SIZE, (CARD_ROW_RIGHT - left - gap * max(0, count - 1)) / max(1, count))
    return size, size + gap, left + size / 2


def card_at(x, y, cards):
    y = HEIGHT - 1 - y
    size, spacing, first_x = card_layout(len(cards))
    for index, (_, character) in enumerate(cards):
        center = first_x + spacing * index
        if center - size / 2 <= x < center + size / 2 and CARD_Y - size / 2 <= y < CARD_Y + size / 2:
            return character
    return None


def draw_battle_tooltip(font, left, top, lines, *, left_of=None):
    wrapped = []
    for text, color in lines:
        row = ""
        for word in text.split():
            candidate = f"{row} {word}" if row else word
            if row and text_width(font, candidate) > 370:
                wrapped.append((row, color))
                row = word
            else:
                row = candidate
        wrapped.append((row, color))
    lines = wrapped
    width = max(text_width(font, text) for text, _ in lines) + 24
    height = 12 + 20 * len(lines)
    if left_of is not None and left + width > WIDTH - 8:
        left = left_of - width
    left = max(8, min(left, WIDTH - width - 8))
    top = max(8, min(top, HEIGHT - height - 8))
    rect = (left, top, width, height)
    draw_ui_rect(rect, (16, 28, 41, 249))
    draw_ui_rect(rect, (109, 139, 165, 255), filled=False)
    for row, (text, color) in enumerate(lines):
        font.draw(left + 12, HEIGHT - 1 - (top + 16 + row * 20), text, color)


def champion_shop_rects(count):
    width, gap = 140, 8
    row_width = width * count + gap * max(0, count - 1)
    left = (WIDTH - row_width) // 2
    return [(left + index * (width + gap), 329, width, 181) for index in range(count)]


def draw_shop_button(rect, text, font, mouse, *, enabled=True):
    left, top, width, height = rect
    active = enabled and rect_contains(rect, *mouse)
    border = (232, 199, 137) if enabled else (95, 111, 132)
    draw_ui_rect(rect, (98, 74, 47, 255) if active else (35, 47, 61, 255))
    draw_ui_rect(rect, (*border, 255), filled=False)
    draw_centered_text(font, text, left + width // 2, top + height // 2, border)


def draw_champion_shop(user, portraits, definitions, fonts, *, mouse, notice=""):
    title_font, label_font = fonts
    panel = (24, 252, 752, 320)
    ink = (244, 235, 217)
    gold = (239, 200, 117)
    draw_ui_rect((0, 0, WIDTH, HEIGHT), (7, 12, 22, 138))
    draw_ui_rect((24, 258, 752, 320), (4, 8, 16, 168))
    draw_ui_rect(panel, (18, 29, 45, 255))
    draw_ui_rect(panel, (134, 112, 80, 255), filled=False)
    draw_ui_rect((24, 252, 752, 3), (*gold, 255))
    title_font.draw(38, HEIGHT - 1 - 279, "동료 상점", ink)
    draw_ui_rect((178, 264, 197, 30), (35, 52, 67, 255))
    xp_status = f"{user.xp_to_next_level} XP 남음" if user.xp_to_next_level else "최대"
    draw_centered_text(label_font, f"레벨 {user.level} · {xp_status}", 276, 279, (197, 222, 240))
    if notice:
        draw_centered_text(label_font, notice, 513, 279, gold)
    draw_ui_rect((638, 264, 124, 30), (53, 45, 39, 255))
    draw_centered_text(label_font, f"{user.money} 골드", 700, 279, gold)
    odds_text = "   ".join(f"{tier}코스트 {odds}%" for tier, odds in enumerate(user.available_shop_odds, 1) if odds)
    if odds_text:
        draw_centered_text(label_font, odds_text, WIDTH // 2, 310, (173, 191, 208))

    footer = "같은 동료 3장으로 2성"
    for index, (rect, character) in enumerate(
        zip(champion_shop_rects(len(user.champion_shop)), user.champion_shop)
    ):
        left, top, width, height = rect
        center = left + width // 2
        draw_ui_rect(rect, (31, 44, 60, 255))
        if character is None:
            draw_ui_rect(rect, (76, 91, 107, 255), filled=False)
            draw_centered_text(label_font, "구매 완료", center, top + height // 2, (155, 176, 194))
            continue

        price = champion_shop_price(character)
        tier = SHOP_PRICE_COLORS.get(price, gold)
        affordable = user.can_buy_champion(index)
        hovered = rect_contains(rect, *mouse)
        draw_ui_rect(rect, (*(gold if affordable and hovered else tier), 255), filled=False)
        if hovered:
            traits = champion_synergies(character.profile)
            if traits:
                footer = "시너지 " + " · ".join(SYNERGIES[key].name for key in traits)
        draw_ui_rect((left + 1, top + 1, width - 2, 3), (*tier, 255))
        portrait = portraits[character.profile]
        portrait.opacify(1.0)
        portrait.draw(center, HEIGHT - 1 - (top + 70), 128, 128)
        two_stars = character.star_level == 2
        draw_ui_rect((left + 95, top + 12, 34, 23), (17, 25, 37, 238))
        price_text = "완료" if two_stars else str(price)
        draw_centered_text(label_font, price_text, left + 112, top + 23,
                           tier if affordable or two_stars else (243, 147, 133))

        definition = definitions[character.profile.split("-", 1)[1]]
        draw_centered_text(label_font, definition["name"], center, top + 148, ink)
        if two_stars:
            progress = "2성 · 스킬 2 해금" if character.is_skill_unlocked(2) else f'{definition["class"]} · 2성'
        else:
            progress = f'{definition["class"]} · {character.champion_copies}/3'
        draw_centered_text(label_font, progress, center, top + 169, gold if two_stars else (173, 191, 208))

    refresh_cost = CHAMPION_SHOP_REFRESH_COST
    draw_shop_button(SHOP_REFRESH_RECT, f"리롤 · {refresh_cost} 골드", label_font, mouse,
                     enabled=user.can_refresh_champion_shop())
    draw_shop_button(SHOP_XP_RECT, f"XP +{SHOP_XP_AMOUNT} · {SHOP_XP_PRICE} 골드", label_font, mouse,
                     enabled=user.can_buy_shop_xp())
    draw_centered_text(label_font, footer, 487, 539, (173, 191, 208))
    draw_shop_button(SHOP_CONTINUE_RECT, "약도로", label_font, mouse)


REWARD_GOLD_RECT = (96, 190, 296, 128)
REWARD_VOUCHER_RECT = (408, 190, 296, 128)
REWARD_ICONS = {
    "gold": (
        ("......ddddddd.....", "....ddllllllhdd...", "...dlhhhhhhhmddd..",
         "...dlhmmmmmmhmd...", "...dlhmlllmmhmd...", "...dlhmldlmmhmd...",
         "...dmmhllllmmdd...", "...dsmhhhhhhmdd...", "...ddssmmmdddd....",
         "..ddlddddddhhddd..", ".dlhllllllllhhmdd.", ".dshhhhhhhhhhmddd.",
         ".dslhlmmmmllmdd...", "..dsssmmmmdddd....", "....ddddddd......."),
        {"d": (82, 53, 44), "s": (166, 92, 48), "m": (207, 133, 56),
         "h": (246, 189, 84), "l": (255, 224, 142)},
    ),
    "voucher": (
        ("............dddd..", "........ddddhhldd.", "....ddddhhllllhdd.",
         "..ddhlllhhmmmhld..", ".dhlhhhhhmmmhhmdd.", "ddllhhhmmbmhhdhhdd",
         "dmmhhhmmbbbhmddd..", ".ddmhmmmbmbmhmmd..", "..dmmhmhhmhhhddd..",
         ".ddmhhlllmmdd.....", "..dmmhhmddd.......", "...dddddd........."),
        {"d": (29, 79, 94), "m": (56, 136, 142), "h": (111, 209, 186),
         "l": (173, 239, 210), "b": (255, 230, 153)},
    ),
}


def reward_action_at(x, y):
    if rect_contains(REWARD_VOUCHER_RECT, x, y):
        return "voucher"
    if rect_contains(SHOP_CONTINUE_RECT, x, y):
        return "route"
    return None


def _draw_reward_icon(key, x, y):
    sprite, palette = REWARD_ICONS[key]
    renderer = open_canvas.__globals__["renderer"]
    for symbol, color in palette.items():
        tiles = [pico2d.SDL_Rect(x + column * 4, y + row * 4, 4, 4)
                 for row, line in enumerate(sprite)
                 for column, pixel in enumerate(line) if pixel == symbol]
        blocks = (pico2d.SDL_Rect * len(tiles))(*tiles)
        pico2d.SDL_SetRenderDrawColor(renderer, *color, 255)
        pico2d.SDL_RenderFillRects(renderer, blocks, len(blocks))


def draw_battle_rewards(user, fonts, *, mouse):
    title_font, label_font = fonts
    gold = (243, 199, 115)
    mint = (145, 231, 207)
    ink = (244, 235, 217)
    panel = (72, 124, 656, 216)
    draw_ui_rect((0, 0, WIDTH, HEIGHT), (7, 12, 22, 174))
    draw_ui_rect((76, 130, 656, 216), (4, 8, 16, 155))
    draw_ui_rect(panel, (18, 29, 45, 255))
    draw_ui_rect(panel, (134, 112, 80, 255), filled=False)
    draw_ui_rect((72, 124, 656, 3), (*gold, 255))
    title_font.draw(96, HEIGHT - 1 - 155, "스테이지 클리어", ink)
    draw_ui_rect((545, 139, 159, 32), (53, 45, 39, 255))
    draw_centered_text(label_font, f"보유 {user.money} 골드", 625, 155, gold)

    hovered = rect_contains(REWARD_VOUCHER_RECT, *mouse)
    draw_ui_rect(REWARD_GOLD_RECT, (44, 39, 41, 255))
    draw_ui_rect(REWARD_GOLD_RECT, (127, 98, 64, 255), filled=False)
    draw_ui_rect(REWARD_VOUCHER_RECT, (32, 78, 80, 255) if hovered else (25, 52, 62, 255))
    draw_ui_rect(REWARD_VOUCHER_RECT, (*(mint if hovered else (79, 173, 164)), 255), filled=False)
    draw_ui_rect((409, 191, 294, 3), (*(mint if hovered else (79, 173, 164)), 255))
    _draw_reward_icon("gold", 116, 224)
    _draw_reward_icon("voucher", 428, 229)
    title_font.draw(201, HEIGHT - 1 - 237, f"+{CHAMPION_CLEAR_GOLD} 골드", gold)
    label_font.draw(202, HEIGHT - 1 - 278, "지급 완료", (210, 183, 138))
    title_font.draw(513, HEIGHT - 1 - 237, "동료 선택권", ink)
    draw_ui_rect((658, 198, 36, 22), (15, 40, 48, 255))
    draw_centered_text(label_font, "×1", 676, 209, mint)
    label_font.draw(514, HEIGHT - 1 - 278, "동료 상점 열기", mint)
    for row, offset in enumerate((0, 2, 4, 2, 0)):
        draw_ui_rect((666 + offset, 273 + row * 2, 2, 2), (*mint, 255))

    draw_shop_button(SHOP_CONTINUE_RECT, "약도로", label_font, mouse)


def battle_synergy_rects(counts):
    active = (key for key in SYNERGIES if counts.get(key, 0) >= PASSIVE_THRESHOLD)
    return {key: (16, 124 + index * 52, 44, 44) for index, key in enumerate(active)}


def battle_synergy_at(characters, x, y):
    counts = synergy_counts(characters)
    return next((key for key, rect in battle_synergy_rects(counts).items()
                 if counts[key] >= SKILL_THRESHOLD and rect_contains(rect, x, y)), None)


def draw_synergy_symbol(key, left, top, color):
    pixels = [pico2d.SDL_Rect(left + column * 2, top + row * 2, 2, 2)
              for row, line in enumerate(SYNERGY_SYMBOLS[key])
              for column, pixel in enumerate(line) if pixel == "#"]
    blocks = (pico2d.SDL_Rect * len(pixels))(*pixels)
    renderer = open_canvas.__globals__["renderer"]
    pico2d.SDL_SetRenderDrawColor(renderer, *color, 255)
    pico2d.SDL_RenderFillRects(renderer, blocks, len(blocks))


def draw_battle_synergies(characters, combat, font, *, mouse):
    counts = synergy_counts(characters)
    tooltip = None
    gold = (255, 212, 122)
    for key, rect in battle_synergy_rects(counts).items():
        trait = SYNERGIES[key]
        count = counts[key]
        used = key in combat.synergy_skills_used
        ready = count >= SKILL_THRESHOLD and not used
        accent = SYNERGY_COLORS[key]
        left, top, width, height = rect
        hovered = rect_contains(rect, *mouse)
        draw_ui_rect((left + 2, top + 3, width, height), (5, 11, 18, 160))
        draw_ui_rect(rect, (52, 55, 51, 255) if ready and hovered else (25, 39, 54, 250))
        draw_ui_rect(rect, (*(gold if ready else accent), 255), filled=False)
        if ready:
            draw_ui_rect((left + 3, top + 2, width - 6, 2), (*gold, 255))
        draw_synergy_symbol(key, left + 8, top + 8, accent)
        draw_ui_rect((left + 27, top + 27, 17, 17), (12, 22, 32, 255))
        draw_centered_text(font, str(count), left + 35, top + 35, gold if ready else accent)

        if hovered:
            if used:
                status = f"{trait.skill_name} 사용 완료"
            elif ready:
                status = f"클릭 · {trait.skill_name}"
            else:
                status = f"{SKILL_THRESHOLD}명 배치 시 {trait.skill_name}"
            lines = [(f"{trait.name} {count}/{SKILL_THRESHOLD}", accent),
                     (trait.bonus_label, (220, 231, 240)),
                     (status, gold if ready else (171, 193, 212))]
            if ready:
                lines.append((trait.skill_description, (220, 231, 240)))
            tooltip = (left + width + 8, top, lines)

    if tooltip:
        draw_battle_tooltip(font, *tooltip)


def deployed_character_at(x, y, characters):
    """Pick the frontmost visible body, then its standing tile (mouse coordinates)."""
    deployed = [character for character in characters
                if character.deployed and tuple(character.pos) in dungeon.battle_cells]
    deployed.sort(key=lambda character: dungeon.battle_cells[tuple(character.pos)]["canvas_center"][1],
                  reverse=True)
    for character in deployed:
        cell = dungeon.battle_cells[tuple(character.pos)]
        center_x, foot_y = cell["canvas_center"]
        foot_y += cell["surface_rect"][3] * CHARACTER_FOOT_OFFSET
        size = dungeon.battle_grid["cell_size"][0] * cell.get("perspective_scale", 1.0)
        if (center_x - size * .55 <= x <= center_x + size * .55
                and foot_y - size * 1.5 <= y <= foot_y + size * .08):
            return character
    pos = dungeon.cell_at(x, y)
    return next((character for character in deployed if tuple(character.pos) == pos), None)


def _tile_surface(cell):
    if polygon := cell.get("surface_polygon"):
        return polygon
    left, top, width, height = cell["surface_rect"]
    return [(left, top), (left + width, top),
            (left + width, top + height), (left, top + height)]


def _range_texture_quad(renderer, polygon, texture, *, restore=False):
    index_type = pico2d.SDL_RenderGeometry.argtypes[4]._type_
    indices = (index_type * 6)(0, 1, 2, 0, 2, 3)
    uvs = [(x / WIDTH, y / HEIGHT) for x, y in polygon] if restore else ((0, 0), (1, 0), (1, 1), (0, 1))
    vertices = (pico2d.SDL_Vertex * 4)(*(
        pico2d.SDL_Vertex(pico2d.SDL_FPoint(*point), pico2d.SDL_Color(255, 255, 255, 255),
                          pico2d.SDL_FPoint(*uv))
        for point, uv in zip(polygon, uvs)
    ))
    if pico2d.SDL_RenderGeometry(renderer, texture, vertices, 4, indices, 6) != 0:
        raise RuntimeError("Cannot draw the character's attack range")


def _restore_raised_terrain(renderer, positions=(), overlay=None):
    # The scene is one baked image. Restore its raised geometry over ground effects.
    for position, cell in sorted(dungeon.battle_cells.items(), key=lambda entry: (-entry[0][1], entry[0][0])):
        if cell.get("visual_elevation", 0) <= 0:
            continue
        for face in sorted(cell.get("vertical_faces", []), key=lambda face: face["side"] == "front"):
            _range_texture_quad(renderer, face["polygon"], dungeon.dungeon_map.texture, restore=True)
        polygon = _tile_surface(cell)
        _range_texture_quad(renderer, polygon, dungeon.dungeon_map.texture, restore=True)
        if position in positions:
            _range_texture_quad(renderer, polygon, overlay.texture)


def draw_attack_range(character, overlay, *, pos=None, direction=None):
    """Project the actual attack cells onto each tile's visible top surface."""
    renderer = open_canvas.__globals__["renderer"]
    positions = character.attack_cells(pos=pos, direction=direction)
    displayed = sorted(positions & dungeon.battle_cells.keys(), key=lambda p: (-p[1], p[0]))
    for position in displayed:
        cell = dungeon.battle_cells[position]
        if cell.get("visual_elevation", 0) <= 0:
            _range_texture_quad(renderer, _tile_surface(cell), overlay.texture)
    _restore_raised_terrain(renderer, positions, overlay)
    return displayed


def _draw_skill_ranges(characters, combat, now, *, tile_polygon, ground_position):
    drawn = False
    for character in characters:
        cells, added = character.extended_attack_range()
        if added:
            draw_skill_cells(cells, tile_polygon=tile_polygon, added=added, style="support")
            drawn = True
    for area in combat.impact_areas:
        progress = (now - area.started_at) / area.duration
        if not 0 <= progress < 1:
            continue
        if area.cells:
            draw_skill_cells(area.cells, tile_polygon=tile_polygon, progress=progress)
            draw_skill_ground_art(area.skill_id, area.cells, area.direction, progress, tile_polygon=tile_polygon)
        elif area.center is not None:
            draw_skill_radius(area.center, area.radius, screen_position=ground_position, progress=progress)
        drawn = True
    return drawn


def _draw_skill_hits(effects, now, *, position_on_map):
    latest = {}
    for effect in effects:
        if effect.skill_slot != 2 or effect.target is None or effect.damage <= 0:
            continue
        age = now - (effect.started_at + effect.visual_delay)
        if 0 <= age < SKILL_HIT_CONFIRM_SECONDS:
            key = id(effect.target)
            if key not in latest or age < latest[key][0]:
                latest[key] = age, effect
    for age, effect in latest.values():
        target = effect.target
        alive = target.hp > 0 and not target.reachedGoal
        foot = position_on_map(target.pos if alive else effect.pos)
        draw_skill_hit_confirm(*_monster_foot(target, foot), age / SKILL_HIT_CONFIRM_SECONDS)


def _monster_tile_polygon(position):
    cell = dungeon.battle_cells.get(position)
    if cell is not None and cell["walkable"]:
        return _tile_surface(cell)


def _boss_tile_polygon(position):
    cell = dungeon.battle_cells.get(position)
    if cell is not None and cell["tileType"] in dungeon.DEPLOYABLE_TILES:
        return _tile_surface(cell)


def _finishing_skill_effects(combat, now):
    return any(now < area.started_at + area.duration for area in combat.impact_areas) or any(
        effect.skill_slot == 2 and effect.damage > 0
        and now < effect.started_at + effect.visual_delay + SKILL_HIT_CONFIRM_SECONDS
        for effect in combat.effects
    )


def draw_battle_ui(panel, digits, cards, *, cost, defense_points, remaining_enemies, selected=None):
    size, spacing, first_x = card_layout(len(cards))
    for index, (portrait, character) in enumerate(cards):
        available = (character.hp > 0 and cost >= character.cost and not character.deployed
                     and character.redeploy_remaining() <= 0)
        portrait.opacify(1.0 if available and character is not selected else 0.5)
        portrait.draw(first_x + spacing * index, CARD_Y, size, size)
        portrait.opacify(1.0)
    if len(cards) <= 8:
        panel.draw(WIDTH // 2, HEIGHT // 2)
    else:
        # The original HUD contains eight baked card frames. Reuse its first
        # frame for each compact card, keeping the counters and cost panel fixed.
        panel.clip_draw(0, 80, WIDTH, HEIGHT - 80, WIDTH / 2, (HEIGHT + 80) / 2)
        panel.clip_draw(680, 0, 120, 80, 740, 40)
        for index in range(len(cards)):
            panel.clip_draw(188, 8, 61, 62, first_x + spacing * index, CARD_Y, size + 5, size + 6)

    draw_number(digits, remaining_enemies, 388, 570, 16)
    draw_number(digits, defense_points, 488, 570, 16)
    draw_number(digits, cost, 774, 40, 17)
    for index, (_, character) in enumerate(cards):
        center = first_x + spacing * index
        draw_number(digits, character.cost, center + size / 2 - 4, CARD_Y + size / 2 - 10, 9 * size / CARD_SIZE)
        if character.star_level == 2:
            top = HEIGHT - 1 - (CARD_Y + size / 2) + 3
            for x in (center - size / 2 + 5, center - size / 2 + 12):
                draw_ui_rect((x + 2, top, 1, 5), (248, 209, 110, 255))
                draw_ui_rect((x, top + 2, 5, 1), (248, 209, 110, 255))
        remaining = character.redeploy_remaining()
        if remaining > 0:
            bar_width = size - 8
            draw_ui_rect((center - bar_width / 2, HEIGHT - 1 - 49, bar_width, 28), (17, 23, 29, 225))
            number = ceil(remaining)
            draw_number(digits, number, center + len(str(number)) * 7, CARD_Y - 5, 14)
            draw_ui_rect((center - bar_width / 2, HEIGHT - 1 - 18, bar_width, 3), (60, 70, 78, 255))
            fraction = min(1.0, remaining / max(0.001, character.redeployDelay))
            draw_ui_rect((center - bar_width / 2, HEIGHT - 1 - 18, bar_width * fraction, 3), (213, 167, 112, 255))
        if character is selected:
            half = size / 2 + 1
            draw_rectangle(center - half, CARD_Y - half, center + half, CARD_Y + half, 234, 202, 130)


def load_character_sprites(characters):
    sprites = {}
    for character in characters:
        name = character.profile.split("-", 1)[1]
        attack = json.loads(
            (dungeon.METADATA_DIRECTORY / f"character/sprites/{name}.json").read_text(encoding="utf-8")
        )
        idle_name = attack.get("idle_animation_id", name)
        idle = json.loads(
            (dungeon.METADATA_DIRECTORY / f"character/idle/{idle_name}.json").read_text(encoding="utf-8")
        )
        sprite = {
            "pivot": idle["pivot"], "fps": idle["fps"],
            "side_facing": attack.get("side_facing", "right"),
        }
        side_key = attack.get("direction_aliases", {}).get("right", "right")
        motions = {"idle": idle["animations"], "attack": attack["directional_attack_sheets"]}
        for state, directions in motions.items():
            sprite[state] = {}
            for view, key in (("front", "front"), ("back", "back"), ("side", side_key)):
                motion = directions[key]
                path = dungeon.GAME_DIRECTORY / motion["file"]
                if state == "attack" and not attack.get("native_pixel_art"):
                    authored = pixel_asset(path.with_name("attack-motion-sheet.png"))
                    if authored.is_file():
                        path = authored
                sprite[state][view] = motion, load_battle_sprite(path, prefer_sd=True)
        if name == "swordsman":
            side_file = Path(sprite["attack"]["side"][0]["file"])
            sprite["sword_dance_side"] = load_battle_sprite(
                dungeon.GAME_DIRECTORY / side_file.with_name("attack-motion-sheet-sword-dance.png")
            )
        sprites[character.profile] = sprite
    return sprites


def draw_character(character, sprites, x, y, opacity=1.0, *, cell=None, direction=None, scale=None,
                   skill_motion=None, skill_origins=None):
    sprite = sprites[character.profile]
    direction = character.direction if direction is None else direction
    animation = {"down": "front", "up": "back", "left": "side", "right": "side"}[direction]
    idle = sprite["idle"][animation]
    attack = sprite["attack"][animation]
    state, frame = character.sprite_frame(len(idle[0]["frames"]), len(attack[0]["frames"]), sprite["fps"])
    pose = None
    if skill_motion is not None:
        pose = sample_skill_pose(
            skill_motion_style(skill_motion.skill_id), skill_motion.progress,
            mode=skill_motion.mode, direction=direction,
            hit_phase=character.attack_hit_phase, release_phase=skill_motion.release_phase,
            alternate=skill_motion.alternate,
        )
        if pose is not None:
            state = pose.action
            count = len((attack if state == "attack" else idle)[0]["frames"])
            frame = min(count - 1, int(count * pose.frame))
    motion, sheet = attack if state == "attack" else idle
    if (state == "attack" and animation == "side" and skill_motion is not None
            and skill_motion.skill_id == "sword-dance"):
        sheet = sprite["sword_dance_side"]
    rect = motion["frames"][frame]["pico2d_rect"]
    width, height = rect[2:]
    pivot_x, pivot_y = sprite["pivot"]
    flip = animation == "side" and direction != sprite["side_facing"]
    if flip:
        pivot_x = width - pivot_x
    if scale is None:
        perspective = cell.get("perspective_scale", 1.0) if cell is not None else 1.0
        scale = CHARACTER_SCALE * dungeon.battle_grid["cell_size"][0] / 64 * perspective
    if cell is not None:
        y -= cell["surface_rect"][3] * CHARACTER_FOOT_OFFSET
    center_x = (width / 2 - pivot_x) * scale
    center_y = (pivot_y - height / 2) * scale
    dest_x, dest_y, angle = x, y, 0.0
    if pose is not None:
        angle = pose.angle
        # Rotate the whole connected sprite around its feet rather than around the atlas center.
        center_x, center_y = (center_x * cos(angle) - center_y * sin(angle),
                              center_x * sin(angle) + center_y * cos(angle))
        dest_x += round(pose.offset_x * 2 * scale)
        dest_y += round(pose.offset_y * 2 * scale)

    if skill_motion is not None:
        effect = (x, y, 2 * scale, direction, skill_motion.skill_id, skill_motion.progress)
        options = dict(phase=skill_motion.mode, release=skill_motion.release_phase or character.attack_hit_phase,
                       alternate=skill_motion.alternate, pose=pose, attack_frame=frame if state == "attack" else None)
        draw_skill_two_motion(*effect, **options, behind=True)

    sheet.opacify(opacity)
    try:
        if flip or angle:
            sheet.clip_composite_draw(*rect, angle, "h" if flip else "",
                                      dest_x + center_x, dest_y + center_y, width * scale, height * scale)
        else:
            sheet.clip_draw(*rect, dest_x + center_x, dest_y + center_y, width * scale, height * scale)
    finally:
        sheet.opacify(1.0)
    if skill_motion is not None:
        draw_skill_two_motion(*effect, **options)
        if skill_origins is not None:
            skill_origins.append((effect, options))


def load_monster_sprites():
    metadata = dungeon.MONSTER_MOTION
    sprites = {}
    loaded_sheets = {}
    for profile, motion in metadata["monsters"].items():
        paths = {state: motion[f"{state}_sheet"] for state in ("walk", "attack")}
        if path := motion.get("boss_skill_sheet"):
            paths["boss_skill"] = path
        for state in ("detached_walk", "detached_attack"):
            if path := motion.get(f"{state}_sheet"):
                paths[state] = path
        for path in paths.values():
            if path not in loaded_sheets:
                loaded_sheets[path] = load_battle_sprite(dungeon.GAME_DIRECTORY / path)
        sprites[profile] = {
            "frame_size": metadata["frame_size"], "columns": metadata["columns"],
            "frame_count": metadata["frame_count"], "pivot": metadata["pivot"],
            "fps": {state: motion[f"{state}_fps"] for state in ("walk", "attack")},
            "sheets": {state: loaded_sheets[path] for state, path in paths.items()},
        }
    return sprites


def ground_screen_position(pos):
    """Project a continuous logical position onto the ground plane."""
    grid = dungeon.battle_grid
    projection = grid["projection"]
    column, row = pos[0], -pos[1]
    taper = 1 / projection["back_scale"] - 1
    depth = (row + 0.5) / grid["rows"]
    perspective = 1 / (1 + taper * (1 - depth))
    x = projection["center_x"] + (column + 0.5 - grid["columns"] / 2) * grid["cell_size"][0] * perspective
    y = projection["top"] + projection["height"] * depth * perspective
    top_depth, bottom_depth = row / grid["rows"], (row + 1) / grid["rows"]
    tile_height = projection["height"] * (
        bottom_depth / (1 + taper * (1 - bottom_depth))
        - top_depth / (1 + taper * (1 - top_depth))
    )
    return x, HEIGHT - y, perspective, tile_height


def _ground_effect_position(pos):
    x, y, scale, _ = ground_screen_position(pos)
    return x, y - 1, scale


def monster_screen_position(monster):
    return ground_screen_position(monster.pos)


def _monster_foot(monster, foot, *, ground=False):
    x, y, scale = foot
    side = monster.split_side
    lift = FLIGHT_LIFT if monster.airborne and not ground else 0
    return x + side * 19 * scale, y + (side * 5 + lift) * scale, scale


def monster_effect_position(monster):
    return _monster_foot(monster, attack_effect_screen_position(monster.pos))


def attack_effect_screen_position(pos, *, elevated=False):
    """Return the unit's foot position and projected scale for battle visuals."""
    if elevated:
        cell = dungeon.battle_cells.get(tuple(pos))
        if cell is not None:
            x, y = cell["pico2d_center"]
            scale = dungeon.battle_grid["cell_size"][0] / 64 * cell.get("perspective_scale", 1.0)
            return x, y - cell["surface_rect"][3] * CHARACTER_FOOT_OFFSET, scale
    x, y, perspective, tile_height = ground_screen_position(pos)
    return (x, y - tile_height * CHARACTER_FOOT_OFFSET,
            dungeon.battle_grid["cell_size"][0] / 64 * perspective)


def draw_monster(monster, sprites, *, foot=None, pose=None, detached=False):
    sprite = sprites[monster.profile]
    if pose is not None and pose.frame is not None and pose.sheet in sprite["sheets"]:
        sheet = sprite["sheets"][pose.sheet]
        frame = pose.frame
    else:
        state = f"detached_{monster.state}" if detached else monster.state
        sheet = sprite["sheets"].get(state, sprite["sheets"][monster.state])
        frame = monster.motion_frame(sprite["frame_count"], sprite["fps"][monster.state])
    width, height = sprite["frame_size"]
    left = frame % sprite["columns"] * width
    bottom = sheet.h - (frame // sprite["columns"] + 1) * height
    pivot_x, pivot_y = sprite["pivot"]
    facing = monster.direction if pose is None or pose.facing is None else pose.facing
    if facing == "left":
        pivot_x = width - pivot_x
    x, y, scale = monster_effect_position(monster) if foot is None else _monster_foot(monster, foot)
    if pose is not None and (pose.point is not None or pose.flight is not None):
        x, y, scale = attack_effect_screen_position(monster.pos if pose.point is None else pose.point)
        flight = monster.airborne if pose.flight is None else pose.flight
        y += FLIGHT_LIFT * flight * scale
    scale *= CHARACTER_SCALE
    x += (width / 2 - pivot_x) * scale
    y += (pivot_y - height / 2) * scale
    opacity = 1.0 if pose is None else pose.opacity
    sheet.opacify(opacity)
    if facing == "left":
        sheet.clip_composite_draw(left, bottom, width, height, 0, "h", x, y, width * scale, height * scale)
    else:
        sheet.clip_draw(left, bottom, width, height, x, y, width * scale, height * scale)
    if opacity < 1.0:
        sheet.opacify(1.0)


def draw_unit_bars(unit, *, foot=None):
    """Keep resource bars anchored to each unit's feet, separate from its motion."""
    is_monster = unit.race == "monster"
    if foot is not None:
        x, y, perspective = _monster_foot(unit, foot) if is_monster else foot
        foot_y = HEIGHT - 1 - y
    elif is_monster:
        x, y, perspective, tile_height = monster_screen_position(unit)
        foot_y = HEIGHT - 1 - y + tile_height * CHARACTER_FOOT_OFFSET
        if unit.split_side or unit.airborne:
            x, y, _ = monster_effect_position(unit)
            foot_y = HEIGHT - 1 - y
    else:
        cell = dungeon.battle_cells[tuple(unit.pos)]
        x, foot_y = cell["canvas_center"]
        perspective = cell.get("perspective_scale", 1.0)
        foot_y += cell["surface_rect"][3] * CHARACTER_FOOT_OFFSET
    width = max(28, round(UNIT_BAR_WIDTH * perspective))
    if is_monster and unit.split_side:
        width = max(16, round(width * .63))
    left, top = round(x - width / 2), round(foot_y + 4)

    def bar(y, height, value, maximum, color):
        ratio = min(1.0, max(0.0, value / maximum)) if maximum > 0 else 0.0
        draw_ui_rect((left, y, width, height), (15, 23, 30, 235))
        filled = round(width * ratio)
        if filled > 0:
            draw_ui_rect((left, y, filled, height), color)

    hp_color = (224, 92, 81, 255) if is_monster else (91, 200, 135, 255)
    bar(top, HP_BAR_HEIGHT, unit.hp, unit.maxHp, hp_color)
    if is_monster and unit.hit_armor > 0:
        armor_y = top + HP_BAR_HEIGHT + 2
        draw_ui_rect((left - 1, armor_y - 1, width + 2, 6), (28, 19, 40, 245))
        for index in range(unit.max_hit_armor):
            x1 = left + index * width // unit.max_hit_armor
            x2 = left + (index + 1) * width // unit.max_hit_armor
            pip_width = max(1, x2 - x1 - 1)
            active = index < unit.hit_armor
            draw_ui_rect((x1, armor_y, pip_width, 4), (157, 101, 217, 255) if active else (65, 47, 80, 255))
            if active:
                draw_ui_rect((x1, armor_y, pip_width, 1), (223, 182, 255, 255))
    elif not is_monster:
        bar(top + HP_BAR_HEIGHT + 2, MP_BAR_HEIGHT, unit.mp, unit.maxMp, (87, 171, 230, 255))


def draw_monster_splits(bursts, now):
    for pos, started_at in bursts:
        progress = (now - started_at) / MONSTER_SPLIT_SECONDS
        x, y, scale = attack_effect_screen_position(pos)
        opacity = round(235 * (1 - progress))
        for side in (-1, 1):
            for reach, lift, color in ((19, 13, (186, 225, 114)), (31, 6, (107, 180, 103)),
                                        (26, 20, (255, 221, 134)), (41, 9, (152, 210, 103))):
                px = x + side * (3 + reach * progress) * scale
                py = HEIGHT - 1 - y - (5 + lift * (1 - (2 * progress - 1) ** 2)) * scale
                size = max(1, round((3 - 1.5 * progress) * scale))
                draw_ui_rect((px, py, size, size), (*color, opacity))
                draw_ui_rect((px - side * size, py + size, size, 1), (*color, opacity // 2))


def draw_region_route_details(region, visited, cleared, font, title_font, notice):
    if region == dungeon.CASTLE_REGION:
        title, completion = "03  마왕성", "마왕성 공략 완료"
        accent, muted = (245, 216, 196), (179, 153, 153)
    else:
        title, completion = "02  숲", "숲 탐험 완료"
        accent, muted = (227, 241, 211), (173, 195, 169)
    title_font.draw(30, HEIGHT - 47, title, accent)
    visible = dungeon.visible_rooms(visited, cleared)
    for number, room in enumerate(dungeon.route_rooms):
        if number in visible and room.title:
            claimed = room.map_type == dungeon.MapType.TREASURE and number in visited
            color = muted if number in cleared or claimed else accent
            draw_centered_text(font, room.title, room.left + dungeon.ROOM_SIZE // 2,
                               room.top + dungeon.ROOM_SIZE + 20, color)
    if not notice and dungeon.route_boss_cleared(cleared):
        notice = completion
    if notice:
        draw_centered_text(font, notice, WIDTH // 2, 440, accent)


def draw_lab_arena(renderer, lab, sprites, monster_sprites):
    left, top, width, height = LAB_ARENA_RECT
    tile_width, tile_height = 57, 42
    shades = ((42, 57, 70, 255), (39, 54, 66, 255), (37, 51, 64, 255))

    def position_on_map(pos, *, elevated=False):
        x = left + width / 2 + (pos[0] - 3) * tile_width
        foot_y = top + height - 23 - (pos[1] + .5) * tile_height
        return x, HEIGHT - 1 - foot_y, 1.05

    def tile_polygon(pos):
        if pos not in lab.ground_cells:
            return None
        x, y, _ = position_on_map(pos)
        left_edge, right_edge = x - tile_width / 2, x + tile_width / 2
        top_edge = HEIGHT - 1 - y - tile_height / 2
        bottom_edge = top_edge + tile_height
        return ((left_edge, top_edge), (right_edge, top_edge),
                (right_edge, bottom_edge), (left_edge, bottom_edge))

    clip = pico2d.SDL_Rect(*LAB_ARENA_RECT)
    pico2d.SDL_RenderSetClipRect(renderer, clip)
    try:
        _, skill_added = lab.player.extended_attack_range()
        attack_cells = lab.player.attack_cells() - skill_added
        player_cell = tuple(lab.player.pos)
        for col, row in lab.ground_cells:
            x, y, _ = position_on_map((col, row))
            top_left = (round(x - tile_width / 2), round(HEIGHT - 1 - y - tile_height / 2))
            rect = (*top_left, tile_width - 2, tile_height - 2)
            in_range = (col, row) in attack_cells
            stone = (70, 66, 52, 255) if in_range else shades[(col + row * 2) % len(shades)]
            draw_ui_rect(rect, stone)
            draw_ui_rect((rect[0] + 2, rect[1] + 2, rect[2] - 4, 1),
                         (125, 105, 73, 255) if in_range else (70, 87, 99, 255))
            if (col, row) == player_cell:
                draw_ui_rect(rect, (127, 207, 189, 255), filled=False)

        combat = lab.combat
        _draw_skill_ranges(lab.characters, combat, lab.time, tile_polygon=tile_polygon,
                           ground_position=position_on_map)
        units = sorted((*lab.characters, *lab.monsters),
                       key=lambda unit: (getattr(unit, "airborne", False), -position_on_map(unit.pos)[1]))
        for unit in units:
            draw_contact_shadow(renderer, *position_on_map(unit.pos))

        def monster_position(monster):
            return _monster_foot(monster, position_on_map(monster.pos))

        draw_attack_effects(combat.projectiles, combat.effects, lab.time, position_on_map=position_on_map,
                            monster_position=monster_position, behind_units=True)
        draw_skill_source_events(combat.effects, lab.time, position_on_map=position_on_map,
                                 monster_position=monster_position, behind_units=True)
        skill_origins = []
        for unit in units:
            foot = position_on_map(unit.pos)
            if unit.race == "monster":
                draw_monster(unit, monster_sprites, foot=foot)
            else:
                x, y, scale = foot
                draw_character(unit, sprites, x, y, scale=CHARACTER_SCALE * scale,
                               skill_motion=combat.skill_motion(unit, lab.time), skill_origins=skill_origins)
        draw_attack_effects(combat.projectiles, combat.effects, lab.time, position_on_map=position_on_map,
                            monster_position=monster_position)
        draw_skill_auras(combat.skill_auras(lab.characters, lab.time), lab.time, position_on_map=position_on_map)
        draw_skill_source_events(combat.effects, lab.time, position_on_map=position_on_map,
                                 monster_position=monster_position)
        for effect, options in skill_origins:
            draw_skill_two_motion(*effect, **options, source_only=True)
        _draw_skill_hits(combat.effects, lab.time, position_on_map=position_on_map)
        for unit in units:
            draw_unit_bars(unit, foot=position_on_map(unit.pos))
    finally:
        pico2d.SDL_RenderSetClipRect(renderer, None)


def direction_selector_center(cell):
    """Place the control around the character, clear of the HUD and screen edges."""
    x, y = cell["canvas_center"]
    tile_size = dungeon.battle_grid["cell_size"][0] * cell.get("perspective_scale", 1.0)
    y += cell["surface_rect"][3] * CHARACTER_FOOT_OFFSET - tile_size * 0.55
    radius = DIRECTION_SIZE / 2
    return max(radius + 4, min(WIDTH - radius - 4, x)), max(radius + 60, min(HEIGHT - 78 - radius, y))


def direction_at(x, y, center):
    dx, dy = x - center[0], y - center[1]
    if dx * dx + dy * dy < DIRECTION_DEAD_ZONE ** 2:
        return None
    if abs(dx) >= abs(dy):
        return "right" if dx > 0 else "left"
    return "down" if dy > 0 else "up"


def draw_placement_tiles(characters, hovered, character, *, only_hovered=False):
    for pos, cell in dungeon.battle_cells.items():
        if only_hovered and pos != hovered:
            continue
        available = dungeon.can_place(pos, characters, character)
        if not available and pos != hovered:
            continue
        color = (114, 163, 146) if available else (213, 96, 89)
        if pos == hovered and available:
            color = (234, 202, 130)
        polygon = cell.get("pico2d_surface_polygon")
        if polygon is None:
            left, bottom, width, height = cell["pico2d_surface_rect"]
            polygon = [(left, bottom + height), (left + width, bottom + height),
                       (left + width, bottom), (left, bottom)]
        center_x, center_y = cell["pico2d_center"]
        for inset in ((0.92, 0.86) if pos == hovered else (0.92,)):
            points = [(center_x + (x - center_x) * inset, center_y + (y - center_y) * inset)
                      for x, y in polygon]
            for index, (x, y) in enumerate(points):
                next_x, next_y = points[(index + 1) % len(points)]
                draw_line(x, y, next_x, next_y, *color)


def main():
    user = User(hp=3, scene=0)
    user.character = [
        Player(
            profile=name, cost=price, allowedTiles=DEPLOYMENT_TILES[name].copy(),
            **({"attackSpeed": 1, "damage": 10, "hp": 100} | DEFENDER_BASE_STATS.get(name, {})
               | GUARD_BASE_STATS.get(name, {})),
        )
        for name, price in DEPLOYMENT_COSTS.items()
    ]
    title_image = None
    route_image = None
    hud_panel = None
    hud_digits = None
    range_overlay = None
    portraits = {}
    battle_cards = []
    shop_fonts = []
    shop_notice = ""
    formation_font = None
    formation = FormationScreen()
    lab = None
    lab_screen = None
    lab_frame_time = 0.0
    lab_sprites = {}
    skill_icons = {}
    sprites = {}
    monster_sprites = {}
    monsters = []
    cave_patterns = CaveBossPatterns()
    boss_phases = BossPhases()
    forest_patterns = ForestBossPatterns()
    combat = PlayerCombat(cave_patterns=cave_patterns, boss_phases=boss_phases,
                          forest_patterns=forest_patterns)
    boss_damage_tiles = set()
    boss_ground_tiles = set()
    forest_boss_branches = ()
    pending_monsters = deque()
    monster_spawn_points = ([], [])
    monster_spawn_numbers = [0, 0]
    remaining_to_defeat = None
    direction_images = {}
    dragged_character = None
    inspected_character = None
    pending_pos = None
    selected_direction = None
    direction_dragging = False
    mouse_x, mouse_y = 0, 0
    visited_rooms = set()
    region = dungeon.CAVE_REGION
    route_notice = ""
    split_bursts = []
    battle_time = 0.0
    previous_frame_time = 0.0
    skill_notice = None

    def end_battle(*, cleared):
        nonlocal shop_notice, dragged_character, inspected_character, pending_pos
        nonlocal selected_direction, direction_dragging, remaining_to_defeat, skill_notice
        user.finish_battle(cleared)
        shop_notice = ""
        skill_notice = None
        dragged_character = None
        inspected_character = None
        pending_pos = None
        selected_direction = None
        direction_dragging = False
        remaining_to_defeat = None
        if cleared:
            audio.finish_combat()
        else:
            audio.leave_combat()
        combat.clear()
        monsters.clear()
        split_bursts.clear()
        pending_monsters.clear()
        for points in monster_spawn_points:
            points.clear()
        dungeon.clear_map()

    open_canvas(WIDTH, HEIGHT)
    presenter = None
    audio = None
    music = None
    try:
        canvas = open_canvas.__globals__
        window, renderer = canvas["window"], canvas["renderer"]
        presenter = PixelPresenter(renderer, WIDTH, HEIGHT)
        audio = CombatAudio()
        music = BackgroundMusic()
        title_image = load_pixel_image(TITLE_PATH)
        hud_panel = load_pixel_image(UI_DIRECTORY / "battle-hud.png")
        hud_digits = load_pixel_image(UI_DIRECTORY / "battle-hud-digits.png")
        range_overlay = load_pixel_image(RANGE_OVERLAY_PATH)
        direction_images = {
            direction: load_pixel_image(DIRECTION_DIRECTORY / f"direction-{direction}.png")
            for direction in ("idle", "up", "down", "left", "right")
        }
        for character in user.character:
            profile = PROFILE_DIRECTORY / character.profile / "skill/profile"
            illustration = pixel_asset(profile / "shop-portrait.png")
            portraits[character.profile] = load_pixel_image(
                illustration if illustration.is_file() else profile / "deployment-square.png"
            )
        definitions = load_character_definitions()
        skill_icons = load_skill_icons(user.character, definitions)
        font_path = Path(pico2d.__file__).with_name("data") / "ConsolaMalgun.ttf"
        for size in (30, 16):
            shop_fonts.append(pico2d.load_font(str(font_path), size))
        formation_font = pico2d.load_font(str(font_path), 13)
        music.update("route")
        while True:
            # Account for elapsed time before input changes the selection speed.
            if lab is not None:
                frame_now = monotonic()
                lab.update(min(frame_now - lab_frame_time, 0.1))
                lab_frame_time = frame_now
            elif user.scene == 2:
                frame_now = monotonic()
                selecting = dragged_character is not None or inspected_character is not None
                speed = TIME_SCALE * (DRAG_TIME_SCALE if selecting else 1.0)
                delta_time = (frame_now - previous_frame_time) * speed
                previous_frame_time = frame_now
                battle_time += delta_time
                user.update_battle(battle_time)
                while pending_monsters and monster_spawn_points[0] and battle_time >= pending_monsters[0][0]:
                    spawn_at, profile, hp = pending_monsters.popleft()
                    flies = profile in dungeon.AIRBORNE_STATS
                    available_spawns = monster_spawn_points[flies]
                    start = available_spawns[monster_spawn_numbers[flies] % len(available_spawns)]
                    monster = dungeon.spawn_monster(profile, start, now=spawn_at, hp=hp)
                    if monster is not None:
                        monsters.append(monster)
                    monster_spawn_numbers[flies] += 1
                ground_characters = [
                    character for character in user.character
                    if dungeon.battle_cells.get(tuple(character.pos), {}).get("tileType") == dungeon.TileType.GROUND
                ]
                cave_patterns.update(monsters, user.character, battle_time, damage_tiles=boss_damage_tiles,
                                     ground_tiles=boss_ground_tiles)
                summons = forest_patterns.update(monsters, user.character, battle_time,
                                                 damage_tiles=boss_damage_tiles, ground_tiles=boss_ground_tiles,
                                                 branch_paths=forest_boss_branches)
                monsters.extend(summons)
                if remaining_to_defeat is not None:
                    remaining_to_defeat += len(summons)
                update_monsters(monsters, user.character, battle_time, blockers=ground_characters)
                if inspected_character is not None and not inspected_character.deployed:
                    inspected_character = None

            for event in get_events():
                if event.type == SDL_QUIT:
                    return
                if event.type == SDL_KEYDOWN and event.key == SDLK_F11:
                    fullscreen = pico2d.SDL_GetWindowFlags(window) & pico2d.SDL_WINDOW_FULLSCREEN
                    set_fullscreen(window, not fullscreen)
                    continue
                if lab is not None:
                    if event.type in (SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN):
                        mouse_x, mouse_y = event.x, event.y
                    action = None
                    if event.type == SDL_KEYDOWN:
                        action = lab_screen.key(lab, event.key)
                    elif event.type == SDL_MOUSEBUTTONDOWN and event.button == SDL_BUTTON_LEFT:
                        action = lab_screen.click(lab, mouse_x, mouse_y)
                    elif event.type == SDL_MOUSEWHEEL:
                        lab_screen.scroll(lab, event.y)
                    if action == "exit":
                        lab = lab_screen = None
                        lab_sprites.clear()
                    continue
                if user.scene in (0, 1):
                    if event.type in (SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN):
                        mouse_x, mouse_y = event.x, event.y
                    entry_rect = LAB_ENTRY_RECT if user.scene == 0 else LAB_ROUTE_RECT
                    open_lab = (
                        event.type == SDL_KEYDOWN and event.key == SDLK_F2
                        or event.type == SDL_MOUSEBUTTONDOWN and event.button == SDL_BUTTON_LEFT
                        and rect_contains(entry_rect, event.x, event.y)
                    )
                    if open_lab:
                        lab = CombatLab(user.character)
                        lab_screen = CombatLabScreen()
                        lab_frame_time = monotonic()
                        if not monster_sprites:
                            monster_sprites = load_monster_sprites()
                        continue
                if user.scene == FORMATION_SCENE:
                    if event.type in (SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN):
                        mouse_x, mouse_y = event.x, event.y
                    if event.type == SDL_KEYDOWN:
                        if event.key == SDLK_ESCAPE:
                            user.close_formation()
                        elif event.key == SDLK_RETURN:
                            formation.confirm(user)
                    elif event.type == SDL_MOUSEBUTTONDOWN and event.button == SDL_BUTTON_LEFT:
                        formation.click(user, mouse_x, mouse_y)
                    continue
                if user.scene == BATTLE_REWARD_SCENE:
                    if event.type in (SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN):
                        mouse_x, mouse_y = event.x, event.y
                    if event.type == SDL_KEYDOWN:
                        if event.key == SDLK_ESCAPE:
                            user.close_battle_rewards()
                        elif event.key in (SDLK_RETURN, SDLK_SPACE):
                            user.open_champion_shop()
                    elif event.type == SDL_MOUSEBUTTONDOWN and event.button == SDL_BUTTON_LEFT:
                        action = reward_action_at(mouse_x, mouse_y)
                        if action == "voucher":
                            user.open_champion_shop()
                        elif action == "route":
                            user.close_battle_rewards()
                    continue
                if user.scene == CHAMPION_SHOP_SCENE:
                    if event.type in (SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN):
                        mouse_x, mouse_y = event.x, event.y
                    if event.type == SDL_KEYDOWN and event.key in (SDLK_RETURN, SDLK_SPACE, SDLK_ESCAPE):
                        user.close_champion_shop()
                    elif event.type == SDL_MOUSEBUTTONDOWN and event.button == SDL_BUTTON_LEFT:
                        if rect_contains(SHOP_CONTINUE_RECT, mouse_x, mouse_y):
                            user.close_champion_shop()
                        elif rect_contains(SHOP_REFRESH_RECT, mouse_x, mouse_y):
                            if user.refresh_champion_shop():
                                shop_notice = "동료 후보 리롤 완료"
                            elif user.money < CHAMPION_SHOP_REFRESH_COST:
                                shop_notice = f"리롤에 {CHAMPION_SHOP_REFRESH_COST} 골드 필요"
                            else:
                                shop_notice = "새 후보가 없습니다"
                        elif rect_contains(SHOP_XP_RECT, mouse_x, mouse_y):
                            previous_level = user.level
                            if user.buy_shop_xp():
                                shop_notice = (f"레벨 {user.level} 달성" if user.level > previous_level
                                               else f"경험치 +{SHOP_XP_AMOUNT}")
                        else:
                            for index, rect in enumerate(champion_shop_rects(len(user.champion_shop))):
                                if rect_contains(rect, mouse_x, mouse_y):
                                    champion = user.champion_shop[index]
                                    if champion is not None and user.buy_champion(index):
                                        name = definitions[champion.profile.split("-", 1)[1]]["name"]
                                        if champion.star_level == 2:
                                            progress = "2성 · 스킬 2 해금" if champion.is_skill_unlocked(2) else "2성 달성"
                                        else:
                                            progress = f"{champion.champion_copies}/3"
                                        shop_notice = f"{name} {progress}"
                                    break
                    continue
                if event.type == SDL_KEYDOWN:
                    if event.key == SDLK_ESCAPE and dragged_character is not None:
                        dragged_character = None
                        pending_pos = None
                        selected_direction = None
                        direction_dragging = False
                        continue
                    if event.key == SDLK_ESCAPE and inspected_character is not None:
                        inspected_character = None
                        continue
                    if (
                        user.scene == 2
                        and event.key in (SDLK_ESCAPE, SDLK_q)
                    ):
                        end_battle(cleared=event.key == SDLK_q)
                        continue
                    if event.key == SDLK_ESCAPE:
                        return
                if user.scene == 0 and event.type in (SDL_KEYDOWN, SDL_MOUSEBUTTONDOWN):
                    route_image = dungeon.load_route()
                    title_image = None
                    user.scene = 1
                elif user.scene == 1 and event.type in (SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN):
                    mouse_x, mouse_y = event.x, event.y
                    if event.type != SDL_MOUSEBUTTONDOWN or event.button != SDL_BUTTON_LEFT:
                        continue
                    if rect_contains(ROUTE_FORMATION_RECT, mouse_x, mouse_y):
                        if user.open_formation():
                            formation = FormationScreen()
                        continue
                    room_number = dungeon.room_at(event.x, event.y)
                    if room_number not in dungeon.visible_rooms(visited_rooms, user.pos):
                        continue

                    room = dungeon.route_rooms[room_number]
                    if (
                        room.map_type in (dungeon.MapType.BATTLE, dungeon.MapType.BOSS)
                        and room_number not in user.pos
                    ):
                        dungeon.load_map(room.map_index, map_kind=room.map_type, region=room.region)
                        boss_ground_tiles = {pos for pos, cell in dungeon.battle_cells.items()
                                             if cell["walkable"] and cell["tileType"] == dungeon.TileType.GROUND}
                        boss_damage_tiles = {pos for pos, cell in dungeon.battle_cells.items()
                                             if cell["tileType"] in dungeon.DEPLOYABLE_TILES}
                        forest_boss_branches = (dungeon.forest_boss_branch_paths()
                                                if room.region == dungeon.FOREST_REGION else ())
                        if not monster_sprites:
                            monster_sprites = load_monster_sprites()
                        battle_time = 0.0
                        previous_frame_time = monotonic()
                        user.begin_battle(room_number, battle_time)
                        route_notice = ""
                        party = user.battle_party
                        sprites = {member.profile: sprites[member.profile] for member in party if member.profile in sprites}
                        sprites.update(load_character_sprites(member for member in party if member.profile not in sprites))
                        battle_cards = [(portraits[member.profile], member) for member in party]
                        combat.clear()
                        inspected_character = None
                        monsters.clear()
                        pending_monsters = deque(dungeon.monster_spawn_schedule(room))
                        remaining_to_defeat = len(pending_monsters) or None
                        monster_spawn_points = (dungeon.monster_spawns(), dungeon.airborne_spawns())
                        monster_spawn_numbers[:] = [0, 0]
                    elif room.map_type in (
                        dungeon.MapType.START,
                        dungeon.MapType.SHOP,
                        dungeon.MapType.TREASURE,
                    ):
                        if (region == dungeon.CASTLE_REGION and room.map_type == dungeon.MapType.TREASURE
                                and room_number not in visited_rooms):
                            user.money += dungeon.CASTLE_TREASURE_GOLD
                            route_notice = f"{room.title}  +{dungeon.CASTLE_TREASURE_GOLD} 골드"
                        visited_rooms.add(room_number)
                elif user.scene == 2:
                    if event.type in (SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN, SDL_MOUSEBUTTONUP):
                        mouse_x, mouse_y = event.x, event.y
                    if event.type == SDL_MOUSEBUTTONDOWN:
                        if event.button == SDL_BUTTON_LEFT and dragged_character is None:
                            synergy = battle_synergy_at(user.character, mouse_x, mouse_y)
                            if synergy is not None:
                                combat.use_synergy_skill(synergy, user.character, monsters, battle_time)
                                continue
                        if event.button == SDL_BUTTON_RIGHT:
                            dragged_character = None
                            inspected_character = None
                            pending_pos = None
                            selected_direction = None
                            direction_dragging = False
                        elif (event.button == SDL_BUTTON_LEFT and inspected_character is not None
                              and dragged_character is None
                              and any(rect_contains(rect, mouse_x, mouse_y)
                                      for rect in character_action_rects(inspected_character).values())):
                            action = character_action_at(inspected_character, mouse_x, mouse_y)
                            if action == "withdraw":
                                if user.withdraw_character(inspected_character, battle_time):
                                    combat.forget_character_skills(inspected_character)
                                    for monster in monsters:
                                        if monster.blockedBy is inspected_character:
                                            monster.release_block(battle_time)
                                    inspected_character = None
                                    skill_notice = None
                            else:
                                activated = False
                                if action is None:
                                    message = ("두 번째 스킬은 2성에서 해금됩니다"
                                               if character_skill(inspected_character.profile, 2)
                                               else "두 번째 스킬은 준비 중입니다")
                                else:
                                    slot = int(action[-1])
                                    spec = character_skill(inspected_character.profile, slot)
                                    if spec is None:
                                        continue
                                    if inspected_character.mp < spec.mp_cost:
                                        message = f"MP {spec.mp_cost} 필요"
                                    else:
                                        options = {}
                                        if spec.effect in ("gravity-pull", "chain-surge"):
                                            options["ground_cells"] = {
                                                tile for tile, cell in dungeon.battle_cells.items()
                                                if cell["tileType"] == dungeon.TileType.GROUND and cell["walkable"]
                                            }
                                        activated = combat.use_character_skill(
                                            inspected_character, slot, user.character, monsters, battle_time,
                                            **options,
                                        )
                                        if activated:
                                            name = character_skill_name(inspected_character, slot, definitions)
                                            message = f"{name} 발동"
                                        else:
                                            message = "스킬 발동 조건이 맞지 않습니다"
                                skill_notice = (message, activated, battle_time + 0.5)
                            continue
                        elif event.button == SDL_BUTTON_LEFT and pending_pos is not None:
                            center = direction_selector_center(dungeon.battle_cells[pending_pos])
                            if (mouse_x - center[0]) ** 2 + (mouse_y - center[1]) ** 2 <= (DIRECTION_SIZE / 2) ** 2:
                                direction_dragging = True
                                selected_direction = direction_at(mouse_x, mouse_y, center)
                        elif event.button == SDL_BUTTON_LEFT and dragged_character is None:
                            character = card_at(mouse_x, mouse_y, battle_cards)
                            if character is not None:
                                inspected_character = None
                                if user.can_deploy(character):
                                    dragged_character = character
                            else:
                                inspected_character = deployed_character_at(mouse_x, mouse_y, user.character)
                    elif event.type == SDL_MOUSEMOTION and direction_dragging:
                        center = direction_selector_center(dungeon.battle_cells[pending_pos])
                        selected_direction = direction_at(mouse_x, mouse_y, center)
                    elif event.type == SDL_MOUSEBUTTONUP and event.button == SDL_BUTTON_LEFT:
                        if pending_pos is not None:
                            if direction_dragging:
                                center = direction_selector_center(dungeon.battle_cells[pending_pos])
                                selected_direction = direction_at(mouse_x, mouse_y, center)
                                direction_dragging = False
                                if selected_direction is not None:
                                    if SDL_GetKeyboardFocus() and dungeon.can_place(pending_pos, user.character, dragged_character):
                                        user.deploy_character(dragged_character, pending_pos, battle_time, direction=selected_direction)
                                    inspected_character = None
                                    dragged_character = None
                                    pending_pos = None
                                    selected_direction = None
                        elif dragged_character is not None:
                            pos = dungeon.cell_at(mouse_x, mouse_y)
                            if dungeon.can_place(pos, user.character, dragged_character):
                                pending_pos = pos
                                selected_direction = None
                                direction_dragging = False
                            else:
                                dragged_character = None

            if not SDL_GetKeyboardFocus():
                dragged_character = None
                inspected_character = None
                pending_pos = None
                selected_direction = None
                direction_dragging = False

            if user.scene == 2:
                combat.update(user.character, monsters, battle_time)
                audio.update(combat, battle_time)
                children = split_defeated_monsters(monsters, battle_time)
                split_bursts[:] = [(pos, started_at) for pos, started_at in split_bursts
                                    if battle_time - started_at < MONSTER_SPLIT_SECONDS]
                split_bursts.extend((tuple(child.pos), battle_time) for child in children if child.split_side < 0)
                children.extend(boss_phases.split_defeated(monsters, battle_time, route_for=dungeon.forest_split_routes))
                if remaining_to_defeat is not None:
                    # Escaped monsters leave the board without counting as defeats.
                    remaining_to_defeat -= sum(monster.hp <= 0 and not monster.reachedGoal for monster in monsters)
                    remaining_to_defeat += len(children)
                monsters[:] = [monster for monster in monsters if not monster.reachedGoal and monster.hp > 0]
                monsters.extend(children)
                if (remaining_to_defeat == 0 and not pending_monsters
                        and not any(event.kind == "forest-split" for event in boss_phases.visuals(battle_time))
                        and not any(event.kind == "warden-fist-break" for event in forest_patterns.visuals(battle_time))
                        and not _finishing_skill_effects(combat, battle_time)):
                    end_battle(cleared=True)
                elif remaining_to_defeat and not (pending_monsters or monsters):
                    end_battle(cleared=False)
                    route_notice = "몬스터가 거점에 도달했습니다. 다시 도전할 수 있습니다."

            next_region = dungeon.NEXT_REGION.get(region)
            if user.scene == 1 and next_region is not None and dungeon.route_boss_cleared(user.pos):
                route_image = dungeon.load_region_route(next_region)
                region = next_region
                user.pos.clear()
                visited_rooms.clear()
                visited_rooms.add(dungeon.START_ROOM_NUMBER)

            if lab is not None:
                audio.update(lab.combat, lab.time, session=lab.player)
                music.update("battle", practice=True)
            elif user.scene != 2:
                audio.leave_combat()
                music.update("route")
            else:
                room = dungeon.route_rooms[user.battle_room]
                music.update("boss" if room.map_type == dungeon.MapType.BOSS else "battle")

            presenter.begin_frame()
            if lab is not None:
                members = {member.profile: member for member in lab.characters}
                if lab_sprites.keys() != members.keys():
                    preloaded = sprites | lab_sprites
                    lab_sprites = {profile: preloaded[profile] for profile in members if profile in preloaded}
                    preloaded.clear()
                    lab_sprites.update(load_character_sprites(member for profile, member in members.items()
                                                              if profile not in lab_sprites))
                lab_screen.draw(
                    lab, portraits, definitions, (*shop_fonts, formation_font), mouse=(mouse_x, mouse_y),
                    draw_arena=lambda: draw_lab_arena(renderer, lab, lab_sprites, monster_sprites),
                )
            elif user.scene == 0:
                title_image.draw(WIDTH // 2, HEIGHT // 2, WIDTH, HEIGHT)
                draw_lab_entry(shop_fonts[1], (mouse_x, mouse_y))
            elif user.scene == 1:
                dungeon.draw_route(route_image, visited_rooms, user.pos)
                if region in dungeon.REGION_ENCOUNTERS:
                    draw_region_route_details(region, visited_rooms, user.pos, shop_fonts[1], shop_fonts[0], route_notice)
                elif route_notice:
                    draw_centered_text(shop_fonts[1], route_notice, WIDTH // 2, 547, (224, 233, 241))
                draw_route_formation_button(user, shop_fonts[1], (mouse_x, mouse_y))
                draw_lab_entry(shop_fonts[1], (mouse_x, mouse_y), route=True)
            elif user.scene == FORMATION_SCENE:
                formation.draw(user, portraits, skill_icons, definitions, (*shop_fonts, formation_font),
                               mouse=(mouse_x, mouse_y))
            elif user.scene == BATTLE_REWARD_SCENE:
                dungeon.draw_route(route_image, visited_rooms, user.pos)
                draw_battle_rewards(user, shop_fonts, mouse=(mouse_x, mouse_y))
            elif user.scene == CHAMPION_SHOP_SCENE:
                dungeon.draw_route(route_image, visited_rooms, user.pos)
                draw_champion_shop(user, portraits, definitions, shop_fonts,
                                   mouse=(mouse_x, mouse_y), notice=shop_notice)
            elif user.scene == 2:
                dungeon.dungeon_map.draw(WIDTH // 2, HEIGHT // 2)
                boss_events = (*cave_patterns.visuals(battle_time), *boss_phases.visuals(battle_time),
                               *forest_patterns.visuals(battle_time))
                detached_bosses = {id(monster) for monster in monsters if forest_patterns.is_detached(monster)}
                boss_poses = {id(event.monster): pose for event in boss_events
                              if (pose := boss_pose(event, battle_time, detached=id(event.monster) in detached_bosses))
                              is not None}
                deployed = [character for character in user.character if character.deployed]
                hovered = dungeon.cell_at(mouse_x, mouse_y)
                preview_cells = ()
                if dragged_character is not None:
                    if pending_pos is not None and dungeon.can_place(pending_pos, user.character, dragged_character):
                        preview_cells = draw_attack_range(
                            dragged_character, range_overlay, pos=pending_pos, direction=selected_direction)
                    draw_placement_tiles(
                        user.character, pending_pos if pending_pos is not None else hovered,
                        dragged_character,
                        only_hovered=pending_pos is not None,
                    )
                elif inspected_character is not None and inspected_character.deployed:
                    preview_cells = draw_attack_range(inspected_character, range_overlay)
                if _draw_skill_ranges(deployed, combat, battle_time, tile_polygon=_monster_tile_polygon,
                                      ground_position=_ground_effect_position):
                    _restore_raised_terrain(renderer, preview_cells, range_overlay)
                units = [
                    (dungeon.battle_cells[tuple(character.pos)]["pico2d_center"][1], character)
                    for character in deployed
                ]
                units.extend((monster_screen_position(monster)[1], monster) for monster in monsters)
                ordered_units = sorted(units, key=lambda entry: (getattr(entry[1], "airborne", False), -entry[0]))
                pico2d.SDL_SetRenderDrawBlendMode(renderer, pico2d.SDL_BLENDMODE_BLEND)
                draw_boss_effects(renderer, boss_events, battle_time, tile_polygon=_boss_tile_polygon,
                                  position_on_map=attack_effect_screen_position, monster_position=monster_effect_position,
                                  behind_units=True)
                for _, unit in ordered_units:
                    pose = boss_poses.get(id(unit))
                    point = pose.point if pose is not None and pose.point is not None else unit.pos
                    foot = (_monster_foot(unit, attack_effect_screen_position(point), ground=True)
                            if unit.race == "monster"
                            else attack_effect_screen_position(unit.pos, elevated=True))
                    wide_shadow = unit.profile in ("ancient-guardian", "forest-split-boss") or unit.profile in dungeon.CAVE_BOSS_HP
                    draw_contact_shadow(renderer, *foot, wide=wide_shadow)
                draw_attack_effects(
                    combat.projectiles, combat.effects, battle_time,
                    position_on_map=attack_effect_screen_position,
                    monster_position=monster_effect_position,
                    behind_units=True,
                )
                draw_skill_source_events(combat.effects, battle_time, position_on_map=attack_effect_screen_position,
                                         monster_position=monster_effect_position, behind_units=True)
                skill_origins = []
                for event in boss_events:
                    if event.kind in ("forest-split", "warden-fist-break") and id(event.monster) in boss_poses:
                        draw_monster(event.monster, monster_sprites, pose=boss_poses[id(event.monster)])
                    echo = antler_echo_pose(event, battle_time)
                    if echo is not None:
                        draw_monster(event.monster, monster_sprites, pose=echo)
                for _, unit in ordered_units:
                    if unit.race == "monster":
                        draw_monster(unit, monster_sprites, pose=boss_poses.get(id(unit)),
                                     detached=id(unit) in detached_bosses)
                    else:
                        cell = dungeon.battle_cells[tuple(unit.pos)]
                        x, y = cell["pico2d_center"]
                        draw_character(unit, sprites, x, y, cell=cell,
                                       skill_motion=combat.skill_motion(unit, battle_time), skill_origins=skill_origins)
                draw_attack_effects(
                    combat.projectiles, combat.effects, battle_time,
                    position_on_map=attack_effect_screen_position,
                    monster_position=monster_effect_position,
                )
                draw_skill_auras(combat.skill_auras(deployed, battle_time), battle_time,
                                 position_on_map=attack_effect_screen_position)
                draw_skill_source_events(combat.effects, battle_time, position_on_map=attack_effect_screen_position,
                                         monster_position=monster_effect_position)
                for effect, options in skill_origins:
                    draw_skill_two_motion(*effect, **options, source_only=True)
                draw_monster_splits(split_bursts, battle_time)
                draw_boss_effects(renderer, boss_events, battle_time, tile_polygon=_boss_tile_polygon,
                                  position_on_map=attack_effect_screen_position, monster_position=monster_effect_position)
                _draw_skill_hits(combat.effects, battle_time, position_on_map=attack_effect_screen_position)
                for _, unit in ordered_units:
                    draw_unit_bars(unit)
                draw_battle_ui(
                    hud_panel, hud_digits, battle_cards,
                    cost=user.cost,
                    defense_points=user.hp,
                    remaining_enemies=len(monsters) + len(pending_monsters),
                    selected=dragged_character or inspected_character,
                )
                battle_room = dungeon.route_rooms[user.battle_room]
                has_room_title = bool(battle_room.title) and (
                    region in dungeon.REGION_ENCOUNTERS or battle_room.map_type == dungeon.MapType.BOSS
                )
                if has_room_title:
                    color = (245, 216, 196) if region == dungeon.CASTLE_REGION else (232, 239, 209)
                    shop_fonts[1].draw(24, HEIGHT - 43, battle_room.title, color)
                    if region == dungeon.CASTLE_REGION:
                        formation_font.draw(24, HEIGHT - 64, "보라색 칸은 남은 방어막 타수", (219, 184, 251))
                if any(profile in dungeon.AIRBORNE_STATS for profile in battle_room.monsters):
                    hint_y = 84 if region == dungeon.CASTLE_REGION else 65 if has_room_title else 43
                    formation_font.draw(24, HEIGHT - hint_y, "공중 적 · 원거리 요격", (183, 224, 246))
                if inspected_character is not None and inspected_character.deployed:
                    draw_character_actions(inspected_character, skill_icons, shop_fonts[1], definitions,
                                           mouse=(mouse_x, mouse_y))
                if dragged_character is not None:
                    if pending_pos is not None:
                        cell = dungeon.battle_cells[pending_pos]
                        x, y = cell["pico2d_center"]
                        center_x, center_y = direction_selector_center(cell)
                        direction_images[selected_direction or "idle"].draw(
                            center_x, HEIGHT - 1 - center_y, DIRECTION_SIZE, DIRECTION_SIZE,
                        )
                    elif dungeon.can_place(hovered, user.character, dragged_character):
                        cell = dungeon.battle_cells[hovered]
                        x, y = cell["pico2d_center"]
                    else:
                        cell = None
                        x, y = mouse_x, HEIGHT - 1 - mouse_y
                    draw_character(
                        dragged_character, sprites, x, y, opacity=0.85 if pending_pos is not None else 0.65,
                        cell=cell, direction=selected_direction,
                    )
                draw_battle_synergies(user.character, combat, shop_fonts[1], mouse=(mouse_x, mouse_y))
                if skill_notice is not None and battle_time < skill_notice[2]:
                    message, activated, _ = skill_notice
                    font = shop_fonts[1]
                    width = text_width(font, message) + 24
                    rect = ((WIDTH - width) // 2, 60, width, 30)
                    ink = (182, 238, 192) if activated else (250, 204, 146)
                    draw_ui_rect(rect, (16, 28, 41, 246))
                    draw_ui_rect(rect, (*ink, 255), filled=False)
                    draw_centered_text(font, message, WIDTH // 2, rect[1] + 15, ink)
            presenter.present()
            delay(1 / 60)
    finally:
        title_image = None
        route_image = None
        hud_panel = None
        hud_digits = None
        range_overlay = None
        portraits.clear()
        battle_cards.clear()
        for font in shop_fonts:
            pico2d.TTF_CloseFont(font.font)
        if formation_font is not None:
            pico2d.TTF_CloseFont(formation_font.font)
        skill_icons.clear()
        lab_sprites.clear()
        sprites.clear()
        monster_sprites.clear()
        combat.clear()
        monsters.clear()
        pending_monsters.clear()
        direction_images.clear()
        release_skill_vfx()
        dungeon.clear_map()
        dungeon.route_cover = None
        if presenter is not None:
            presenter.close()
        if music is not None:
            music.close()
        if audio is not None:
            audio.close()
        close_canvas()


if __name__ == "__main__":
    main()
