import json
from collections import deque
from dataclasses import replace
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
    SDLK_TAB,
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
from attack_effects import draw_attack_effects, draw_contact_shadow, draw_hostile_projectiles, draw_skill_auras
from background_music import BackgroundMusic
from battle_flow_ui import VICTORY_SECONDS, battle_flow_action_at, draw_battle_controls, draw_next_threat, draw_victory
from battle_lighting import BattleLighting
from battle_reward_ui import RewardPresentation, draw_battle_rewards
from boss_effects import draw_boss_effects, draw_boss_immunity_ribbon
from boss_motion import antler_echo_pose, boss_pose
from boss_patterns import CaveBossPatterns
from boss_phases import CASTLE_OVERLORD, FOREST_BOSS_FAST, FOREST_BOSS_HEAVY, BossPhases
from castle_boss_patterns import CastleBossPatterns
from character import DEPLOYMENT_COSTS, campaign_player
from character_skills import character_skill
from coin_exchange_ui import draw_coin_exchange, exchange_action_at
from combat_audio import CombatAudio
from combat_lab import CombatLab
from combat_lab_ui import (
    FACING_KEYS, LAB_ARENA_RECT, LAB_ENTRY_RECT, LAB_TILE_SIZE, CombatLabScreen, draw_lab_entry,
    lab_cell_at, lab_cell_center,
)
from display_font import load_ui_font
from enemy_route_ui import ENEMY_LANE_TOGGLE_RECT, draw_enemy_lane_toggle, draw_enemy_lanes, prepare_enemy_lanes
from expedition_fortune import MAX_LIGHT
from expedition_node_ui import draw_expedition_node, expedition_action_at
from expedition_nodes import apply_expedition_choice, choice_unavailable
from formation_ui import FormationScreen
from forest_boss_patterns import ForestBossPatterns
from fortune_ui import coin_action, coin_action_at, coin_polarity, draw_coin_draw, draw_fortune_coin, draw_lantern
from monster import split_defeated_monsters, update_monsters
from operation_preview_ui import draw_operation_preview, operation_action_at, prepare_operation_lanes
from pixel_assets import battle_atlas, pixel_asset
from pixel_scale import PixelPresenter
from player_combat import PlayerCombat
from recruitment import roll_recruitment
from recruitment_ui import draw_recruitment, recruitment_action_at
from relic_ui import (
    draw_relic_screen, draw_relic_shop, relic_action_at, relic_page_count, relic_shop_action_at,
)
from relics import RELICS, roll_relics, stock_relic_shop
from route_ui import (
    LAB_ROUTE_RECT, ROUTE_FORMATION_RECT, ROUTE_FULLSCREEN_RECT, ROUTE_RELIC_RECT, draw_route_header, header_hint_at,
)
from skill_motion import sample_skill_pose, skill_motion_style
from skill_range_render import draw_skill_cells, draw_skill_hit_confirm, draw_skill_radius
from sniper_art import draw_sniper_field
from sniper_combat import BARRAGE_CORE_RADIUS, BARRAGE_RADIUS, barrage_center
from skill_vfx import (
    draw_skill_ground_art, draw_skill_radius_art, draw_skill_source_events, draw_skill_two_motion, release_skill_vfx,
)
from starter_selection_ui import draw_starter_selection, starter_action_at
from specialist_device_render import draw_device, draw_device_previews, release_device_images
from specialist_devices import DEVICE_EFFECTS, DEVICE_LABELS, TacticalDevice
from synergy import PASSIVE_THRESHOLD, SKILL_THRESHOLD, SYNERGIES, champion_synergies, synergy_counts
from ui_drawing import draw_centered_text, draw_ui_rect, rect_contains, text_width
from user import (
    BATTLE_REWARD_SCENE,
    COIN_EXCHANGE_SCENE,
    FORMATION_SCENE,
    OPERATION_PREVIEW_SCENE,
    RELIC_SCENE,
    STARTER_SELECTION_SCENE,
    User,
)


WIDTH = 800
HEIGHT = 600
DRAG_TIME_SCALE = 0.2  # Five times slower while placing or inspecting a character.
CHARACTER_SCALE = 0.5
CHARACTER_FOOT_OFFSET = 0.18  # Downward shift as a fraction of the projected tile height.
FLIGHT_LIFT = 18  # Logical display pixels above the ground route at base scale.
SKILL_HIT_CONFIRM_SECONDS = .24
BOSS_HALF_HEALTH_PROFILES = frozenset((*dungeon.CAVE_BOSS_HP, *dungeon.FOREST_BOSS_HP, CASTLE_OVERLORD))
BOSS_ESCAPE_PROFILES = BOSS_HALF_HEALTH_PROFILES | {FOREST_BOSS_FAST, FOREST_BOSS_HEAVY}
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
TITLE_START_RECT = (260, 492, 280, 75)
FULLSCREEN_RECT = (24, 26, 150, 42)
EXPEDITION_NODE_SCENE = 9
RECRUITMENT_SCENE = 10
REGION_COIN_SCENE = 11
UI_KEYS_BY_SCENE = {
    0: {SDLK_ESCAPE, SDLK_RETURN, SDLK_SPACE, SDLK_F2},
    1: {SDLK_ESCAPE, SDLK_F2},
    2: {SDLK_ESCAPE, SDLK_TAB, SDLK_q, SDLK_SPACE, pico2d.SDLK_t},
    OPERATION_PREVIEW_SCENE: {SDLK_ESCAPE, SDLK_RETURN, SDLK_SPACE},
    STARTER_SELECTION_SCENE: {SDLK_ESCAPE, SDLK_RETURN, SDLK_SPACE},
    FORMATION_SCENE: {SDLK_ESCAPE, SDLK_RETURN},
    BATTLE_REWARD_SCENE: {SDLK_ESCAPE, SDLK_RETURN, SDLK_SPACE},
    RELIC_SCENE: {SDLK_ESCAPE, pico2d.SDLK_LEFT, pico2d.SDLK_RIGHT},
}
LAB_UI_KEYS = FACING_KEYS.keys() | {
    SDLK_ESCAPE, SDLK_SPACE, pico2d.SDLK_1, pico2d.SDLK_2, pico2d.SDLK_r, pico2d.SDLK_p,
}
UI_DIRECTORY = ASSET_DIRECTORY / "etc/ui"
DIRECTION_DIRECTORY = ASSET_DIRECTORY / "etc/direction"
PROFILE_DIRECTORY = ASSET_DIRECTORY / "character/player/main"
RANGE_OVERLAY_PATH = ASSET_DIRECTORY / "map/stage/main/range-overlay.png"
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


def load_illustration(path):
    image = load_pixel_image(path)
    pico2d.SDL_SetTextureScaleMode(image.texture, pico2d.SDL_ScaleModeLinear)
    return image


def load_battle_sprite(path, *, prefer_sd=False):
    return load_pixel_image(battle_atlas(path, prefer_sd=prefer_sd))


def is_fullscreen(window):
    return bool(pico2d.SDL_GetWindowFlags(window) & pico2d.SDL_WINDOW_FULLSCREEN)


def set_fullscreen(window, enabled: bool):
    mode = pico2d.SDL_WINDOW_FULLSCREEN_DESKTOP if enabled else 0
    if pico2d.SDL_SetWindowFullscreen(window, mode) == 0:
        return True
    error = pico2d.SDL_GetError().decode("utf-8", errors="replace")
    print(f"Could not change fullscreen mode: {error}")
    return False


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


def draw_character_actions(character, skill_icons, font, definitions, *, mouse, barraging=False):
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
        stopping = barraging and spec is not None and spec.effect == "fixed-barrage"
        ready = spec is not None and not locked and (stopping or character.mp >= spec.mp_cost)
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
            label = "중지" if stopping else str(spec.mp_cost)
            draw_centered_text(font, label, left + width - 12, top + height - 9, mp_color)
            if spec.id == "nail-burst":
                charges = int(character.mp // spec.mp_cost)
                for index in range(3):
                    fill = gold if index < charges else (68, 83, 94, 255)
                    draw_ui_rect((left + 3 + index * 6, top + height - 7, 4, 4), fill)
            if hovered:
                requirement = "각성 후 해금" if locked else f"현재 MP {int(character.mp)}"
                tooltip = [
                    (character_skill_name(character, slot, definitions), gold[:3]),
                    (spec.detail, (220, 231, 240)),
                    ("다시 누르면 포격 중지" if stopping else f"{requirement} · 소모 MP {spec.mp_cost}", mp_color),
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


def draw_fullscreen_button(window, font, mouse):
    rect = FULLSCREEN_RECT
    left, top, width, height = rect
    active = rect_contains(rect, *mouse)
    border = (232, 199, 137)
    draw_ui_rect(rect, (98, 74, 47, 255) if active else (35, 47, 61, 255))
    draw_ui_rect(rect, (*border, 255), filled=False)
    label = "창 모드  F11" if is_fullscreen(window) else "전체 화면  F11"
    draw_centered_text(font, label, left + width // 2, top + height // 2, border)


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


def _range_texture_quad(renderer, polygon, texture, *, restore=False, tint=(255, 255, 255, 255)):
    index_type = pico2d.SDL_RenderGeometry.argtypes[4]._type_
    indices = (index_type * 6)(0, 1, 2, 0, 2, 3)
    uvs = [(x / WIDTH, y / HEIGHT) for x, y in polygon] if restore else ((0, 0), (1, 0), (1, 1), (0, 1))
    vertices = (pico2d.SDL_Vertex * 4)(*(
        pico2d.SDL_Vertex(pico2d.SDL_FPoint(*point), pico2d.SDL_Color(*tint),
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


def _draw_barrage_preview(caster, pos, direction, board, ground_position):
    if caster.profile != "48-fiammetta" or not caster.is_skill_unlocked(2) or direction is None:
        return
    center = barrage_center(pos, direction)
    if center in board:
        draw_skill_radius(center, BARRAGE_RADIUS, screen_position=ground_position, style="fixed-barrage")
        draw_skill_radius(center, BARRAGE_CORE_RADIUS, screen_position=ground_position, style="fixed-barrage")


def _draw_skill_ranges(characters, combat, now, *, tile_polygon, ground_position, airborne_only=None):
    drawn = False
    for character in characters:
        cells, added = character.extended_attack_range()
        if added:
            draw_skill_cells(cells, tile_polygon=tile_polygon, added=added, style="support")
            drawn = True
    for area in combat.impact_areas:
        if airborne_only is not None and (area.skill_id == "sword-rain") != airborne_only:
            continue
        progress = (now - area.started_at) / area.duration
        if not 0 <= progress < 1:
            continue
        style = area.skill_id
        if area.cells:
            draw_skill_cells(area.cells, tile_polygon=tile_polygon, progress=progress, style=style)
            draw_skill_ground_art(area.skill_id, area.cells, area.direction, progress, tile_polygon=tile_polygon)
        elif area.center is not None:
            draw_skill_radius(area.center, area.radius, screen_position=ground_position, progress=progress, style=style)
            draw_skill_radius_art(area.skill_id, area.center, area.radius, progress, ground_position=ground_position)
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


def _battle_tile_polygon(position):
    cell = dungeon.battle_cells.get(position)
    if cell is not None:
        return _tile_surface(cell)


def _boss_tile_polygon(position):
    cell = dungeon.battle_cells.get(position)
    if cell is not None and cell["tileType"] in dungeon.DEPLOYABLE_TILES:
        return _tile_surface(cell)


def _finishing_skill_effects(combat, now):
    return any(area.owner is None and now < area.started_at + area.duration for area in combat.impact_areas) or any(
        effect.skill_slot == 2 and effect.damage > 0
        and now < effect.started_at + effect.visual_delay + SKILL_HIT_CONFIRM_SECONDS
        for effect in combat.effects
    )


def _battle_result(user, monsters, pending_monsters):
    """Collect resolved enemies and return the clear flag once the battle is over."""
    escaped = [monster.profile for monster in monsters if monster.reachedGoal]
    if BOSS_ESCAPE_PROFILES.intersection(escaped):
        user.hp = 0
    elif escaped:
        user.take_defense_damage(len(escaped))
        if user.hp == 0:
            user.revive_defense()
    monsters[:] = [monster for monster in monsters if not monster.reachedGoal and monster.hp > 0]
    if user.hp == 0:
        return False
    if not (pending_monsters or monsters):
        return True
    return None


def _deployment_drum(character, monsters, now):
    x, y = character.pos
    triggered = False
    for monster in monsters:
        mx, my = monster.pos
        if (not monster.airborne and abs(mx - x) + abs(my - y) <= 1
                and monster.apply_stun(now, 1.5)):
            triggered = True
    return triggered


def draw_battle_ui(panel, digits, cards, *, cost, defense_points, remaining_enemies, selected=None,
                   deployment_cost=None, label_font=None):
    size, spacing, first_x = card_layout(len(cards))
    prices = [character.cost if deployment_cost is None else deployment_cost(character)
              for _, character in cards]
    for index, (portrait, character) in enumerate(cards):
        available = (character.hp > 0 and cost >= prices[index] and not character.deployed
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
        if character.hp <= 0 and label_font is not None:
            draw_ui_rect((center - size / 2 + 2, HEIGHT - CARD_Y - 11, size - 4, 21), (68, 28, 38, 240))
            draw_centered_text(label_font, "전투불능", round(center), HEIGHT - CARD_Y - 1, (255, 186, 184))
            continue
        draw_number(digits, prices[index], center + size / 2 - 4, CARD_Y + size / 2 - 10, 9 * size / CARD_SIZE)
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
        if dance_sheets := attack.get("sword_dance_sheets"):
            sprite["sword_dance"] = {
                view: load_battle_sprite(dungeon.GAME_DIRECTORY / file) for view, file in dance_sheets.items()
            }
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
    if state == "attack" and skill_motion is not None and skill_motion.skill_id == "sword-dance":
        sheet = sprite["sword_dance"][animation]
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
        for state in (
            "detached_walk", "detached_attack",
            "castle_cast", "castle_cast_eye",
            "castle_cracked_walk", "castle_cracked_attack",
            "castle_cracked_cast", "castle_cracked_cast_eye",
        ):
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


def _device_foot(device):
    if device.skill.effect == "typewriter":
        return attack_effect_screen_position(device.pos, elevated=True)
    return _ground_effect_position(device.pos)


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


def draw_monster(monster, sprites, *, foot=None, pose=None, detached=False, immunity_time=None):
    sprite = sprites[monster.profile]
    sheets = sprite["sheets"]
    if pose is not None and pose.frame is not None and pose.sheet in sheets:
        state = pose.sheet
        frame = pose.frame
    else:
        state = f"detached_{monster.state}" if detached else monster.state
        frame = monster.motion_frame(sprite["frame_count"], sprite["fps"][monster.state])
    if monster.profile == CASTLE_OVERLORD and monster.hp <= (monster.maxHp + 1) // 2:
        cracked_state = f"castle_cracked_{state.removeprefix('castle_')}"
        if cracked_state in sheets:
            state = cracked_state
    sheet = sheets.get(state, sheets[monster.state])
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
    ribbon = None
    if immunity_time is not None and monster.is_half_health_invulnerable(immunity_time):
        renderer = pico2d.open_canvas.__globals__["renderer"]
        ribbon = (renderer, x, y + height * .28 * scale, width * .44 * scale,
                  immunity_time - monster.half_health_started_at)
        draw_boss_immunity_ribbon(*ribbon, behind=True)
    y += (pivot_y - height / 2) * scale
    opacity = 1.0 if pose is None else pose.opacity
    layers = [(sheet, opacity)]
    if pose is not None and pose.glow and (eye_sheet := sheets.get(f"{state}_eye")) is not None:
        layers.append((eye_sheet, opacity * pose.glow))
    for layer, alpha in layers:
        layer.opacify(alpha)
        if facing == "left":
            layer.clip_composite_draw(left, bottom, width, height, 0, "h", x, y, width * scale, height * scale)
        else:
            layer.clip_draw(left, bottom, width, height, x, y, width * scale, height * scale)
        if alpha < 1.0:
            layer.opacify(1.0)
    if ribbon is not None:
        draw_boss_immunity_ribbon(*ribbon, behind=False)


def draw_unit_bars(unit, *, now, foot=None):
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
    invulnerable = is_monster and unit.is_half_health_invulnerable(now)
    if invulnerable:
        hp_color = (255, 207, 102, 255)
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
    elif not is_monster and unit.maxMp > 0:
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


def draw_exploration_route(image, region, visited, cleared, title_font, label_font, notice="", *, current=None,
                           mouse=None, user=None, fullscreen=False):
    hovered = None
    hint = None
    if mouse is not None:
        number = dungeon.room_at(*mouse)
        if number in dungeon.visible_rooms(visited, cleared):
            hovered = number
            room = dungeon.route_rooms[number]
            hint = {
                dungeon.MapType.START: "시작 지점",
                dungeon.MapType.BATTLE: "정예전" if room.elite else "전투 방",
                dungeon.MapType.SHOP: "유물 상점",
                dungeon.MapType.TREASURE: "보물방",
                dungeon.MapType.BOSS: "보스전",
                dungeon.MapType.CAMP: "정비소",
                dungeon.MapType.EVENT: "미지의 방",
            }[room.map_type]
            if number == current:
                hint += " · 현재 위치"
            elif number in cleared or (
                number in visited and room.map_type in (dungeon.MapType.CAMP, dungeon.MapType.EVENT)
            ):
                hint += " · 완료"
            if user is not None and number != current:
                distance = user.expedition.travel_distance(number)
                if distance:
                    hint += f" · 이동 {distance}칸"
        else:
            hint = dungeon.route_legend_label_at(*mouse)
            if hint is None and user is not None:
                hint = header_hint_at(mouse, fullscreen, user=user)
    dungeon.draw_route(image, visited, cleared, current=current, hovered=hovered)
    draw_route_header(region, title_font, label_font, hint=hint, user=user, mouse=mouse or (0, 0), fullscreen=fullscreen)
    if not notice and region == dungeon.CASTLE_REGION and dungeon.route_boss_cleared(cleared):
        notice = "마왕성 공략 완료"
    if notice:
        draw_centered_text(label_font, notice, WIDTH // 2, 546, (224, 233, 241))


def draw_lab_arena(renderer, lab, sprites, monster_sprites, *, mouse=(-1, -1)):
    tile_width, tile_height = LAB_TILE_SIZE
    shades = ((42, 57, 70, 255), (39, 54, 66, 255), (37, 51, 64, 255))

    def position_on_map(pos, *, elevated=False):
        x, foot_y = lab_cell_center(pos)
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
        _draw_barrage_preview(lab.player, lab.player.pos, lab.player.direction, lab.ground_cells, position_on_map)
        if lab.device_slot is not None:
            skill = character_skill(lab.player.profile, lab.device_slot)
            draw_device_previews(combat.devices, lab.player, skill, lab_cell_at(*mouse), lab.characters,
                                 lab.placement_cells(skill), tile_polygon=tile_polygon, ground_position=position_on_map)
        _draw_skill_ranges(lab.characters, combat, lab.time, tile_polygon=tile_polygon,
                           ground_position=position_on_map)
        units = sorted((*lab.characters, *lab.monsters, *combat.devices.items),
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
            if isinstance(unit, TacticalDevice):
                draw_device(unit, lab.time, foot)
            elif unit.race == "monster":
                draw_monster(unit, monster_sprites, foot=foot)
            else:
                x, y, scale = foot
                draw_character(unit, sprites, x, y, scale=CHARACTER_SCALE * scale,
                               skill_motion=combat.skill_motion(unit, lab.time), skill_origins=skill_origins)
        draw_attack_effects(combat.projectiles, combat.effects, lab.time, position_on_map=position_on_map,
                            monster_position=monster_position)
        draw_sniper_field(combat, lab.characters, lab.time, ground_position=position_on_map,
                          position_on_map=position_on_map, monster_position=monster_position)
        draw_hostile_projectiles(combat.hostile_projectiles, position_on_map=position_on_map,
                                 monster_position=monster_position)
        draw_skill_auras(combat.skill_auras(lab.characters, lab.time), lab.time, position_on_map=position_on_map)
        draw_skill_source_events(combat.effects, lab.time, position_on_map=position_on_map,
                                 monster_position=monster_position)
        for effect, options in skill_origins:
            draw_skill_two_motion(*effect, **options, source_only=True)
        _draw_skill_hits(combat.effects, lab.time, position_on_map=position_on_map)
        for unit in units:
            if isinstance(unit, TacticalDevice):
                if unit.body is not None:
                    draw_unit_bars(unit.body, now=lab.time, foot=position_on_map(unit.pos))
            else:
                draw_unit_bars(unit, now=lab.time, foot=position_on_map(unit.pos))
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


def draw_placement_tiles(characters, hovered, character, *, light=MAX_LIGHT, only_hovered=False):
    renderer = open_canvas.__globals__["renderer"]
    for pos, cell in dungeon.battle_cells.items():
        if only_hovered and pos != hovered:
            continue
        available = dungeon.can_place(pos, characters, character)
        if not available and pos != hovered:
            continue
        color = (114, 163, 146) if available else (213, 96, 89)
        if pos == hovered and available:
            color = (234, 202, 130)
        if light < MAX_LIGHT and available:
            opacity = round((88 if pos == hovered else 40) * (1 - light / MAX_LIGHT))
            _range_texture_quad(renderer, _tile_surface(cell), None, tint=(*color, opacity))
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
    champion_catalog = tuple(campaign_player(profile) for profile in DEPLOYMENT_COSTS)
    title_image = None
    route_image = None
    hud_panel = None
    hud_digits = None
    range_overlay = None
    portraits = {}
    room_art = {}
    relic_icons = {}
    battle_cards = []
    shop_fonts = []
    reward_relics = ()
    reward_view = None
    reward_ticket = None
    recruitment_selected = None
    room_relic_stock = {}
    relic_room = None
    relic_mode = "inventory"
    relic_offers = ()
    relic_return_scene = 1
    relic_page = 0
    relic_notice = ""
    selected_relic_slot = None
    active_expedition_node = None
    coin_flipped_at = None
    coin_notice = None
    exchange_out = exchange_in = None
    battle_outcome = ""
    formation_font = None
    route_title_font = None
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
    castle_patterns = CastleBossPatterns()
    combat = PlayerCombat(cave_patterns=cave_patterns, boss_phases=boss_phases,
                          forest_patterns=forest_patterns, castle_patterns=castle_patterns,
                          boss_profiles=BOSS_ESCAPE_PROFILES, half_health_profiles=BOSS_HALF_HEALTH_PROFILES,
                          gain_deployment_cost=user.gain_deployment_cost)
    boss_damage_tiles = set()
    boss_ground_tiles = set()
    elevated_tiles = set()
    forest_boss_branches = ()
    pending_monsters = deque()
    enemy_lane_preview = ()
    preview_until = 0.0
    preview_override = None
    selected_operation = None
    direction_images = {}
    dragged_character = None
    inspected_character = None
    device_slot = None
    pending_pos = None
    selected_direction = None
    direction_dragging = False
    mouse_x, mouse_y = 0, 0
    visited_rooms = user.expedition.opened_rooms
    region = dungeon.CAVE_REGION
    route_notice = ""
    split_bursts = []
    drum_pulses = set()
    battle_time = 0.0
    previous_frame_time = 0.0
    battle_speed = 1
    battle_paused = False
    victory_started_at = None
    skill_notice = None

    def begin_region_coin(carry=None):
        nonlocal coin_flipped_at, route_notice
        user.expedition.enter_region(region, carry=carry, neighbors=dungeon.route_neighbors)
        coin_flipped_at = None
        route_notice = ""
        user.scene = REGION_COIN_SCENE

    def advance_region(next_region, carry):
        nonlocal route_image, region
        route_image = dungeon.load_region_route(next_region)
        region = next_region
        user.pos.clear()
        room_relic_stock.clear()
        begin_region_coin(carry)
        user.expedition.visit(dungeon.START_ROOM_NUMBER)

    def open_relics(mode, offers=(), *, room=None):
        nonlocal relic_mode, relic_offers, relic_return_scene, relic_room, relic_notice, relic_page, selected_relic_slot
        relic_mode, relic_offers, relic_room = mode, offers, room
        relic_return_scene = user.scene
        relic_notice = ""
        relic_page = 0
        selected_relic_slot = None
        user.scene = RELIC_SCENE

    def update_relic_shop_stock(room_number):
        stock = stock_relic_shop(
            user.available_relics(), seeded=dungeon.route_rooms[room_number].shop_items,
            existing=room_relic_stock.get(room_number), capacity=3 + user.has_relic(15),
        )
        room_relic_stock[room_number] = stock
        return stock

    def acquisition_notice(champion, already_owned):
        name = definitions[champion.profile.split("-", 1)[1]]["name"]
        if not already_owned:
            return f"{name} 영입 완료"
        progress = "각성 완료 · 스킬 2 해금" if champion.is_skill_unlocked(2) else "각성 완료"
        return f"{name} {progress}"

    def preview_visible():
        return battle_time < preview_until if preview_override is None else preview_override

    def prepare_operation(room_number):
        nonlocal selected_operation, route_notice
        # Keep difficulty and lane choices provisional until the player starts the operation.
        room = replace(dungeon.route_rooms[room_number])
        if room.region == dungeon.CAVE_REGION and room.map_type == dungeon.MapType.BATTLE and room.cave_depth is None:
            room.cave_depth = sum(dungeon.route_rooms[number].map_type == dungeon.MapType.BATTLE for number in user.pos)
        dungeon.load_map(room.map_index, map_kind=room.map_type, region=room.region)
        schedule = tuple(dungeon.routed_monster_schedule(room))
        if not schedule:
            dungeon.clear_map()
            route_notice = "적이 이동할 수 있는 길을 찾지 못했습니다."
            return
        selected_operation = room_number, room, schedule, prepare_operation_lanes(schedule)
        route_notice = ""
        user.scene = OPERATION_PREVIEW_SCENE

    def start_operation():
        nonlocal selected_operation, boss_ground_tiles, elevated_tiles, boss_damage_tiles, forest_boss_branches, coin_notice
        nonlocal monster_sprites, sprites, battle_cards, inspected_character, device_slot
        nonlocal battle_time, previous_frame_time, battle_paused, pending_monsters
        nonlocal enemy_lane_preview, preview_until, preview_override
        room_number, room, schedule, _ = selected_operation
        dungeon.route_rooms[room_number] = room
        selected_operation = None
        boss_ground_tiles = {pos for pos, cell in dungeon.battle_cells.items()
                             if cell["walkable"] and cell["tileType"] == dungeon.TileType.GROUND}
        elevated_tiles = {pos for pos, cell in dungeon.battle_cells.items()
                          if cell["tileType"] == dungeon.TileType.ELEVATED}
        boss_damage_tiles = {pos for pos, cell in dungeon.battle_cells.items()
                             if cell["tileType"] in dungeon.DEPLOYABLE_TILES}
        forest_boss_branches = (dungeon.forest_boss_branch_paths() if room.region == dungeon.FOREST_REGION else ())
        if not monster_sprites:
            monster_sprites = load_monster_sprites()
        party = user.battle_party
        sprites = {member.profile: sprites[member.profile] for member in party if member.profile in sprites}
        sprites.update(load_character_sprites(member for member in party if member.profile not in sprites))
        battle_cards = [(portraits[member.profile], member) for member in party]
        combat.clear()
        inspected_character = None
        device_slot = None
        monsters.clear()
        pending_monsters = deque(schedule)
        paths = [lane for _, _, _, lane in pending_monsters]
        if room.monsters.keys() & {dungeon.FOREST_SPLIT_BOSS, dungeon.FOREST_ANTLER_BOSS}:
            paths.extend(forest_boss_branches)
        enemy_lane_preview = prepare_enemy_lanes(paths, dungeon.battle_cells, teleports_for=dungeon.monster_teleports)
        preview_until = pending_monsters[0][0]
        preview_override = None
        battle_time = 0.0
        coin_notice = None
        battle_paused = False
        previous_frame_time = monotonic()
        user.begin_battle(room_number, battle_time)

    def begin_victory():
        nonlocal victory_started_at, inspected_character, dragged_character, skill_notice, device_slot
        victory_started_at = monotonic()
        inspected_character = dragged_character = skill_notice = None
        device_slot = None
        audio.finish_combat()

    def end_battle(*, cleared, outcome="작전 철수"):
        nonlocal dragged_character, inspected_character, pending_pos, device_slot
        nonlocal selected_direction, direction_dragging, skill_notice
        nonlocal reward_relics, reward_view, reward_ticket, victory_started_at
        nonlocal exchange_in, exchange_out, battle_outcome
        room_number = user.battle_room
        room = dungeon.route_rooms[room_number]
        boss = room.map_type == dungeon.MapType.BOSS
        exchange_in = exchange_out = None
        battle_outcome = ("보스전 승리" if boss else "전투 승리") if cleared else outcome
        previous_gold, previous_xp, previous_hope = user.money, user.xp, user.hope
        if user.finish_battle(cleared, boss=boss, elite=room.elite):
            available_relics = user.available_relics()
            reward_relics = roll_relics(available_relics)
            choices = min(len(available_relics), 2 if room.elite else 1)
            reward_ticket = roll_recruitment(user, champion_catalog, definitions)
            reward_view = RewardPresentation(
                monotonic(), bool(reward_relics), relic_choices=choices,
                gold_gained=user.money - previous_gold, xp_gained=user.xp - previous_xp,
                hope_gained=user.hope - previous_hope,
                recruitment_role=reward_ticket.role if reward_ticket else None,
                grade="보스전" if boss else "정예전" if room.elite else "일반전",
                notice=user.last_coin_reward_notice,
            )
        skill_notice = None
        dragged_character = None
        inspected_character = None
        device_slot = None
        pending_pos = None
        selected_direction = None
        direction_dragging = False
        if not cleared:
            audio.leave_combat()
        victory_started_at = None
        combat.clear()
        monsters.clear()
        split_bursts.clear()
        drum_pulses.clear()
        pending_monsters.clear()
        dungeon.clear_map()

    # Let SDL render at native monitor DPI instead of letting Windows stretch the window bitmap.
    pico2d.SDL_SetHint(pico2d.SDL_HINT_WINDOWS_DPI_AWARENESS, b"permonitorv2")
    open_canvas(WIDTH, HEIGHT)
    presenter = None
    lighting = None
    audio = None
    music = None
    try:
        canvas = open_canvas.__globals__
        window, renderer = canvas["window"], canvas["renderer"]
        presenter = PixelPresenter(renderer, WIDTH, HEIGHT)
        lighting = BattleLighting(renderer, WIDTH, HEIGHT)
        audio = CombatAudio()
        music = BackgroundMusic()
        title_image = load_illustration(TITLE_PATH)
        hud_panel = load_pixel_image(UI_DIRECTORY / "battle-hud.png")
        hud_digits = load_pixel_image(UI_DIRECTORY / "battle-hud-digits.png")
        room_art = {
            name: load_illustration(ASSET_DIRECTORY / "etc/expedition" / f"{name}.png")
            for name in ("forge-smith", "relic-dealer", "expedition-events", "workbench-supplies",
                         "events-cave", "events-forest", "events-castle")
        }
        range_overlay = load_pixel_image(RANGE_OVERLAY_PATH)
        direction_images = {
            direction: load_pixel_image(DIRECTION_DIRECTORY / f"direction-{direction}.png")
            for direction in ("idle", "up", "down", "left", "right")
        }
        for character in champion_catalog:
            profile = PROFILE_DIRECTORY / character.profile / "skill/profile"
            portraits[character.profile] = load_illustration(profile / "shop-portrait.png")
        definitions = load_character_definitions()
        skill_icons = load_skill_icons(champion_catalog, definitions)
        relic_icons = {number: load_image(str(relic.icon)) for number, relic in RELICS.items()}
        font_path = Path(pico2d.__file__).with_name("data") / "ConsolaMalgun.ttf"
        for size in (30, 16):
            shop_fonts.append(load_ui_font(font_path, size))
        formation_font = load_ui_font(font_path, 13)
        route_title_font = load_ui_font(font_path, 23)
        music.update("route")
        while True:
            frame_now = monotonic()
            if victory_started_at is not None and frame_now - victory_started_at >= VICTORY_SECONDS:
                end_battle(cleared=True)
            advance_battle = user.scene == 2 and not battle_paused and victory_started_at is None
            # Account for elapsed time before input changes the selection speed.
            if lab is not None:
                lab.update(min(frame_now - lab_frame_time, 0.1))
                lab_frame_time = frame_now
            elif advance_battle:
                selecting = dragged_character is not None or inspected_character is not None
                speed = battle_speed * (DRAG_TIME_SCALE if selecting else 1.0)
                delta_time = (frame_now - previous_frame_time) * speed
                previous_frame_time = frame_now
                battle_time += delta_time
                user.update_battle(battle_time)
                while pending_monsters and battle_time >= pending_monsters[0][0]:
                    spawn_at, profile, hp, lane = pending_monsters.popleft()
                    monster = dungeon.spawn_monster(
                        profile, now=spawn_at, hp=hp, lane=lane,
                        room=dungeon.route_rooms[user.battle_room],
                    )
                    if monster is None:
                        end_battle(cleared=False, outcome="작전 중단")
                        route_notice = "적 출현 지점을 찾을 수 없습니다. 다시 도전할 수 있습니다."
                        break
                    monsters.append(monster)
                if user.scene != 2:
                    continue
                ground_characters = [
                    character for character in user.character
                    if dungeon.battle_cells.get(tuple(character.pos), {}).get("tileType") == dungeon.TileType.GROUND
                ]
                dragons = combat.devices.blockers()
                allied_units = [*user.character, *dragons]
                cave_patterns.update(monsters, allied_units, battle_time, damage_tiles=boss_damage_tiles,
                                     ground_tiles=boss_ground_tiles)
                summons = forest_patterns.update(monsters, allied_units, battle_time,
                                                 damage_tiles=boss_damage_tiles, ground_tiles=boss_ground_tiles,
                                                 branch_paths=forest_boss_branches)
                monsters.extend(summons)
                castle_patterns.update(monsters, allied_units, battle_time,
                                       damage_tiles=boss_damage_tiles, ground_tiles=boss_ground_tiles,
                                       advance_hostile=combat.advance_hostile)
                update_monsters(monsters, allied_units, battle_time, blockers=ground_characters + dragons,
                                launch_projectile=combat.launch_hostile)
                if inspected_character is not None and not inspected_character.deployed:
                    inspected_character = None
                    device_slot = None
            elif user.scene == 2:
                previous_frame_time = frame_now

            toggle_fullscreen = False
            for event in get_events():
                if event.type == SDL_QUIT:
                    return
                reward_input = (user.scene == BATTLE_REWARD_SCENE
                                or user.scene == RELIC_SCENE and relic_mode == "reward")
                relic_shop_input = user.scene == RELIC_SCENE and relic_mode == "shop"
                feedback_in_scene = (reward_input or relic_shop_input
                                     or user.scene in (EXPEDITION_NODE_SCENE, RECRUITMENT_SCENE, REGION_COIN_SCENE,
                                                       COIN_EXCHANGE_SCENE))
                if event.type == SDL_KEYDOWN:
                    keys = LAB_UI_KEYS if lab is not None else UI_KEYS_BY_SCENE.get(user.scene, ())
                    if event.key == SDLK_F11 or not feedback_in_scene and event.key in keys:
                        audio.play_action("ui-click")
                elif event.type == SDL_MOUSEBUTTONDOWN and user.scene != 2 and not feedback_in_scene:
                    audio.play_action("ui-click")
                elif (event.type == SDL_MOUSEWHEEL and event.y
                      and (lab is not None or user.scene == RELIC_SCENE and relic_mode == "inventory")):
                    audio.play_action("ui-click")
                if event.type == SDL_KEYDOWN and event.key == SDLK_F11:
                    toggle_fullscreen = True
                    continue
                fullscreen_rect = ROUTE_FULLSCREEN_RECT if user.scene == 1 else FULLSCREEN_RECT
                if (lab is None and user.scene in (0, 1) and event.type == SDL_MOUSEBUTTONDOWN
                        and event.button == SDL_BUTTON_LEFT and rect_contains(fullscreen_rect, event.x, event.y)):
                    toggle_fullscreen = True
                    continue
                if user.scene == 2:
                    if victory_started_at is not None:
                        continue
                    flow_action = None
                    if event.type == SDL_KEYDOWN:
                        if event.key == SDLK_SPACE:
                            flow_action = "pause"
                        elif event.key == pico2d.SDLK_t:
                            flow_action = "speed"
                    elif event.type == SDL_MOUSEBUTTONDOWN and event.button == SDL_BUTTON_LEFT:
                        flow_action = battle_flow_action_at(event.x, event.y)
                        if flow_action is not None:
                            mouse_x, mouse_y = event.x, event.y
                            audio.play_action("ui-click")
                    if flow_action == "pause":
                        battle_paused = not battle_paused
                        if battle_paused:
                            dragged_character = pending_pos = selected_direction = None
                            direction_dragging = False
                        continue
                    if flow_action == "speed":
                        battle_speed = 2 if battle_speed == 1 else 1
                        continue
                    if event.type == SDL_KEYDOWN and event.key == SDLK_TAB:
                        preview_override = not preview_visible()
                        continue
                    if (event.type == SDL_MOUSEBUTTONDOWN and event.button == SDL_BUTTON_LEFT
                            and rect_contains(ENEMY_LANE_TOGGLE_RECT, event.x, event.y)):
                        mouse_x, mouse_y = event.x, event.y
                        audio.play_action("ui-click")
                        preview_override = not preview_visible()
                        continue
                    if battle_paused and not (event.type == SDL_KEYDOWN and event.key in (SDLK_ESCAPE, SDLK_q)):
                        if event.type == SDL_MOUSEMOTION:
                            mouse_x, mouse_y = event.x, event.y
                        continue
                if lab is not None:
                    if event.type in (SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN):
                        mouse_x, mouse_y = event.x, event.y
                    action = None
                    if event.type == SDL_KEYDOWN:
                        action = lab_screen.key(lab, event.key)
                    elif event.type == SDL_MOUSEBUTTONDOWN and event.button == SDL_BUTTON_LEFT:
                        action = lab_screen.click(lab, mouse_x, mouse_y)
                    elif event.type == SDL_MOUSEBUTTONDOWN and event.button == SDL_BUTTON_RIGHT:
                        lab.cancel_device()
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
                        lab = CombatLab(champion_catalog)
                        lab_screen = CombatLabScreen()
                        lab_frame_time = monotonic()
                        if not monster_sprites:
                            monster_sprites = load_monster_sprites()
                        continue
                if user.scene == COIN_EXCHANGE_SCENE:
                    action, index = None, None
                    if event.type in (SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN):
                        mouse_x, mouse_y = event.x, event.y
                    if event.type == SDL_KEYDOWN:
                        if pico2d.SDLK_1 <= event.key <= pico2d.SDLK_3:
                            action, index = "out", event.key - pico2d.SDLK_1
                        elif pico2d.SDLK_4 <= event.key <= pico2d.SDLK_6:
                            action, index = "in", event.key - pico2d.SDLK_4
                        elif event.key in (SDLK_RETURN, SDLK_SPACE):
                            action = "confirm"
                    elif event.type == SDL_MOUSEBUTTONDOWN and event.button == SDL_BUTTON_LEFT:
                        action, index = exchange_action_at(mouse_x, mouse_y)
                    if action == "out":
                        exchange_out = index
                        audio.play_action("ui-click")
                    elif action == "in":
                        exchange_in = index
                        audio.play_action("ui-click")
                    elif action == "confirm" and user.confirm_coin_exchange(exchange_out, exchange_in):
                        received = user.expedition.coins[exchange_out]
                        audio.play_action("reward-pickup")
                        next_region = dungeon.NEXT_REGION.get(region)
                        if next_region is not None and dungeon.route_boss_cleared(user.pos):
                            advance_region(next_region, received)
                    continue
                if user.scene == REGION_COIN_SCENE:
                    elapsed = None if coin_flipped_at is None else frame_now - coin_flipped_at
                    action = None
                    if event.type in (SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN):
                        mouse_x, mouse_y = event.x, event.y
                    if event.type == SDL_KEYDOWN and event.key in (SDLK_RETURN, SDLK_SPACE):
                        action = coin_action(elapsed)
                    elif event.type == SDL_MOUSEBUTTONDOWN and event.button == SDL_BUTTON_LEFT:
                        action = coin_action_at(mouse_x, mouse_y, elapsed)
                    if action == "draw":
                        coin_flipped_at = frame_now
                        audio.play_action("reward-pickup")
                    elif action == "continue":
                        user.scene = 1
                        audio.play_action("ui-click")
                    continue
                if user.scene == STARTER_SELECTION_SCENE:
                    if event.type in (SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN):
                        mouse_x, mouse_y = event.x, event.y
                    action, member = None, None
                    if event.type == SDL_KEYDOWN:
                        if event.key == SDLK_ESCAPE:
                            action = "back"
                        elif event.key in (SDLK_RETURN, SDLK_SPACE):
                            action = "confirm"
                    elif event.type == SDL_MOUSEBUTTONDOWN and event.button == SDL_BUTTON_LEFT:
                        action, member = starter_action_at(user, mouse_x, mouse_y)
                    if action == "toggle":
                        user.toggle_starter(member)
                    elif action == "back":
                        user.cancel_starter_selection()
                    elif action == "confirm" and user.confirm_starters():
                        route_image = dungeon.load_route()
                        title_image = None
                        begin_region_coin()
                    continue
                if user.scene == OPERATION_PREVIEW_SCENE:
                    action = None
                    if event.type in (SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN):
                        mouse_x, mouse_y = event.x, event.y
                    if event.type == SDL_KEYDOWN:
                        if event.key == SDLK_ESCAPE:
                            action = "back"
                        elif event.key in (SDLK_RETURN, SDLK_SPACE):
                            action = "start"
                    elif event.type == SDL_MOUSEBUTTONDOWN and event.button == SDL_BUTTON_LEFT:
                        action = operation_action_at(mouse_x, mouse_y)
                    if action == "start" and user.battle_party:
                        start_operation()
                    elif action == "formation" and user.open_formation():
                        formation = FormationScreen()
                    elif action == "back":
                        selected_operation = None
                        dungeon.clear_map()
                        user.scene = 1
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
                if user.scene == EXPEDITION_NODE_SCENE:
                    room_number, _, node = active_expedition_node
                    if event.type in (SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN):
                        mouse_x, mouse_y = event.x, event.y
                    action = None
                    if event.type == SDL_KEYDOWN:
                        action = {SDLK_ESCAPE: "back", pico2d.SDLK_1: 0, pico2d.SDLK_2: 1,
                                  pico2d.SDLK_3: 2}.get(event.key)
                    elif event.type == SDL_MOUSEBUTTONDOWN and event.button == SDL_BUTTON_LEFT:
                        action = expedition_action_at(mouse_x, mouse_y, len(node.choices))
                    if action == "back":
                        active_expedition_node = None
                        user.scene = 1
                    elif type(action) is int and action < len(node.choices):
                        result = apply_expedition_choice(user, node.choices[action], room_number=room_number)
                        if result is not None:
                            route_notice = result
                            active_expedition_node = None
                            user.scene = 1
                            audio.play_action("reward-pickup")
                            continue
                    if action is not None or event.type == SDL_MOUSEBUTTONDOWN:
                        audio.play_action("ui-click")
                    continue
                if user.scene == RELIC_SCENE:
                    if event.type in (SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN):
                        mouse_x, mouse_y = event.x, event.y
                    if relic_shop_input:
                        action = None
                        if event.type == SDL_KEYDOWN:
                            if event.key == SDLK_ESCAPE:
                                action = "back"
                            elif event.key in (SDLK_RETURN, SDLK_SPACE):
                                action = "buy"
                        elif event.type == SDL_MOUSEBUTTONDOWN and event.button == SDL_BUTTON_LEFT:
                            action = relic_shop_action_at(mouse_x, mouse_y, len(relic_offers))
                        if action == "back":
                            user.scene = relic_return_scene
                        elif isinstance(action, int):
                            selected_relic_slot = action
                            relic_notice = ""
                        elif action == "buy" and selected_relic_slot is not None:
                            number = relic_offers[selected_relic_slot]
                            if number is not None and user.buy_relic(number):
                                relic_offers = update_relic_shop_stock(relic_room)
                                relic_notice = f"{RELICS[number].name} 획득"
                                audio.play_action("reward-pickup")
                                continue
                        elif action == "xp":
                            previous_xp, previous_level = user.xp, user.level
                            if user.buy_shop_xp():
                                relic_notice = (f"레벨 {user.level} 달성" if user.level > previous_level
                                                else f"경험치 +{user.xp - previous_xp}")
                                audio.play_action("reward-pickup")
                                continue
                        if action is not None or event.type == SDL_MOUSEBUTTONDOWN:
                            audio.play_action("ui-click")
                        continue
                    can_reroll = relic_mode in ("reward", "treasure") and any(
                        number not in relic_offers for number in user.available_relics()
                    )
                    rerolls = user.relic_rerolls if can_reroll else 0
                    action, number = None, None
                    if event.type == SDL_KEYDOWN:
                        if event.key == SDLK_ESCAPE:
                            action = "back"
                        elif relic_mode == "inventory":
                            if event.key == pico2d.SDLK_LEFT:
                                action = "page-prev"
                            elif event.key == pico2d.SDLK_RIGHT:
                                action = "page-next"
                    elif event.type == SDL_MOUSEWHEEL and event.y and relic_mode == "inventory":
                        action = "page-prev" if event.y > 0 else "page-next"
                    elif event.type == SDL_MOUSEBUTTONDOWN and event.button == SDL_BUTTON_LEFT:
                        action, number = relic_action_at(
                            user.item, relic_offers, relic_mode, mouse_x, mouse_y,
                            rerolls=rerolls, scroll=relic_page,
                        )
                    if action == "back":
                        user.scene = relic_return_scene
                    elif action == "page-prev":
                        relic_page = max(0, relic_page - 1)
                    elif action == "page-next":
                        relic_page = min(relic_page_count(user.item) - 1, relic_page + 1)
                    elif action == "reroll" and rerolls:
                        new_offers = roll_relics(user.available_relics(), exclude=relic_offers)
                        if new_offers and user.spend_relic_reroll():
                            relic_offers = new_offers
                            if relic_mode == "reward":
                                reward_relics = new_offers
                            else:
                                room_relic_stock[relic_room] = new_offers
                    elif action == "select" and user.award_relic(number):
                        if relic_mode == "reward":
                            reward_view.relic_choices -= 1
                            reward_relics = (roll_relics(user.available_relics()) if reward_view.relic_choices else ())
                            if not reward_relics:
                                reward_view.picked_at["relic"] = monotonic()
                            reward_view.notice = f"{RELICS[number].name} 획득"
                            audio.play_action("reward-pickup")
                            user.scene = relic_return_scene
                            continue
                        else:
                            room_relic_stock[relic_room] = ()
                            route_notice = f"{RELICS[number].name} 획득"
                        user.scene = relic_return_scene
                    if reward_input and (action is not None or event.type == SDL_MOUSEBUTTONDOWN):
                        audio.play_action("ui-click")
                    continue
                if user.scene == BATTLE_REWARD_SCENE:
                    if event.type in (SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN):
                        mouse_x, mouse_y = event.x, event.y
                    now = monotonic()
                    action = None
                    if event.type == SDL_KEYDOWN:
                        if event.key == SDLK_ESCAPE:
                            action = "route"
                        elif event.key in (SDLK_RETURN, SDLK_SPACE):
                            action = next((key for key in ("voucher", "relic", "gold")
                                           if reward_view.card_ready(key, now)), None)
                            if action is None and all(key in reward_view.picked_at for key in reward_view.card_keys):
                                action = "route"
                    elif event.type == SDL_MOUSEBUTTONDOWN and event.button == SDL_BUTTON_LEFT:
                        action = reward_view.action_at(mouse_x, mouse_y, now)
                    if action == "gold":
                        reward_view.picked_at["gold"] = now
                        audio.play_action("reward-pickup")
                        continue
                    if action == "voucher" and reward_ticket is not None:
                        recruitment_selected = None
                        user.scene = RECRUITMENT_SCENE
                    elif action == "relic" and reward_relics:
                        open_relics("reward", reward_relics)
                    elif action == "route":
                        user.close_battle_rewards()
                    if action is not None or event.type == SDL_MOUSEBUTTONDOWN:
                        audio.play_action("ui-click")
                    continue
                if user.scene == RECRUITMENT_SCENE:
                    if event.type in (SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN):
                        mouse_x, mouse_y = event.x, event.y
                    action = None
                    if event.type == SDL_KEYDOWN:
                        if event.key == SDLK_ESCAPE:
                            action = "back"
                        elif event.key in (SDLK_RETURN, SDLK_SPACE):
                            action = "confirm"
                    elif event.type == SDL_MOUSEBUTTONDOWN and event.button == SDL_BUTTON_LEFT:
                        action = recruitment_action_at(mouse_x, mouse_y, len(reward_ticket.candidates))
                    if action == "back":
                        user.scene = BATTLE_REWARD_SCENE
                    elif isinstance(action, int):
                        recruitment_selected = action
                    elif action == "confirm" and reward_ticket.can_recruit(user, recruitment_selected):
                        champion = reward_ticket.candidates[recruitment_selected]
                        already_owned = user.owns_champion(champion)
                        if reward_ticket.recruit(user, recruitment_selected) is not None:
                            reward_view.notice = acquisition_notice(champion, already_owned)
                            reward_view.picked_at["voucher"] = monotonic()
                            user.scene = BATTLE_REWARD_SCENE
                            audio.play_action("reward-pickup")
                            continue
                    if action is not None or event.type == SDL_MOUSEBUTTONDOWN:
                        audio.play_action("ui-click")
                    continue
                if event.type == SDL_KEYDOWN:
                    if event.key == SDLK_ESCAPE and device_slot is not None:
                        device_slot = None
                        skill_notice = None
                        continue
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
                        if event.key == SDLK_q:
                            begin_victory()
                        else:
                            end_battle(cleared=False)
                        continue
                    if event.key == SDLK_ESCAPE:
                        return
                if user.scene == 0 and (
                    event.type == SDL_KEYDOWN and event.key in (SDLK_RETURN, SDLK_SPACE)
                    or event.type == SDL_MOUSEBUTTONDOWN and event.button == SDL_BUTTON_LEFT
                    and rect_contains(TITLE_START_RECT, mouse_x, mouse_y)
                ):
                    user.begin_starter_selection(champion_catalog)
                elif user.scene == 1 and event.type in (SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN):
                    mouse_x, mouse_y = event.x, event.y
                    if event.type != SDL_MOUSEBUTTONDOWN or event.button != SDL_BUTTON_LEFT:
                        continue
                    if rect_contains(ROUTE_FORMATION_RECT, mouse_x, mouse_y):
                        if user.open_formation():
                            formation = FormationScreen()
                        continue
                    if rect_contains(ROUTE_RELIC_RECT, mouse_x, mouse_y):
                        open_relics("inventory")
                        continue
                    room_number = dungeon.room_at(event.x, event.y)
                    if room_number not in dungeon.visible_rooms(visited_rooms, user.pos):
                        continue

                    room = dungeon.route_rooms[room_number]
                    if room.map_type in (dungeon.MapType.BATTLE, dungeon.MapType.BOSS):
                        if room_number in user.pos:
                            user.expedition.visit(room_number)
                            route_notice = "이미 클리어한 방입니다."
                        else:
                            prepare_operation(room_number)
                    elif room.map_type in (dungeon.MapType.CAMP, dungeon.MapType.EVENT):
                        if room_number in visited_rooms:
                            user.expedition.visit(room_number)
                            route_notice = "이미 둘러본 방입니다."
                        else:
                            kind = "camp" if room.map_type == dungeon.MapType.CAMP else "event"
                            active_expedition_node = room_number, kind, room.expedition_node
                            user.scene = EXPEDITION_NODE_SCENE
                    elif room.map_type in (
                        dungeon.MapType.START,
                        dungeon.MapType.SHOP,
                        dungeon.MapType.TREASURE,
                    ):
                        if (region == dungeon.CASTLE_REGION and room.map_type == dungeon.MapType.TREASURE
                                and room_number not in visited_rooms):
                            user.money += dungeon.CASTLE_TREASURE_GOLD
                            route_notice = f"{room.title}  +{dungeon.CASTLE_TREASURE_GOLD} 골드"
                        user.expedition.visit(room_number)
                        if room.map_type == dungeon.MapType.SHOP:
                            open_relics("shop", update_relic_shop_stock(room_number), room=room_number)
                        elif room.map_type == dungeon.MapType.TREASURE:
                            if room_number not in room_relic_stock:
                                seeded = tuple(number for number in room.treasure_items if not user.has_relic(number))
                                room_relic_stock[room_number] = seeded + roll_relics(
                                    user.available_relics(), count=3 - len(seeded), exclude=seeded,
                                )
                            offers = tuple(None if user.has_relic(number) else number
                                           for number in room_relic_stock[room_number])
                            if None in offers:
                                active = tuple(number for number in offers if number is not None)
                                offers = active + roll_relics(
                                    user.available_relics(), count=len(offers) - len(active), exclude=active,
                                )
                                room_relic_stock[room_number] = offers
                            open_relics("treasure", offers, room=room_number)
                elif user.scene == 2:
                    if event.type in (SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN, SDL_MOUSEBUTTONUP):
                        mouse_x, mouse_y = event.x, event.y
                    if event.type == SDL_MOUSEBUTTONDOWN:
                        if device_slot is not None:
                            audio.play_action("ui-click")
                            if event.button == SDL_BUTTON_RIGHT:
                                device_slot = None
                                skill_notice = None
                            elif event.button == SDL_BUTTON_LEFT:
                                cell = dungeon.cell_at(mouse_x, mouse_y)
                                spec = character_skill(inspected_character.profile, device_slot)
                                placements = elevated_tiles if spec.effect == "typewriter" else boss_ground_tiles
                                issue = combat.devices.placement_issue(inspected_character, spec, cell,
                                                                       user.character, placements)
                                if issue:
                                    skill_notice = (issue, False, battle_time + .7)
                                else:
                                    used = combat.use_character_skill(
                                        inspected_character, device_slot, user.character, monsters, battle_time,
                                        target_cell=cell, ground_cells=placements,
                                    )
                                    message = f"{DEVICE_LABELS[spec.effect]} 배치" if used else "스킬 발동 조건을 확인하세요"
                                    skill_notice = (message, used, battle_time + .7)
                                    device_slot = None
                                    inspected_character = None
                            continue
                        action = None
                        if event.button == SDL_BUTTON_LEFT and dragged_character is None:
                            synergy = battle_synergy_at(user.character, mouse_x, mouse_y)
                            if synergy is not None:
                                audio.play_action("ui-click")
                                combat.use_synergy_skill(synergy, user.character, monsters, battle_time)
                                continue
                            if inspected_character is not None:
                                action = character_action_at(inspected_character, mouse_x, mouse_y)
                        if action != "withdraw":
                            audio.play_action("ui-click")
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
                            if action == "withdraw":
                                if user.withdraw_character(inspected_character, battle_time):
                                    audio.play_action("retreat")
                                    combat.forget_character_skills(inspected_character)
                                    for monster in monsters:
                                        if monster.blockedBy is inspected_character:
                                            monster.release_block(battle_time)
                                    inspected_character = None
                                    skill_notice = None
                                else:
                                    audio.play_action("ui-click")
                            else:
                                activated = False
                                if action is None:
                                    message = ("두 번째 스킬은 각성 후 해금됩니다"
                                               if character_skill(inspected_character.profile, 2)
                                               else "두 번째 스킬은 준비 중입니다")
                                else:
                                    slot = int(action[-1])
                                    spec = character_skill(inspected_character.profile, slot)
                                    if spec is None:
                                        continue
                                    stopping = spec.effect == "fixed-barrage" and combat.snipers.barraging(inspected_character)
                                    if inspected_character.mp < spec.mp_cost and not stopping:
                                        message = f"MP {spec.mp_cost} 필요"
                                    elif spec.effect in DEVICE_EFFECTS:
                                        device_slot = slot
                                        skill_notice = None
                                        continue
                                    else:
                                        options = {}
                                        if spec.effect in ("gravity-pull", "tidal-vortex", "nitrogen-cannon", "tactical-walls"):
                                            options["ground_cells"] = boss_ground_tiles
                                        elif spec.effect == "fixed-barrage":
                                            options["ground_cells"] = dungeon.battle_cells.keys()
                                        elif spec.effect in ("echo-wave", "cinder-lane"):
                                            options["ground_cells"] = {
                                                tile for tile, cell in dungeon.battle_cells.items() if cell["walkable"]
                                            }
                                        activated = combat.use_character_skill(
                                            inspected_character, slot, user.character, monsters, battle_time,
                                            **options,
                                        )
                                        if activated:
                                            name = character_skill_name(inspected_character, slot, definitions)
                                            message = "고정 포격 중지" if stopping else f"{name} 발동"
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
                                    if (
                                        SDL_GetKeyboardFocus()
                                        and dungeon.can_place(pending_pos, (*user.character, *combat.devices.items),
                                                              dragged_character)
                                        and user.deploy_character(
                                            dragged_character, pending_pos, battle_time, direction=selected_direction,
                                        )
                                    ):
                                        audio.play_action("deploy")
                                        if (user.has_relic(21) and dragged_character.profile not in drum_pulses
                                                and _deployment_drum(dragged_character, monsters, battle_time)):
                                            drum_pulses.add(dragged_character.profile)
                                            skill_notice = ("진군의 북 · 주변 적 기절", True, battle_time + 1.5)
                                    inspected_character = None
                                    dragged_character = None
                                    pending_pos = None
                                    selected_direction = None
                        elif dragged_character is not None:
                            pos = dungeon.cell_at(mouse_x, mouse_y)
                            if dungeon.can_place(pos, (*user.character, *combat.devices.items), dragged_character):
                                pending_pos = pos
                                selected_direction = None
                                direction_dragging = False
                            else:
                                dragged_character = None

            # Pico2D maps the whole event batch to the canvas before we receive it.
            if toggle_fullscreen and set_fullscreen(window, not is_fullscreen(window)):
                mouse_x = mouse_y = -1

            if not SDL_GetKeyboardFocus():
                dragged_character = None
                inspected_character = None
                device_slot = None
                pending_pos = None
                selected_direction = None
                direction_dragging = False

            if advance_battle and user.scene == 2 and victory_started_at is None:
                combat.update(user.character, monsters, battle_time)
                audio.update(combat, battle_time)
                children = split_defeated_monsters(monsters, battle_time)
                split_bursts[:] = [(pos, started_at) for pos, started_at in split_bursts
                                    if battle_time - started_at < MONSTER_SPLIT_SECONDS]
                split_bursts.extend((tuple(child.pos), battle_time) for child in children if child.split_side < 0)
                children.extend(boss_phases.split_defeated(monsters, battle_time, route_for=dungeon.forest_split_routes))
                monsters.extend(children)
                previous_defense = user.hp
                ember_ready = user.ember_available
                result = _battle_result(user, monsters, pending_monsters)
                revived = ember_ready and not user.ember_available
                if user.hp < previous_defense or revived:
                    audio.play_action("defense-lost")
                if revived:
                    skill_notice = ("불사조의 잿불 · 거점 방어 회복", True, battle_time + 1.6)
                if result is False:
                    end_battle(cleared=False, outcome="거점 방어 실패")
                    route_notice = "거점 방어 포인트를 모두 잃었습니다. 다시 도전할 수 있습니다."
                elif (result is True
                        and not any(event.kind == "forest-split" for event in boss_phases.visuals(battle_time))
                        and not any(event.kind == "warden-fist-break" for event in forest_patterns.visuals(battle_time))
                        and not _finishing_skill_effects(combat, battle_time)):
                    begin_victory()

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
                    draw_arena=lambda: draw_lab_arena(renderer, lab, lab_sprites, monster_sprites,
                                                      mouse=(mouse_x, mouse_y)),
                )
            elif user.scene == 0:
                title_image.draw(WIDTH // 2, HEIGHT // 2, WIDTH, HEIGHT)
                draw_fullscreen_button(window, shop_fonts[1], (mouse_x, mouse_y))
                draw_lab_entry(shop_fonts[1], (mouse_x, mouse_y))
            elif user.scene == STARTER_SELECTION_SCENE:
                draw_starter_selection(user, portraits, definitions, (*shop_fonts, formation_font),
                                       mouse=(mouse_x, mouse_y))
            elif user.scene == REGION_COIN_SCENE:
                elapsed = None if coin_flipped_at is None else frame_now - coin_flipped_at
                draw_coin_draw(region, user.expedition.coins, (*shop_fonts, formation_font), (mouse_x, mouse_y),
                               elapsed, purse=user.expedition.purse)
            elif user.scene == COIN_EXCHANGE_SCENE:
                carry = region in dungeon.NEXT_REGION and dungeon.route_boss_cleared(user.pos)
                draw_coin_exchange(user.expedition.coins, user.expedition.offers, (*shop_fonts, formation_font),
                                   (mouse_x, mouse_y), exchange_out, exchange_in, carry=carry, outcome=battle_outcome)
            elif user.scene == 1:
                draw_exploration_route(route_image, region, visited_rooms, user.pos, route_title_font, shop_fonts[1],
                                       route_notice, current=user.expedition.current_room, mouse=(mouse_x, mouse_y), user=user,
                                       fullscreen=is_fullscreen(window))
            elif user.scene == OPERATION_PREVIEW_SCENE:
                room_number, room, schedule, lanes = selected_operation
                draw_operation_preview(dungeon.dungeon_map, room, schedule, user.battle_party, portraits,
                                       (*shop_fonts, formation_font), mouse=(mouse_x, mouse_y),
                                       elite=room.elite, lanes=lanes,
                                       starting_resources=user.expedition_resources(room_number),
                                       expedition=user.expedition, room_number=room_number)
            elif user.scene == FORMATION_SCENE:
                formation.draw(user, portraits, skill_icons, definitions, (*shop_fonts, formation_font),
                               mouse=(mouse_x, mouse_y))
            elif user.scene == EXPEDITION_NODE_SCENE:
                room_number, kind, node = active_expedition_node
                reasons = tuple(choice_unavailable(user, choice, room_number=room_number) for choice in node.choices)
                draw_expedition_node(
                    (*shop_fonts, formation_font), node, reasons, mouse=(mouse_x, mouse_y), kind=kind, region=region,
                    art=room_art[node.art_name], supplies=room_art["workbench-supplies"] if kind == "camp" else None,
                    gold=user.money, hope=user.hope, light=user.expedition.projected_light(room_number),
                )
            elif user.scene == BATTLE_REWARD_SCENE:
                draw_exploration_route(route_image, region, visited_rooms, user.pos, route_title_font, shop_fonts[1],
                                       current=user.expedition.current_room)
                draw_battle_rewards(renderer, user, (*shop_fonts, route_title_font), reward_view, monotonic(),
                                    mouse=(mouse_x, mouse_y))
            elif user.scene == RECRUITMENT_SCENE:
                draw_recruitment(user, reward_ticket.role, reward_ticket.candidates, recruitment_selected,
                                 portraits, definitions, (*shop_fonts, formation_font),
                                 mouse=(mouse_x, mouse_y), skill_icons=skill_icons)
            elif user.scene == RELIC_SCENE:
                if relic_mode == "shop":
                    draw_relic_shop(user, relic_offers, (*shop_fonts, formation_font), relic_icons,
                                    mouse=(mouse_x, mouse_y), selected=selected_relic_slot, notice=relic_notice,
                                    art=room_art["relic-dealer"])
                else:
                    draw_exploration_route(route_image, region, visited_rooms, user.pos, route_title_font, shop_fonts[1],
                                           current=user.expedition.current_room)
                    can_reroll = relic_mode in ("reward", "treasure") and any(
                        number not in relic_offers for number in user.available_relics()
                    )
                    notice = relic_notice
                    if relic_mode == "inventory":
                        charges = []
                        if user.has_relic(17):
                            charges.append(f"잿불 {int(user.ember_available)}/1")
                        if user.has_relic(20):
                            charges.append(f"주사위 {user.relic_rerolls}/2")
                        notice = "  ·  ".join(charges)
                    draw_relic_screen(
                        RELICS, user.item, relic_offers, relic_mode, (*shop_fonts, formation_font), relic_icons,
                        rerolls=user.relic_rerolls if can_reroll else 0,
                        mouse=(mouse_x, mouse_y), scroll=relic_page, notice=notice,
                    )
            elif user.scene == 2:
                dungeon.dungeon_map.draw(WIDTH // 2, HEIGHT // 2)
                light = user.expedition.light
                show_lane_guide = preview_override is True and light < MAX_LIGHT
                if preview_visible() and not show_lane_guide:
                    draw_enemy_lanes(enemy_lane_preview)
                boss_events = (*cave_patterns.visuals(battle_time), *boss_phases.visuals(battle_time),
                               *forest_patterns.visuals(battle_time), *castle_patterns.visuals(battle_time))
                detached_bosses = {id(monster) for monster in monsters if forest_patterns.is_detached(monster)}
                boss_poses = {id(event.monster): pose for event in boss_events
                              if (pose := boss_pose(event, battle_time, detached=id(event.monster) in detached_bosses))
                              is not None}
                deployed = [character for character in user.character if character.deployed]
                hovered = dungeon.cell_at(mouse_x, mouse_y)
                preview_cells = ()
                device_cells = ()
                occupants = (*user.character, *combat.devices.items)
                if device_slot is not None:
                    spec = character_skill(inspected_character.profile, device_slot)
                    high_ground = spec.effect == "typewriter"
                    device_cells = draw_device_previews(
                        combat.devices, inspected_character, spec, hovered, user.character,
                        elevated_tiles if high_ground else boss_ground_tiles,
                        tile_polygon=_battle_tile_polygon if high_ground else _monster_tile_polygon,
                        ground_position=_ground_effect_position,
                    )
                    if not high_ground:
                        _restore_raised_terrain(renderer)
                elif dragged_character is not None:
                    if pending_pos is not None and dungeon.can_place(pending_pos, occupants, dragged_character):
                        preview_cells = draw_attack_range(
                            dragged_character, range_overlay, pos=pending_pos, direction=selected_direction)
                        _draw_barrage_preview(dragged_character, pending_pos, selected_direction,
                                              dungeon.battle_cells, _ground_effect_position)
                elif inspected_character is not None and inspected_character.deployed:
                    preview_cells = draw_attack_range(inspected_character, range_overlay)
                    _draw_barrage_preview(inspected_character, inspected_character.pos, inspected_character.direction,
                                          dungeon.battle_cells, _ground_effect_position)
                if _draw_skill_ranges(deployed, combat, battle_time, tile_polygon=_monster_tile_polygon,
                                      ground_position=_ground_effect_position, airborne_only=False):
                    _restore_raised_terrain(renderer, preview_cells, range_overlay)
                _draw_skill_ranges((), combat, battle_time, tile_polygon=_battle_tile_polygon,
                                   ground_position=_ground_effect_position, airborne_only=True)
                units = [
                    (dungeon.battle_cells[tuple(character.pos)]["pico2d_center"][1], character)
                    for character in deployed
                ]
                units.extend((monster_screen_position(monster)[1], monster) for monster in monsters)
                units.extend((_device_foot(device)[1], device) for device in combat.devices.items)
                ordered_units = sorted(units, key=lambda entry: (getattr(entry[1], "airborne", False), -entry[0]))
                pico2d.SDL_SetRenderDrawBlendMode(renderer, pico2d.SDL_BLENDMODE_BLEND)
                draw_boss_effects(renderer, boss_events, battle_time, tile_polygon=_boss_tile_polygon,
                                  position_on_map=attack_effect_screen_position, monster_position=monster_effect_position,
                                  behind_units=True)
                for _, unit in ordered_units:
                    if isinstance(unit, TacticalDevice):
                        if unit.body is not None:
                            draw_contact_shadow(renderer, *_ground_effect_position(unit.pos))
                        continue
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
                    if isinstance(unit, TacticalDevice):
                        draw_device(unit, battle_time, _device_foot(unit))
                    elif unit.race == "monster":
                        draw_monster(unit, monster_sprites, pose=boss_poses.get(id(unit)),
                                     detached=id(unit) in detached_bosses, immunity_time=battle_time)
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
                draw_sniper_field(combat, deployed, battle_time, ground_position=_ground_effect_position,
                                  position_on_map=attack_effect_screen_position, monster_position=monster_effect_position)
                draw_hostile_projectiles(combat.hostile_projectiles, position_on_map=attack_effect_screen_position,
                                         monster_position=monster_effect_position)
                draw_skill_source_events(combat.effects, battle_time, position_on_map=attack_effect_screen_position,
                                         monster_position=monster_effect_position)
                for effect, options in skill_origins:
                    draw_skill_two_motion(*effect, **options, source_only=True)
                draw_monster_splits(split_bursts, battle_time)
                draw_boss_effects(renderer, boss_events, battle_time, tile_polygon=_boss_tile_polygon,
                                  position_on_map=attack_effect_screen_position, monster_position=monster_effect_position)
                _draw_skill_hits(combat.effects, battle_time, position_on_map=attack_effect_screen_position)
                for _, unit in ordered_units:
                    if isinstance(unit, TacticalDevice):
                        if unit.body is not None:
                            draw_unit_bars(unit.body, now=battle_time)
                    else:
                        draw_unit_bars(unit, now=battle_time)
                lighting.draw(light, (attack_effect_screen_position(unit.pos, elevated=True)[:2]
                                      for unit in deployed if unit.hp > 0))
                if show_lane_guide:
                    draw_enemy_lanes(enemy_lane_preview)
                if light <= 2 and (device_cells or preview_cells):
                    draw_skill_cells(device_cells or preview_cells, tile_polygon=_battle_tile_polygon, style="support")
                if dragged_character is not None:
                    draw_placement_tiles(occupants, pending_pos if pending_pos is not None else hovered,
                                         dragged_character, light=light, only_hovered=pending_pos is not None)
                draw_battle_ui(
                    hud_panel, hud_digits, battle_cards,
                    cost=user.cost,
                    defense_points=user.hp,
                    remaining_enemies=len(monsters) + len(pending_monsters),
                    selected=dragged_character or inspected_character,
                    deployment_cost=user.deployment_cost,
                    label_font=formation_font,
                )
                draw_ui_rect((16, 544, 105, 30), (19, 29, 37, 242))
                draw_lantern(31, 559, light=light)
                formation_font.draw(46, HEIGHT - 1 - 559, f"등불 {light}/{MAX_LIGHT}",
                                    (244, 174, 119) if light <= 2 else (232, 211, 158))
                battle_room = dungeon.route_rooms[user.battle_room]
                if victory_started_at is None:
                    draw_enemy_lane_toggle(formation_font, (mouse_x, mouse_y), visible=preview_visible())
                    draw_battle_controls(formation_font, (mouse_x, mouse_y), paused=battle_paused, speed=battle_speed)
                    draw_next_threat(formation_font, pending_monsters, battle_time, cells=dungeon.battle_cells,
                                     elite=battle_room.elite and battle_time < preview_until)
                has_room_title = bool(battle_room.title) and (
                    region in dungeon.REGION_ENCOUNTERS or battle_room.map_type == dungeon.MapType.BOSS
                )
                if has_room_title:
                    color = (245, 216, 196) if region == dungeon.CASTLE_REGION else (232, 239, 209)
                    shop_fonts[1].draw(24, HEIGHT - 43, battle_room.title, color)
                    if region == dungeon.CASTLE_REGION:
                        formation_font.draw(24, HEIGHT - 64, "보라색 칸은 남은 방어막 타수", (219, 184, 251))
                if (any(profile in dungeon.AIRBORNE_STATS for profile in battle_room.monsters)
                        or any(profile in dungeon.AIRBORNE_STATS for _, profile, _, _ in pending_monsters)
                        or any(monster.airborne for monster in monsters)):
                    hint_y = 84 if region == dungeon.CASTLE_REGION else 65 if has_room_title else 43
                    formation_font.draw(24, HEIGHT - hint_y, "공중 적 · 원거리 요격", (183, 224, 246))
                if inspected_character is not None and inspected_character.deployed and device_slot is None:
                    draw_character_actions(inspected_character, skill_icons, shop_fonts[1], definitions,
                                           mouse=(mouse_x, mouse_y), barraging=combat.snipers.barraging(inspected_character))
                if dragged_character is not None:
                    if pending_pos is not None:
                        cell = dungeon.battle_cells[pending_pos]
                        x, y = cell["pico2d_center"]
                        center_x, center_y = direction_selector_center(cell)
                        direction_images[selected_direction or "idle"].draw(
                            center_x, HEIGHT - 1 - center_y, DIRECTION_SIZE, DIRECTION_SIZE,
                        )
                    elif dungeon.can_place(hovered, occupants, dragged_character):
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
                notice = skill_notice if skill_notice and battle_time < skill_notice[2] else None
                if notice is None and device_slot is not None:
                    effect = character_skill(inspected_character.profile, device_slot).effect
                    terrain = "고지대" if effect == "typewriter" else "지상"
                    notice = (f"{DEVICE_LABELS[effect]} · {terrain} 칸 클릭  /  우클릭 취소", True, 0)
                notice_coin = None
                if notice is None and victory_started_at is None:
                    if coin_notice and frame_now >= coin_notice[2]:
                        coin_notice = None
                    if coin_notice is None and user.expedition.pending_notices:
                        symbol, message = user.expedition.pending_notices.popleft()
                        coin = next(c for c in user.expedition.coins if c.symbol == symbol)
                        coin_notice = coin, message, frame_now + 1.6
                    if coin_notice:
                        notice_coin, message, expires = coin_notice
                        notice = (message, not notice_coin.harmful, expires)
                if notice is not None:
                    message, activated, _ = notice
                    font = shop_fonts[1]
                    icon_width = 26 if notice_coin else 0
                    width = text_width(font, message) + 24 + icon_width
                    rect = ((WIDTH - width) // 2, 60, width, 30)
                    ink = (182, 238, 192) if activated else (250, 204, 146)
                    if notice_coin:
                        ink = coin_polarity(notice_coin)[2]
                    draw_ui_rect(rect, (16, 28, 41, 246))
                    draw_ui_rect(rect, (*ink, 255), filled=False)
                    if notice_coin:
                        draw_fortune_coin(notice_coin.symbol, rect[0] + 18, rect[1] + 15)
                    draw_centered_text(font, message, (WIDTH + icon_width) // 2, rect[1] + 15, ink)
                if victory_started_at is not None:
                    draw_victory(renderer, shop_fonts[0], shop_fonts[1], monotonic() - victory_started_at,
                                 user.hp, user.defense_capacity)
            presenter.present()
            delay(1 / 60)
    finally:
        title_image = None
        route_image = None
        hud_panel = None
        hud_digits = None
        range_overlay = None
        portraits.clear()
        room_art.clear()
        relic_icons.clear()
        battle_cards.clear()
        for font in (*shop_fonts, formation_font, route_title_font):
            if font is not None:
                font.close()
        skill_icons.clear()
        lab_sprites.clear()
        sprites.clear()
        monster_sprites.clear()
        combat.clear()
        monsters.clear()
        pending_monsters.clear()
        direction_images.clear()
        release_skill_vfx()
        release_device_images()
        dungeon.clear_map()
        dungeon.route_cover = None
        if lighting is not None:
            lighting.close()
        if presenter is not None:
            presenter.close()
        if music is not None:
            music.close()
        if audio is not None:
            audio.close()
        close_canvas()


if __name__ == "__main__":
    main()
