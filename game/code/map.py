import json
import random
from collections import Counter, deque
from dataclasses import dataclass, field
from enum import IntEnum
from functools import lru_cache
from itertools import product
from pathlib import Path

import pico2d
from pico2d import load_image
from boss_phases import CASTLE_OVERLORD, FOREST_SPLIT_BOSS
from character import Player
from expedition_nodes import ExpeditionNode, expedition_node
from monster import BLOOM_SPROUT, SPLIT_BLOOM, Monster
from pixel_assets import pixel_asset
from ui_drawing import draw_ui_rect, rect_contains


class MapType(IntEnum):
    START = 0
    BATTLE = 1
    SHOP = 2
    TREASURE = 3
    BOSS = 4
    CAMP = 5
    EVENT = 6


class TileType(IntEnum):
    BLOCKED = 0
    GROUND = 1
    ELEVATED = 2


DEPLOYABLE_TILES = (TileType.GROUND, TileType.ELEVATED)
CAVE_REGION = "cave"
FOREST_REGION = "forest"
CASTLE_REGION = "castle"
NEXT_REGION = {CAVE_REGION: FOREST_REGION, FOREST_REGION: CASTLE_REGION}
ELITE_HP_MULTIPLIER = 1.25


@dataclass
class Room:
    map_type: MapType
    left: int
    top: int
    map_index: int | None = None
    monsters: dict[str, int] = field(default_factory=dict)
    shop_items: list[int] = field(default_factory=list)
    treasure_items: list[int] = field(default_factory=list)
    region: str = CAVE_REGION
    title: str = ""
    cave_depth: int | None = None
    elite: bool = False
    expedition_node: ExpeditionNode | None = None


GAME_DIRECTORY = Path(__file__).resolve().parents[1]
METADATA_DIRECTORY = GAME_DIRECTORY.parent / "metadata"
MONSTER_MOTION = json.loads(
    (METADATA_DIRECTORY / "character/monster-motion.json").read_text(encoding="utf-8")
)
MAP_ASSET_DIRECTORY = GAME_DIRECTORY / "asset/map"
MAP_DIRECTORY = MAP_ASSET_DIRECTORY / "stage/main/cave"
ROUTE_DIRECTORY = MAP_ASSET_DIRECTORY / "field/main"
ROUTE_COVER_PATH = MAP_ASSET_DIRECTORY / "field/icon/empty.png"
ROUTE_LAYOUTS = json.loads(
    (METADATA_DIRECTORY / "map/cave-routes.json").read_text(encoding="utf-8")
)
MAP_MANIFEST = {
    entry["number"]: entry
    for entry in json.loads(
        (METADATA_DIRECTORY / "map/manifest.json").read_text(encoding="utf-8")
    )["maps"]
}
BATTLE_MAP_NUMBERS = [
    number for number, entry in MAP_MANIFEST.items() if entry["category"] == "battle"
]
BOSS_MAP_NUMBERS = [
    number for number, entry in MAP_MANIFEST.items() if entry["category"] == "boss"
]
RELIC_NUMBERS = [
    relic["number"]
    for relic in json.loads(
        (METADATA_DIRECTORY / "item/relics.json").read_text(encoding="utf-8")
    )["relics"]
]
START_ROOM_NUMBER = 0
ROOM_SIZE = ROUTE_LAYOUTS["room_size"]
# All opening maps have a shared ground interception point and an elevated firing lane.
CAVE_OPENING_MAPS = (0, 1, 2, 3, 4, 5, 9)

GOBLIN = "goblin-scout"
SKELETON = "armored-skeleton"
CAVE_HOUND = "cave-hound"
CRYSTAL_SCARAB = "crystal-scarab"
CAVE_DRILL_BOSS = "cave-drill-boss"
CAVE_STALACTITE_BAT_BOSS = "cave-stalactite-bat-boss"
CAVE_CENTIPEDE_BOSS = "cave-centipede-boss"
CAVE_LAMPLIGHTER_BOSS = "cave-lamplighter-boss"
CASTLE_IMP = "castle-imp"
CASTLE_KNIGHT = "castle-knight"
CASTLE_TREASURE_GOLD = 8
CAVE_BAT, CAVE_MOTH, CAVE_WISP = "cave-bat", "cave-moth", "cave-wisp"
FOREST_BUTTERFLY, FOREST_HORNET, FOREST_FIREFLY = "forest-butterfly", "forest-hornet", "forest-firefly"
FOREST_WARDEN_BOSS = "forest-warden-boss"
FOREST_ANTLER_BOSS = "forest-antler-boss"
FOREST_CARAPACE_BOSS = "forest-carapace-boss"
CASTLE_EYE, CASTLE_WRAITH = "castle-eye", "castle-wraith"
FOREST_BOSS_ROOT = (4, -2)
# Both branches leave the altar on connected ground and reunite at the exit.
FOREST_BOSS_BRANCHES = (
    (FOREST_BOSS_ROOT, (4, -3), (4, -4), (4, -5), (5, -5), (6, -5), (7, -5), (7, -4), (8, -4)),
    (FOREST_BOSS_ROOT, (3, -2), (3, -3), (3, -4), (3, -5), (4, -5), (5, -5), (6, -5),
     (6, -4), (7, -4), (7, -3), (8, -3), (8, -4)),
)

AIRBORNE_PROFILES = {
    CAVE_REGION: (CAVE_BAT, CAVE_MOTH, CAVE_WISP),
    FOREST_REGION: (FOREST_BUTTERFLY, FOREST_HORNET, FOREST_FIREFLY),
    CASTLE_REGION: (CASTLE_IMP, CASTLE_EYE, CASTLE_WRAITH),
}
_RANGED_FLIGHT_ARC = ((0, 0), (-1, -1), (0, -1), (1, -1), (0, -2))
AIRBORNE_STATS = {
    CAVE_BAT: {"moveSpeed": .76, "attackSpeed": 1.15, "damage": 5},
    CAVE_MOTH: {"moveSpeed": .59, "attackSpeed": .86, "damage": 7},
    CAVE_WISP: {"moveSpeed": .66, "attackSpeed": .93, "damage": 6,
                "projectile_speed": 4.0, "damage_type": "arts", "attackRange": _RANGED_FLIGHT_ARC},
    CAVE_STALACTITE_BAT_BOSS: {"moveSpeed": .32, "attackSpeed": .84, "damage": 12},
    FOREST_BUTTERFLY: {"moveSpeed": .65, "attackSpeed": .92, "damage": 9},
    FOREST_HORNET: {"moveSpeed": .94, "attackSpeed": 1.24, "damage": 10},
    FOREST_FIREFLY: {"moveSpeed": .72, "attackSpeed": 1.0, "damage": 10,
                     "projectile_speed": 4.5, "damage_type": "arts", "attackRange": _RANGED_FLIGHT_ARC},
    CASTLE_IMP: {"moveSpeed": .79, "attackSpeed": 1.25, "damage": 12},
    CASTLE_EYE: {"moveSpeed": .54, "attackSpeed": .82, "damage": 16,
                 "projectile_speed": 3.5, "damage_type": "arts", "attackRange": _RANGED_FLIGHT_ARC},
    CASTLE_WRAITH: {"moveSpeed": .69, "attackSpeed": .95, "damage": 14},
}


@dataclass(frozen=True)
class _CaveEncounter:
    waves: tuple[tuple[str, ...], ...]
    wave_hp: tuple[int, ...]
    spacing: float
    breather: float
    air: tuple[tuple[int, str, int], ...]


# Each cavern's geometry stays randomized. Threat climbs after cleared battles.
_CAVE_ENCOUNTERS = (
    _CaveEncounter(
        ((GOBLIN, GOBLIN),
         (GOBLIN, CAVE_HOUND, GOBLIN),
         (GOBLIN, SKELETON, GOBLIN)),
        (42, 52, 65), 3.5, 12.0,
        ((1, CAVE_BAT, 30),),
    ),
    _CaveEncounter(
        ((GOBLIN, GOBLIN, GOBLIN),
         (GOBLIN, CAVE_HOUND, SKELETON),
         (GOBLIN, CAVE_HOUND, SKELETON, GOBLIN)),
        (50, 62, 72), 3.0, 11.0,
        ((1, CAVE_BAT, 35), (2, CAVE_MOTH, 43)),
    ),
    _CaveEncounter(
        ((GOBLIN, GOBLIN, CAVE_HOUND),
         (GOBLIN, CAVE_HOUND, SKELETON, GOBLIN),
         (GOBLIN, CAVE_HOUND, SKELETON, GOBLIN, CRYSTAL_SCARAB)),
        (58, 70, 84), 2.75, 10.5,
        ((0, CAVE_BAT, 39), (1, CAVE_WISP, 44), (2, CAVE_MOTH, 50)),
    ),
    _CaveEncounter(
        ((GOBLIN, GOBLIN, CAVE_HOUND, SKELETON),
         (GOBLIN, CAVE_HOUND, SKELETON, GOBLIN, CRYSTAL_SCARAB),
         (GOBLIN, CAVE_HOUND, SKELETON, GOBLIN, CAVE_HOUND, CRYSTAL_SCARAB)),
        (68, 81, 95), 2.5, 9.5,
        ((0, CAVE_BAT, 45), (1, CAVE_WISP, 50), (2, CAVE_MOTH, 57)),
    ),
)

CAVE_BOSS_HP = {
    CAVE_DRILL_BOSS: 420,
    CAVE_STALACTITE_BAT_BOSS: 175,
    CAVE_CENTIPEDE_BOSS: 330,
    CAVE_LAMPLIGHTER_BOSS: 370,
}
CAVE_HP_MULTIPLIERS = {CAVE_HOUND: .75, SKELETON: 1.15, CRYSTAL_SCARAB: 1.30}
CAVE_MONSTER_STATS = {
    GOBLIN: {"attackSpeed": .84, "damage": 6},
    SKELETON: {"moveSpeed": .54, "attackSpeed": .71, "damage": 10},
    CAVE_HOUND: {"moveSpeed": .86, "attackSpeed": 1.21, "damage": 7},
    CRYSTAL_SCARAB: {"moveSpeed": .42, "attackSpeed": .68, "damage": 14},
    CAVE_DRILL_BOSS: {"moveSpeed": .40, "attackSpeed": .68, "damage": 15},
    CAVE_CENTIPEDE_BOSS: {"moveSpeed": .59, "attackSpeed": 1.01, "damage": 12},
    CAVE_LAMPLIGHTER_BOSS: {"moveSpeed": .48, "attackSpeed": .78, "damage": 14},
}
FOREST_BOSS_HP = {
    FOREST_SPLIT_BOSS: 465,
    FOREST_WARDEN_BOSS: 580,
    FOREST_ANTLER_BOSS: 500,
    FOREST_CARAPACE_BOSS: 535,
}
FOREST_MONSTER_STATS = {
    SPLIT_BLOOM: {"moveSpeed": .52, "attackSpeed": .78, "damage": 12},
    BLOOM_SPROUT: {"moveSpeed": .90, "attackSpeed": 1.15, "damage": 6},
    FOREST_SPLIT_BOSS: {
        "moveSpeed": 0.0,
        "attackSpeed": .73,
        "damage": 13,
        "attackRange": ((0, 0), (0, -1), (0, 1), (-1, 0), (1, 0)),
    },
    FOREST_WARDEN_BOSS: {"moveSpeed": .39, "attackSpeed": .70, "damage": 18},
    FOREST_ANTLER_BOSS: {"moveSpeed": .48, "attackSpeed": .89, "damage": 15},
    FOREST_CARAPACE_BOSS: {"moveSpeed": .34, "attackSpeed": .72, "damage": 18},
}
FOREST_ENCOUNTERS = {
    0: ((8, SPLIT_BLOOM, 98), (12, FOREST_BUTTERFLY, 48), (15, BLOOM_SPROUT, 38),
        (20, FOREST_HORNET, 38), (25, SPLIT_BLOOM, 110), (29, BLOOM_SPROUT, 42),
        (33, FOREST_FIREFLY, 52), (38, SPLIT_BLOOM, 118)),
    1: ((8, BLOOM_SPROUT, 40), (12, SPLIT_BLOOM, 106), (16, SPLIT_BLOOM, 110),
        (20, FOREST_BUTTERFLY, 60), (25, FOREST_HORNET, 45), (29, SPLIT_BLOOM, 123),
        (33, BLOOM_SPROUT, 47), (37, SPLIT_BLOOM, 128), (42, FOREST_FIREFLY, 65)),
    2: ((8, BLOOM_SPROUT, 48), (12, BLOOM_SPROUT, 49), (15, FOREST_FIREFLY, 65),
        (18, SPLIT_BLOOM, 140), (21, FOREST_HORNET, 51),
        (24, FOREST_SPLIT_BOSS, FOREST_BOSS_HP[FOREST_SPLIT_BOSS]),
        (30, BLOOM_SPROUT, 55), (36, FOREST_BUTTERFLY, 72), (43, SPLIT_BLOOM, 145)),
    3: ((8, BLOOM_SPROUT, 50), (11, FOREST_BUTTERFLY, 58), (14, SPLIT_BLOOM, 112),
        (18, BLOOM_SPROUT, 53), (21, SPLIT_BLOOM, 120), (25, FOREST_HORNET, 48),
        (28, BLOOM_SPROUT, 56), (32, FOREST_FIREFLY, 60), (36, SPLIT_BLOOM, 128),
        (40, BLOOM_SPROUT, 61)),
    4: ((8, SPLIT_BLOOM, 105), (11, BLOOM_SPROUT, 49), (15, FOREST_BUTTERFLY, 58),
        (18, SPLIT_BLOOM, 115), (22, FOREST_HORNET, 48), (25, BLOOM_SPROUT, 56),
        (29, SPLIT_BLOOM, 125), (32, FOREST_FIREFLY, 61), (36, BLOOM_SPROUT, 61),
        (40, SPLIT_BLOOM, 131), (43, BLOOM_SPROUT, 63)),
    5: ((8, BLOOM_SPROUT, 55), (12, SPLIT_BLOOM, 117), (16, FOREST_BUTTERFLY, 66),
        (19, BLOOM_SPROUT, 60), (22, SPLIT_BLOOM, 128), (25, FOREST_HORNET, 53),
        (28, BLOOM_SPROUT, 61), (31, SPLIT_BLOOM, 137), (34, FOREST_FIREFLY, 66),
        (37, BLOOM_SPROUT, 65), (40, SPLIT_BLOOM, 148), (44, SPLIT_BLOOM, 145)),
}
CASTLE_ENCOUNTERS = {
    0: ((8, CASTLE_IMP, 67), (13, CASTLE_KNIGHT, 126), (18, CASTLE_EYE, 77),
        (24, CASTLE_KNIGHT, 144), (29, CASTLE_WRAITH, 83), (35, CASTLE_KNIGHT, 155)),
    1: ((8, CASTLE_IMP, 76), (12, CASTLE_EYE, 84), (16, CASTLE_KNIGHT, 140),
        (21, CASTLE_KNIGHT, 151), (28, CASTLE_WRAITH, 92), (33, CASTLE_KNIGHT, 172),
        (38, CASTLE_KNIGHT, 157), (43, CASTLE_KNIGHT, 180)),
    2: ((8, CASTLE_IMP, 94), (14, CASTLE_KNIGHT, 171), (20, CASTLE_EYE, 99),
        (28, CASTLE_OVERLORD, 800), (35, CASTLE_WRAITH, 108), (44, CASTLE_KNIGHT, 190)),
    3: ((8, CASTLE_KNIGHT, 144), (12, CASTLE_IMP, 78), (17, CASTLE_KNIGHT, 153),
        (23, CASTLE_WRAITH, 91), (28, CASTLE_EYE, 98), (34, CASTLE_KNIGHT, 173),
        (40, CASTLE_KNIGHT, 182)),
    4: ((8, CASTLE_IMP, 80), (12, CASTLE_KNIGHT, 147), (17, CASTLE_EYE, 88),
        (23, CASTLE_KNIGHT, 160), (28, CASTLE_KNIGHT, 164), (34, CASTLE_WRAITH, 98),
        (39, CASTLE_KNIGHT, 178), (45, CASTLE_KNIGHT, 184)),
    5: ((8, CASTLE_KNIGHT, 143), (13, CASTLE_WRAITH, 90), (17, CASTLE_IMP, 82),
        (23, CASTLE_KNIGHT, 154), (28, CASTLE_EYE, 93), (34, CASTLE_WRAITH, 100),
        (40, CASTLE_KNIGHT, 172), (46, CASTLE_KNIGHT, 181)),
    6: ((8, CASTLE_EYE, 84), (12, CASTLE_KNIGHT, 145), (16, CASTLE_IMP, 83),
        (22, CASTLE_KNIGHT, 161), (26, CASTLE_WRAITH, 99), (31, CASTLE_EYE, 99),
        (36, CASTLE_KNIGHT, 171), (42, CASTLE_WRAITH, 105), (47, CASTLE_KNIGHT, 181)),
}
REGION_ENCOUNTERS = {FOREST_REGION: FOREST_ENCOUNTERS, CASTLE_REGION: CASTLE_ENCOUNTERS}
CASTLE_MONSTER_STATS = {
    CASTLE_KNIGHT: {"moveSpeed": .52, "attackSpeed": .82, "damage": 18, "hit_armor": 5},
    CASTLE_OVERLORD: {"moveSpeed": .43, "attackSpeed": .74, "damage": 23, "hit_armor": 12},
}

map_index = BATTLE_MAP_NUMBERS[0]
map_type = MapType.START
dungeon_map = None
battle_cells = {}
battle_grid = {}
battle_entrances: list[tuple[int, int]] = []
battle_goals: list[tuple[int, int]] = []
_monster_routes: dict[tuple[int, int], tuple[tuple[int, int], ...] | None] = {}
_monster_portals: dict[tuple[int, int], set[tuple[int, int]]] = {}
_authored_enemy_lanes: list[tuple[tuple[int, int], ...]] = []
_authored_air_lanes: list[tuple[tuple[int, int], ...]] = []
route_rooms: list[Room] = []
route_links = []
route_neighbors = []
route_cover = None

@lru_cache(maxsize=2)
def _region_maps(region):
    if region == CAVE_REGION:
        return MAP_MANIFEST
    manifest = json.loads((METADATA_DIRECTORY / f"map/{region}-manifest.json").read_text(encoding="utf-8"))
    return {entry["number"]: entry for entry in manifest["maps"]}


def _map_layout(entry):
    return json.loads((GAME_DIRECTORY.parent / entry["metadata"]).read_text(encoding="utf-8"))


@lru_cache(maxsize=6)
def _region_enemy_lanes(region, *, airborne=False):
    suffix = "air-enemy-routes" if airborne else "enemy-routes"
    path = METADATA_DIRECTORY / f"map/{region}-{suffix}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def _walking_tile(cell):
    return cell["tileType"] in DEPLOYABLE_TILES or cell.get("source_tile_key") == "tile_toxic"


def _legal_enemy_lane(path, painted_entrances, *, airborne=False):
    if (len(path) < 2 or len(set(path)) != len(path)
            or path[0] not in battle_entrances or path[-1] not in battle_goals):
        return False
    if set(path[1:-1]) & (painted_entrances | set(battle_goals)):
        return False
    if airborne:
        return (all(battle_cells.get(tile, {}).get("passable_mask") in ("ALL", "FLY_ONLY") for tile in path)
                and all(max(abs(x - nx), abs(y - ny)) == 1 for (x, y), (nx, ny) in zip(path, path[1:])))
    if not all(battle_cells.get(tile, {}).get("walkable") for tile in path):
        return False
    for current, following in zip(path, path[1:]):
        portals = _monster_portals.get(current, ())
        if following in portals:
            continue
        if portals and battle_cells[current]["tileType"] not in DEPLOYABLE_TILES:
            return False
        if abs(current[0] - following[0]) + abs(current[1] - following[1]) != 1:
            return False
        if following != path[-1] and following not in _monster_portals and not _walking_tile(battle_cells[following]):
            return False
    return True


def load_map(index=None, map_kind=MapType.BATTLE, *, region=CAVE_REGION):
    global dungeon_map, map_index, map_type, battle_cells, battle_grid

    index = map_index if index is None else index
    entry = _region_maps(region)[index]
    dungeon_map = load_image(str(pixel_asset(GAME_DIRECTORY / entry["file"])))
    layout = _map_layout(entry)
    # Match character coordinates: negative y points down the grid.
    battle_cells = {(cell["column"], -cell["row"]): cell for cell in layout["cells"]}
    battle_grid = layout["grid"]
    battle_entrances[:] = [(column, -row) for column, row in layout["entrances"]]
    battle_goals[:] = [(column, -row) for column, row in layout["goals"]]
    painted_entrances = set(battle_entrances)
    _monster_routes.clear()
    _monster_portals.clear()
    _authored_enemy_lanes.clear()
    _authored_air_lanes.clear()
    source_routes = [route for route in layout.get("routes", []) if route["motion_mode"] == "WALK"]
    for route in source_routes:
        current = (route["start"][0], -route["start"][1])
        disappearing = False
        for checkpoint in route["checkpoints"]:
            kind = checkpoint["type"]
            if kind == "DISAPPEAR":
                disappearing = True
            elif kind in ("MOVE", "APPEAR_AT_POS"):
                column, row = checkpoint["position"]
                destination = (column, -row)
                if kind == "APPEAR_AT_POS" and disappearing:
                    if all(point in battle_cells and battle_cells[point]["walkable"] for point in (current, destination)):
                        _monster_portals.setdefault(current, set()).add(destination)
                    disappearing = False
                current = destination
    if not battle_entrances:
        # Some boss maps place enemies directly on recorded route starts instead of red gates.
        battle_entrances[:] = list(dict.fromkeys(
            (route["start"][0], -route["start"][1]) for route in source_routes
            if (route["end"][0], -route["end"][1]) in battle_goals
            and (route["start"][0], -route["start"][1]) in battle_cells
            and battle_cells[(route["start"][0], -route["start"][1])]["walkable"]
        ))
    for layout_path in _region_enemy_lanes(region).get(str(index), ()):
        lane = tuple((column, -row) for column, row in layout_path)
        if _legal_enemy_lane(lane, painted_entrances):
            _authored_enemy_lanes.append(lane)
            _monster_routes.setdefault(lane[0], lane)
    for layout_path in _region_enemy_lanes(region, airborne=True).get(str(index), ()):
        lane = tuple((column, -row) for column, row in layout_path)
        if _legal_enemy_lane(lane, painted_entrances, airborne=True):
            _authored_air_lanes.append(lane)
    if not _authored_enemy_lanes:
        for entrance in battle_entrances:
            monster_route(entrance)
    map_index = index
    map_type = map_kind
    return dungeon_map


def clear_map():
    global dungeon_map, map_type

    dungeon_map = None
    battle_cells.clear()
    battle_grid.clear()
    battle_entrances.clear()
    battle_goals.clear()
    _monster_routes.clear()
    _monster_portals.clear()
    _authored_enemy_lanes.clear()
    _authored_air_lanes.clear()
    map_type = MapType.START


def monster_route(start=None):
    """Return a gate's primary route or resolve a path for an unconfigured start."""
    if start is None:
        spawns = monster_spawns()
        if not spawns:
            return None
        start = random.choice(spawns)
    start = tuple(start)
    if start not in _monster_routes:
        _monster_routes[start] = None
        goals = set(battle_goals)
        start_cell = battle_cells.get(start)
        if start_cell and start_cell["walkable"] and (
            start_cell["tileType"] in DEPLOYABLE_TILES or start in battle_entrances or start in goals
        ):
            pending = deque([start])
            previous = {start: None}
            distances = {start: 0}
            while pending:
                current = pending.popleft()
                if current in goals:
                    points = []
                    while current is not None:
                        points.append(current)
                        current = previous[current]
                    _monster_routes[start] = tuple(reversed(points))
                    break
                x, y = current
                portals = _monster_portals.get(current, ())
                neighbors = [(point, 0) for point in sorted(portals)]
                # A non-deployable portal entrance is for teleporting, not a road shortcut.
                if not portals or battle_cells[current]["tileType"] in DEPLOYABLE_TILES:
                    neighbors.extend((point, 1) for point in ((x + 1, y), (x, y - 1), (x - 1, y), (x, y + 1)))
                for neighbor, distance in neighbors:
                    cell = battle_cells.get(neighbor)
                    if cell is None or not cell["walkable"]:
                        continue
                    if distance != 0 and not _walking_tile(cell) and neighbor not in goals and neighbor not in _monster_portals:
                        continue
                    candidate = distances[current] + distance
                    if candidate < distances.get(neighbor, float("inf")):
                        previous[neighbor] = current
                        distances[neighbor] = candidate
                        if distance == 0:
                            pending.appendleft(neighbor)
                        else:
                            pending.append(neighbor)
    route = _monster_routes[start]
    if route is None:
        return None
    return route[0], route[-1], list(route)


def monster_spawns():
    """Only entrances with a traversable ground route can spawn our walking monsters."""
    if _authored_enemy_lanes:
        used = {lane[0] for lane in _authored_enemy_lanes}
        return [entrance for entrance in battle_entrances if entrance in used]
    return [entrance for entrance in battle_entrances if monster_route(entrance) is not None]


def _elevated_attack_areas(positions):
    archer = Player(profile="2-archer", attackSpeed=0, damage=0, hp=1, cost=0)
    return tuple(archer.attack_cells(pos=pos, direction=facing)
                 for pos in positions for facing in ("down", "up", "left", "right"))


def _air_cover(lane, firing_areas):
    before_exit = set(lane[:-1])
    return max((len(before_exit & area) for area in firing_areas), default=0)


def _current_elevated_attack_areas():
    return _elevated_attack_areas(pos for pos, cell in battle_cells.items()
                                  if cell["tileType"] == TileType.ELEVATED)


def _airborne_lanes(lanes, firing_areas=None):
    if firing_areas is None:
        firing_areas = _current_elevated_attack_areas()
    covered = tuple(lane for lane in lanes if _air_cover(lane, firing_areas) >= 2)
    return covered or lanes


def enemy_spawn_lanes(*, airborne=False):
    """Read the encounter's configured lanes in spawn priority order."""
    lanes = tuple(_authored_enemy_lanes) or tuple(tuple(monster_route(start)[2]) for start in monster_spawns())
    return (*_authored_air_lanes, *_airborne_lanes(lanes)) if airborne else lanes


def airborne_spawns():
    """Return flight-specific gates and gates with a usable ground approach."""
    lanes = tuple(tuple(monster_route(start)[2]) for start in monster_spawns())
    return list(dict.fromkeys(lane[0] for lane in (*_authored_air_lanes, *_airborne_lanes(lanes))))


def monster_teleports(route):
    """Destination indices that use explicitly recorded portal links, never walking segments."""
    return {index for index in range(1, len(route))
            if tuple(route[index]) in _monster_portals.get(tuple(route[index - 1]), ())}


def forest_boss_branch_paths():
    """Read the two authored walking paths across the active forest altar."""
    return tuple(path for path in FOREST_BOSS_BRANCHES
                 if path[-1] in battle_goals and all(battle_cells.get(point, {}).get("walkable") for point in path))


def forest_split_routes(parent):
    """Read the two authored routes from the forest altar for a rooted split."""
    if tuple(parent.pos) != FOREST_BOSS_ROOT:
        return ()
    return tuple((path[0], path[-1], path) for path in forest_boss_branch_paths())


def _base_monster_spawn_schedule(room):
    if room.map_type not in (MapType.BATTLE, MapType.BOSS):
        return []
    if room.region in REGION_ENCOUNTERS:
        encounters = REGION_ENCOUNTERS[room.region][room.map_index]
        if room.region == FOREST_REGION and room.map_type == MapType.BOSS:
            boss = next((profile for profile in room.monsters if profile in FOREST_BOSS_HP), FOREST_SPLIT_BOSS)
            return [(at, boss, FOREST_BOSS_HP[boss]) if profile == FOREST_SPLIT_BOSS else (at, profile, hp)
                    for at, profile, hp in encounters]
        return list(encounters)
    first_spawn = 8.0
    if room.map_type == MapType.BOSS:
        bosses = (profile for profile, count in room.monsters.items() for _ in range(count))
        return [(first_spawn + index * 2.5, profile, CAVE_BOSS_HP.get(profile, 100))
                for index, profile in enumerate(bosses)]

    depth = min(room.cave_depth or 0, len(_CAVE_ENCOUNTERS) - 1)
    encounter = _CAVE_ENCOUNTERS[depth]
    schedule = []
    for index, (wave, hp) in enumerate(zip(encounter.waves, encounter.wave_hp, strict=True)):
        schedule.extend((first_spawn + offset * encounter.spacing, profile,
                         round(hp * CAVE_HP_MULTIPLIERS.get(profile, 1)))
                        for offset, profile in enumerate(wave))
        last_spawn = schedule[-1][0]
        schedule.extend((last_spawn + 1.5, profile, hp)
                        for wave_index, profile, hp in encounter.air if wave_index == index)
        first_spawn = last_spawn + encounter.breather
    return schedule


def monster_spawn_schedule(room):
    """Return (battle time, profile, HP) entries for all waves in this room."""
    schedule = _base_monster_spawn_schedule(room)
    if room.elite:
        return [(at, profile, round(hp * ELITE_HP_MULTIPLIER)) for at, profile, hp in schedule]
    return schedule


def _forest_boss_lane(profile):
    branches = forest_boss_branch_paths()
    if branches:
        return branches[-1] if profile == FOREST_CARAPACE_BOSS else branches[0]
    plan = monster_route(FOREST_BOSS_ROOT)
    return tuple(plan[2]) if plan else ()


def _cover_cave_gates(planned, ground, air, *, hp_scale=1):
    """Reuse wave slots first, then add a scout if a gate would otherwise stay idle."""
    required = set(battle_goals)
    # Some boss stages have unpainted route starts rather than entrance gates.
    required.update(gate for gate in battle_entrances if battle_cells[gate].get("type") == "R")
    used = Counter(tile for _, _, _, lane in planned for tile in (lane[0], lane[-1]))
    routes = [(lane, False) for lane in ground] + [(lane, True) for lane in air]
    missing = required - used.keys()
    while missing:
        lane, flying = max(routes, key=lambda entry: len(missing & {entry[0][0], entry[0][-1]}))
        endpoints = {lane[0], lane[-1]}
        if not missing & endpoints:
            break

        replaceable = [
            index for index, (_, profile, _, previous) in enumerate(planned)
            if profile not in CAVE_BOSS_HP
            and all(point not in required or used[point] > 1 or point in endpoints
                    for point in (previous[0], previous[-1]))
        ]
        if replaceable:
            index = min(reversed(replaceable), key=lambda i: (planned[i][1] in AIRBORNE_STATS) != flying)
            at, profile, hp, previous = planned[index]
            used.subtract((previous[0], previous[-1]))
            if (profile in AIRBORNE_STATS) != flying:
                profile, hp = (CAVE_BAT if flying else GOBLIN), min(round(32 * hp_scale), hp)
            planned[index] = (at, profile, hp, lane)
        else:
            at = planned[-1][0] + 2
            planned.append((at, CAVE_BAT if flying else GOBLIN, round(28 * hp_scale), lane))
        used.update(endpoints)
        missing = required - {point for point, count in used.items() if count > 0}


def routed_monster_schedule(room):
    """Bind every spawn to a full path before the player starts placing allies."""
    ground = enemy_spawn_lanes()
    if not ground:
        return []
    firing_areas = _current_elevated_attack_areas()
    covered_ground = _airborne_lanes(ground, firing_areas)
    air = (*_authored_air_lanes, *covered_ground)
    lanes = (ground, air)
    if room.region == CASTLE_REGION and room.map_type == MapType.BOSS:
        # The overlord takes the central lane while the first guard enters on the flank.
        lanes = (ground[1:] + ground[:1], air)
    cursors = [0, 0]
    planned = []
    schedule = monster_spawn_schedule(room)
    for at, profile, hp in schedule:
        flying = profile in AIRBORNE_STATS
        if profile in FOREST_BOSS_HP:
            lane = _forest_boss_lane(profile)
        elif profile == CAVE_STALACTITE_BAT_BOSS:
            lane = max(covered_ground, key=lambda path: _air_cover(path, firing_areas))
        elif profile == CASTLE_OVERLORD:
            lane = ground[0]
        else:
            available = lanes[flying]
            lane = available[cursors[flying] % len(available)]
            cursors[flying] += 1
        if not lane:
            return []
        planned.append((at, profile, hp, lane))
    if room.region == CAVE_REGION and planned:
        hp_scale = ELITE_HP_MULTIPLIER if room.elite else 1
        _cover_cave_gates(planned, ground, _authored_air_lanes, hp_scale=hp_scale)
        if room.map_type == MapType.BATTLE:
            room.monsters = dict(Counter(profile for _, profile, _, _ in planned))
    return planned


def spawn_monster(profile, start=None, *, now=0.0, hp=100, lane=None, room=None):
    if lane is None and profile in FOREST_BOSS_HP:
        lane = _forest_boss_lane(profile)
        if not lane:
            return None
    airborne = profile in AIRBORNE_STATS
    if lane is None and airborne and start is not None:
        lane = next((path for path in _authored_air_lanes if path[0] == tuple(start)), None)
    if lane is None:
        if airborne and start is None:
            choices = enemy_spawn_lanes(airborne=True)
            if not choices:
                return None
            lane = random.choice(choices)
        else:
            plan = monster_route(start)
            if plan is None:
                return None
            lane = plan[2]
    frame_count = MONSTER_MOTION["frame_count"]
    hit_frame = MONSTER_MOTION["monsters"].get(profile, {}).get("impact_frame", frame_count / 2)
    stats = ({"attackSpeed": 1, "damage": 1} | CAVE_MONSTER_STATS.get(profile, {})
             | FOREST_MONSTER_STATS.get(profile, {}) | CASTLE_MONSTER_STATS.get(profile, {})
             | AIRBORNE_STATS.get(profile, {}))
    opening = (room is not None and room.region == CAVE_REGION and room.map_type == MapType.BATTLE
               and (room.cave_depth or 0) == 0)
    if opening:
        stats["damage"] = max(1, round(stats["damage"] * .65))
    monster = Monster(profile=profile, hp=hp, attack_hit_phase=hit_frame / frame_count,
                      lethal_attacks=not opening, airborne=airborne, **stats)
    monster.assign_route(lane[0], lane[-1], lane, now=now, teleports=monster_teleports(lane))
    return monster


def _point_in_polygon(x, y, polygon):
    if not (min(point[0] for point in polygon) <= x <= max(point[0] for point in polygon)
            and min(point[1] for point in polygon) <= y <= max(point[1] for point in polygon)):
        return False
    sides = []
    area = 0.0
    for index, (x1, y1) in enumerate(polygon):
        x2, y2 = polygon[(index + 1) % len(polygon)]
        area += x1 * y2 - x2 * y1
        sides.append((x2 - x1) * (y - y1) - (y2 - y1) * (x - x1))
    # A face viewed exactly edge-on has no visible area and must not block input.
    return abs(area) > 1e-7 and (all(side >= -1e-7 for side in sides) or all(side <= 1e-7 for side in sides))


def cell_at(x, y):
    """Pick visible tops, rejecting clicks on raised vertical faces (top-left origin)."""
    # The painter draws flat cells first, then raised cells, back to front.
    # Reverse that order so raised tops/faces hide the lower cells behind them.
    cells = sorted(battle_cells.items(), key=lambda entry: (-entry[0][1], entry[0][0]), reverse=True)
    for raised in (True, False):
        for pos, cell in cells:
            if (cell.get("visual_elevation", 0) > 0) != raised:
                continue
            left, top, width, height = cell["surface_rect"]
            polygon = cell.get("surface_polygon")
            if polygon is None:
                if left <= x < left + width and top <= y < top + height:
                    return pos
            elif left <= x <= left + width and top <= y <= top + height and _point_in_polygon(x, y, polygon):
                return pos
            if raised and any(_point_in_polygon(x, y, face["polygon"]) for face in cell.get("vertical_faces", [])):
                return None
    return None


def can_place(pos, characters, character):
    cell = battle_cells.get(pos)
    return (
        cell is not None
        and cell["tileType"] in DEPLOYABLE_TILES
        and cell["tileType"] in character.allowedTiles
        and not any(member.deployed and tuple(member.pos) == pos for member in characters)
    )


@lru_cache(maxsize=1)
def _cave_airborne_boss_maps():
    """Require four hittable tiles from a single firing position for the bat boss."""
    routes = _region_enemy_lanes(CAVE_REGION)
    eligible = []
    for number in BOSS_MAP_NUMBERS:
        positions = ((cell["column"], -cell["row"]) for cell in _map_layout(MAP_MANIFEST[number])["cells"]
                     if cell["tileType"] == TileType.ELEVATED)
        firing_areas = _elevated_attack_areas(positions)
        if any(_air_cover(tuple((column, -row) for column, row in path), firing_areas) >= 4
               for path in routes.get(str(number), ())):
            eligible.append(number)
    return eligible


def _assign_cave_battle_maps(rooms, links):
    # Shops and treasure can be visited before a fight, so follow those links too.
    frontier = deque([START_ROOM_NUMBER])
    visited = set()
    opening = []
    while frontier:
        number = frontier.popleft()
        if number in visited:
            continue
        visited.add(number)
        kind = rooms[number].map_type
        if kind == MapType.BATTLE:
            opening.append(number)
        elif kind != MapType.BOSS:
            frontier.extend(second if number == first else first for first, second in links
                            if number in (first, second))

    later = [number for number, room in enumerate(rooms)
             if room.map_type == MapType.BATTLE and number not in opening]
    early_maps = random.sample(CAVE_OPENING_MAPS, len(opening))
    remaining = [index for index in BATTLE_MAP_NUMBERS if index not in early_maps]
    for number, index in zip(opening + later, early_maps + random.sample(remaining, len(later)), strict=True):
        room = rooms[number]
        room.map_index = index
        room.monsters = dict(Counter(profile for _, profile, _ in monster_spawn_schedule(room)))


def _assign_region_battle_maps(rooms, links, entries):
    battle_rooms = [index for index, room in enumerate(rooms) if room.map_type == MapType.BATTLE]
    available = [index for index, entry in entries.items() if entry["category"] == "battle"]
    first_pass = random.sample(available, len(available))
    repeats = (len(battle_rooms) - 1) // len(first_pass)
    rotations = [first_pass[start:] + first_pass[:start] for start in range(len(first_pass))]
    battle_edges = [(first, second) for first, second in links
                    if rooms[first].map_type == rooms[second].map_type == MapType.BATTLE]
    # Exhaust the map pool before reusing it. Rotate later passes to avoid the same map on linked rooms.
    for passes in product(rotations, repeat=repeats):
        map_order = [index for group in (first_pass, *passes) for index in group]
        assignments = dict(zip(battle_rooms, map_order))
        if all(assignments[first] != assignments[second] for first, second in battle_edges):
            break
    for number, index in assignments.items():
        rooms[number].map_index = index


def _route_adjacency(room_count, links):
    adjacency = [set() for _ in range(room_count)]
    for first, second in links:
        adjacency[first].add(second)
        adjacency[second].add(first)
    return adjacency


def _boss_reachable(rooms, adjacency, blocked):
    seen = {START_ROOM_NUMBER, *blocked}
    frontier = deque([START_ROOM_NUMBER])
    while frontier:
        number = frontier.popleft()
        if rooms[number].map_type == MapType.BOSS:
            return True
        pending = adjacency[number] - seen
        seen.update(pending)
        frontier.extend(pending)
    return False


def _mark_elite_branch(rooms, adjacency):
    """Mark an opening battle as elite when supply and the boss remain reachable."""
    opening = adjacency[START_ROOM_NUMBER]
    if not any(rooms[number].map_type in (MapType.SHOP, MapType.TREASURE) for number in opening):
        return

    for candidate in sorted(opening):
        if rooms[candidate].map_type == MapType.BATTLE and _boss_reachable(rooms, adjacency, (candidate,)):
            rooms[candidate].elite = True
            return


def _mark_expedition_stops(rooms, adjacency):
    """Use an opening branch for preparations and favor a later dead end for the event."""
    ordinary = {number for number, room in enumerate(rooms) if room.map_type == MapType.BATTLE and not room.elite}
    optional = {number for number, room in enumerate(rooms) if room.elite}
    opening = ordinary & adjacency[START_ROOM_NUMBER]
    if len(opening) >= 2:
        candidates = [number for number in opening if _boss_reachable(rooms, adjacency, optional | {number})]
        if candidates:
            camp = min(candidates, key=lambda number: (len(adjacency[number]) == 1, number))
            rooms[camp].map_type = MapType.CAMP
            ordinary.remove(camp)
            optional.add(camp)

    visible = {START_ROOM_NUMBER}
    frontier = deque([START_ROOM_NUMBER])
    while frontier:
        for number in adjacency[frontier.popleft()] - visible:
            visible.add(number)
            if rooms[number].map_type in (MapType.SHOP, MapType.TREASURE, MapType.CAMP):
                frontier.append(number)

    later = [number for number in ordinary - visible if _boss_reachable(rooms, adjacency, optional | {number})]
    if later:
        event = min(later, key=lambda number: (len(adjacency[number]) > 1, number))
        rooms[event].map_type = MapType.EVENT


def load_route(region=CAVE_REGION):
    global route_rooms, route_links, route_neighbors, route_cover

    routes = ROUTE_LAYOUTS["routes"]
    route_index = random.randrange(len(routes))
    rooms = [Room(MapType(kind), left, top, region=region) for kind, left, top in routes[route_index]]
    links = ROUTE_LAYOUTS["links"][route_index]
    adjacency = _route_adjacency(len(rooms), links)
    _mark_elite_branch(rooms, adjacency)
    _mark_expedition_stops(rooms, adjacency)
    if region == CAVE_REGION:
        _assign_cave_battle_maps(rooms, links)
    else:
        entries = _region_maps(region)
        _assign_region_battle_maps(rooms, links, entries)
        boss_map = next(index for index, entry in entries.items() if entry["category"] == "boss")

    relics = random.sample(RELIC_NUMBERS, 4)
    for room in rooms:
        if room.map_type in (MapType.CAMP, MapType.EVENT):
            kind = "camp" if room.map_type == MapType.CAMP else "event"
            room.expedition_node = expedition_node(kind, region)
        elif room.map_type == MapType.SHOP:
            room.shop_items = relics[:3]
            room.title = {FOREST_REGION: "숲지기 상점", CASTLE_REGION: "성내 보급상"}.get(region, "")
        elif room.map_type == MapType.TREASURE:
            room.treasure_items = relics[3:]
            room.title = {FOREST_REGION: "이끼 보물함", CASTLE_REGION: "왕실 금고"}.get(region, "")
        elif room.map_type == MapType.BOSS and region == CAVE_REGION:
            profile = random.choice(tuple(CAVE_BOSS_HP))
            maps = _cave_airborne_boss_maps() if profile in AIRBORNE_STATS else BOSS_MAP_NUMBERS
            room.map_index = random.choice(maps)
            room.monsters = {profile: 1}
            room.title = MONSTER_MOTION["monsters"][profile]["name"]
        elif region != CAVE_REGION and room.map_type in (MapType.BATTLE, MapType.BOSS):
            if room.map_type == MapType.BOSS:
                room.map_index = boss_map
            room.title = entries[room.map_index]["name"]
            if region == FOREST_REGION and room.map_type == MapType.BOSS:
                boss = random.choice(tuple(FOREST_BOSS_HP))
                room.monsters[boss] = 1
                room.title = MONSTER_MOTION["monsters"].get(boss, {}).get("name", room.title)
            room.monsters = dict(Counter(profile for _, profile, _ in monster_spawn_schedule(room)))

    image = load_image(str(pixel_asset(ROUTE_DIRECTORY / f"{region}-route-{route_index}.png")))
    cover_path = ROUTE_COVER_PATH if region == CAVE_REGION else ROUTE_COVER_PATH.with_name(f"{region}-empty.png")
    cover = load_image(str(pixel_asset(cover_path)))
    route_rooms = rooms
    route_links = links
    route_neighbors = adjacency
    route_cover = cover
    return image


def load_region_route(region):
    return load_route(region)


def route_boss_cleared(cleared):
    return any(route_rooms[number].map_type == MapType.BOSS for number in cleared)


def room_at(x, y):
    for number, room in enumerate(route_rooms):
        if (
            room.left <= x < room.left + ROOM_SIZE
            and room.top <= y < room.top + ROOM_SIZE
        ):
            return number
    return None


def visible_rooms(visited, cleared):
    opened = visited.union(cleared)
    visible = opened | {START_ROOM_NUMBER}
    for first, second in route_links:
        if first in opened:
            visible.add(second)
        if second in opened:
            visible.add(first)
    return visible


_ROUTE_OUTLINE = (33, 24, 26)
_EXPEDITION_STOPS = {
    MapType.CAMP: (
        ("........................", ".............g..........", "......e......g...e......",
         ".......g.........g......", "............h..g........", "..........ddddd.........",
         "..........dweeood.......", "..ddddddddweeeocddddddd.", ".dhhhhmmmmlllllmmhhhhmd.",
         ".dmmhhhhhhhhhhhhmmmmmmd.", "..dsmmmmmmmhhmmmmsssssd.", "....dssmmmssssmmmmssssd.",
         "......dddsssmmmmmssddd..", ".........dssmmmmmssd....", "..........dshmmsssd.....",
         "..........dshmmssd......", ".........dsmhmmsssd.....", "......dddshhmmmsssddd...",
         ".....dhhhmmmmmmmmmmssd..", ".....dsssssmmssssssssd..", "......dbbrrrbbbrrrbd....",
         "......dbrrrbbrrrbbbd....", "......dddddddddddddd....", "........................"),
        {"d": _ROUTE_OUTLINE, "s": (57, 54, 67), "m": (88, 100, 111), "h": (150, 167, 168),
         "l": (211, 205, 171), "c": (143, 58, 46), "o": (219, 85, 41), "e": (250, 144, 58),
         "g": (241, 172, 85), "w": (255, 221, 136), "r": (131, 76, 60), "b": (88, 53, 54)},
    ),
    MapType.EVENT: (
        ("........................", "...........dd...........", "..........dlhd..........",
         "........ddlllhdd........", ".......dmlllllhhd.......", ".....ddllllllhhhhd......",
         "....dmmllllhhhhhhhd.....", "....dmlllhhhhhhhhmmd....", "...dmmhhhhhhhhhhhmmd....",
         "...dmmhhhhhhhhhhssssd...", "..dmmmmhhhhhhmmssssssd..", "..dmmmmmhhmmmssssssssd..",
         "..dmmmmmmmmmssssssssd...", "...dmmmmmmmmssssssssd...", "...dmmmmmmmssssssssd....",
         "....dmmmmmmsssssssd.....", ".....dmmmmsssssssd......", "......dmmmssssssd.......",
         ".......dmmmssssd........", "........dmmsssd.........", ".........dmssd..........",
         "..........ddd...........", "........................", "........................"),
        {"d": _ROUTE_OUTLINE, "s": (83, 66, 105), "m": (131, 105, 155),
         "h": (181, 150, 204), "l": (222, 197, 230)},
    ),
}


_CROSSED_SWORDS = (
    "........................", "........................", "...dd..............dd...",
    "..dbbdd..........ddbbd..", "..dbbbbd........dhbbbd..", "..dsbbbbd......dhbbbsd..",
    "..dssbbbbd....dhbbbssd..", "...dssbbbbd..dhbbbssd...", "....dssbbbbddhbbbssd....",
    ".....dssbbbdhbbbssd.....", "......dssbdhbbbssd......", "......ddsdhbbbssdd......",
    ".....dlddhbbbssddmd.....", "....dmmlhbbbssdbmmmd....", ".....dmmlbbssdbmmmd.....",
    "......dmmlssdsmmmd......", ".....dmmmmlddmmmmmd.....", "...ddmmggmmldmmggmmdd...",
    "..dmmmgggdmmlddgggmmmd..", "..dmmggdd.ddmd.ddggmmd..", "...dgdd....dd....ddgd...",
    "....d..............d....", "........................", "........................",
)
_SWORD_HANDLES = {"d": _ROUTE_OUTLINE, "g": (103, 66, 45), "m": (163, 112, 61), "l": (222, 169, 99)}


_ROUTE_MARKERS = {
    "start": (
        ("........................", "........................", "........................",
         "........dddddddd........", "........dlllllhd........", "......dddhhhhhhddd......",
         "......dhhmmmmmmmmd......", "...ddddmmssssssmmdddd...", "...dhhhmmsddddsmmmmmd...",
         "...dhmmsssddddsssmmmd...", "...dhmmsdddmmmddsmmmd...", "...dhmmsdmhmsssdsmmmd...",
         "...dhmmsdmhmsssdsmmmd...", "...dhmmsdmhmsssdsmmmd...", "...dhmmsdmhmsssdsmmmd...",
         "...dhmmsdllmsssdsmmmd...", "...dhmmsdmhmsssdsmmmd...", "...dhmmsdmmmsssdsmmmd...",
         "...dssssdmsssssdssssd...", ".ddhhhhhhhhhhhhhhhhhhdd.", ".dmmmmmmmmmmmmmmmmmmmmd.",
         ".dddddddddddddddddddddd.", "........................", "........................"),
        {"d": _ROUTE_OUTLINE, "s": (60, 86, 73), "m": (106, 143, 119),
         "h": (156, 183, 137), "l": (213, 217, 165)},
    ),
    MapType.BATTLE: (
        _CROSSED_SWORDS, {**_SWORD_HANDLES, "s": (89, 96, 94), "b": (170, 174, 158), "h": (230, 221, 189)},
    ),
    "elite": (
        _CROSSED_SWORDS, {**_SWORD_HANDLES, "s": (113, 46, 51), "b": (201, 78, 73), "h": (246, 142, 116)},
    ),
    MapType.SHOP: (
        ("........................", "............g...........", "...........dld..........",
         "......ddddddldddddd.....", ".....dgghhhhgggggggd....", ".....dathttsaattsgtd....",
         "....dhtttthaattthaaad...", "....dtttthaaattthaaad...", "...dhttttaaattthaaaattd.",
         "..dtttttaaatttthaaaaatd.", "..dTTTtsaasTTttsaaaastd.", "...dTTdddgsdTTdddgsdTdd.",
         "....dgdbbbbbbbbbbbbdgd..", "....dgdbb....abb..bdgd..", "....dgdb....alhab.bdgd..",
         "....dgdbb...htTT..bdgd..", "....dgdbb....TT..bbdgd..", "..ddghhggggghggggggggd..",
         "..dgghhhhgggggggggggsd..", "...dbrrrbbbbbbbbbbbrd...", "...dbrrbgsssssbsrsbrd...",
         "...dbrrbbbbbbbbbbbsrd...", "...dddddddddddddddddd...", "........................"),
        {"d": _ROUTE_OUTLINE, "b": (48, 45, 47), "r": (109, 71, 58), "s": (143, 94, 62),
         "g": (196, 145, 82), "a": (219, 192, 137), "h": (163, 206, 181),
         "t": (74, 142, 137), "T": (46, 93, 99), "l": (228, 239, 196)},
    ),
    MapType.TREASURE: (
        ("........................", "........................", "........................",
         "........................", "......dddddddddddd......", "....ddhhhmmmmmmmmmdd....",
         "...ddhhhlhmmmmmmmssdd...", "..ddhhmlhhmmmmmmssssdd..", "..dhmmmlhmmmmmmmsssssd..",
         "..dhmmmlhmmmmmmmsssmsd..", "..dhmmmlhddddddhsmsmsd..", "..dhhmmmmdhhhsdhmsmsmd..",
         "..ddddddddhldsdddsmsdd..", "..dhhssssdhldsdhsmsmd...", "..dhhmmmsdmsmsdhsmsmd...",
         "..dhhmmmmmddddhhsmsmd...", "..dhhssssssssshhsmsmd...", "..dhhmmmmmmmmmhhsmsmd...",
         "..dsmmmmmmmmmmmssmssd...", "..dsssssssssssssssssd...", "...dddddddddddddddddd...",
         "........................", "........................", "........................"),
        {"d": _ROUTE_OUTLINE, "s": (104, 65, 43), "m": (158, 106, 58),
         "h": (206, 151, 84), "l": (240, 201, 128)},
    ),
    MapType.BOSS: (
        ("........................", "........................", "...d................d...",
         "..dhd..............dmd..", "..dhd..............dmd..", "..dhmdd..dddddd..ddmmd..",
         "..dhmmsddhhhhhhddsmmmd..", "..dhmmslllllhhhhssmmmd..", "..dhsshhhhhhhhhhmsssmd..",
         "...dsshhhhhhhhhhmmssd...", "....dshddhhhhhhddmsd....", ".....dhddddhhddddmd.....",
         ".....dhddddhhddddmd.....", ".....dhhddhmmhddmmd.....", ".....dhhhhhddhmmmmd.....",
         "......dhhhhddhmmmd......", ".......dmmmmmmssd.......", ".......dmhhhhmmsd.......",
         ".......dmhdhdmmsd.......", ".......dmshhhmsd........", "........dmmmmmsd........",
         ".........dddddd.........", "........................", "........................"),
        {"d": _ROUTE_OUTLINE, "s": (99, 65, 52), "m": (158, 116, 77),
         "h": (221, 184, 126), "l": (244, 218, 166)},
    ),
    "current": (
        ("..ddddddd..", ".dhhhhhhhd.", "dhlhhhhhghd", ".dhlhhhghd.",
         "..dhlhghd..", "...dhghd...", "....dhd....", ".....d....."),
        {"d": _ROUTE_OUTLINE, "h": (235, 190, 113), "l": (245, 220, 158), "g": (177, 121, 67)},
    ),
    "cleared": (
        (".ddddddd.", "dddddddhd", "dddddhhhd", "ddhddhhd.",
         "dhhdhhd..", "ddhhhd...", ".dhhd....", "..dd....."),
        {"d": _ROUTE_OUTLINE, "h": (151, 208, 167)},
    ),
}

_ROUTE_LEGEND = (
    (MapType.START, "시작 방"), (MapType.BATTLE, "전투 방"), ("elite", "정예전"),
    (MapType.SHOP, "유물 상점"), (MapType.TREASURE, "보물방"), (MapType.BOSS, "보스 방"),
    (MapType.CAMP, "정비소"), (MapType.EVENT, "미지의 방"), ("current", "현재 위치"),
    ("cleared", "완료한 방"),
)

_ROUTE_CANVAS = (18, 24, 32, 255)
_ROUTE_BOARD = (24, 100, 752, 436)
_ROUTE_TILE_SIZE = 32
_ROUTE_ICON_SIZE = 24
_ROUTE_TILE_ACCENTS = {
    MapType.START: (109, 153, 137),
    MapType.SHOP: (104, 151, 137),
    MapType.TREASURE: (173, 142, 90),
    MapType.BOSS: (158, 103, 118),
    MapType.CAMP: (181, 126, 82),
    MapType.EVENT: (146, 124, 180),
    "elite": (159, 91, 97),
    "current": (175, 142, 87),
    "cleared": (104, 151, 131),
}
_ROUTE_TILE_FILLS = {
    MapType.START: (49, 81, 73),
    MapType.BATTLE: (48, 62, 71),
    MapType.SHOP: (40, 60, 59),
    MapType.TREASURE: (76, 55, 36),
    MapType.BOSS: (72, 45, 49),
    MapType.CAMP: (77, 57, 43),
    MapType.EVENT: (62, 54, 86),
    "elite": (59, 42, 48),
    "current": (49, 43, 41),
    "cleared": (38, 59, 56),
}
_ROUTE_THEMES = {
    CAVE_REGION: ((22, 32, 43), (29, 41, 53), (63, 86, 100), (121, 201, 196)),
    FOREST_REGION: ((22, 34, 35), (30, 44, 44), (60, 88, 79), (142, 205, 164)),
    CASTLE_REGION: ((32, 29, 42), (42, 37, 53), (78, 69, 99), (185, 171, 223)),
}
_ROUTE_GRID_LINES = (
    *(pico2d.SDL_Rect(x, 107, 1, 422) for x in range(36, 772, 28)),
    *(pico2d.SDL_Rect(31, y, 738, 1) for y in range(121, 530, 28)),
)
_ROUTE_GRID = (pico2d.SDL_Rect * len(_ROUTE_GRID_LINES))(*_ROUTE_GRID_LINES)


def _draw_route_board(image, region):
    ground, grid, edge, accent = _ROUTE_THEMES[region]
    draw_ui_rect((0, 0, image.w, image.h), _ROUTE_CANVAS)
    draw_ui_rect(_ROUTE_BOARD, (*ground, 255))
    draw_ui_rect(_ROUTE_BOARD, (*edge, 255), filled=False)
    draw_ui_rect((28, 104, 744, 428), (*grid, 255), filled=False)

    renderer = pico2d.open_canvas.__globals__["renderer"]
    pico2d.SDL_SetRenderDrawColor(renderer, *grid, 255)
    pico2d.SDL_RenderFillRects(renderer, _ROUTE_GRID, len(_ROUTE_GRID))

    for left, top, horizontal, vertical in ((24, 100, 24, 100), (756, 100, 775, 100),
                                           (24, 535, 24, 526), (756, 535, 775, 526)):
        draw_ui_rect((left, top, 20, 1), (*accent, 215))
        draw_ui_rect((horizontal, vertical, 1, 10), (*accent, 215))
    draw_ui_rect((24, 554, 752, 1), (*edge, 175))


def _draw_route_connection(first_room, second_room, color, *, highlighted):
    half = ROOM_SIZE // 2
    x1, x2 = sorted((first_room.left + half, second_room.left + half))
    y1, y2 = sorted((first_room.top + half, second_room.top + half))
    if y1 == y2:
        outer = (x1, y1 - 3, x2 - x1 + 1, 7)
        inner = (x1, y1 - 1, x2 - x1 + 1, 3 if highlighted else 2)
    else:
        outer = (x1 - 3, y1, 7, y2 - y1 + 1)
        inner = (x1 - 1, y1, 3 if highlighted else 2, y2 - y1 + 1)
    draw_ui_rect(outer, (12, 18, 24, 255))
    draw_ui_rect(inner, (*color, 255))


def _draw_route_pixels(glyph, palette, center_x, center_y, scale, *, muted=False):
    renderer = pico2d.open_canvas.__globals__["renderer"]
    left = center_x - len(glyph[0]) * scale // 2
    top = center_y - len(glyph) * scale // 2
    for symbol, color in palette.items():
        pixels = [pico2d.SDL_Rect(left + x * scale, top + y * scale, scale, scale)
                  for y, row in enumerate(glyph) for x, pixel in enumerate(row) if pixel == symbol]
        if muted:
            color = tuple(round(value * .68) for value in color)
        pico2d.SDL_SetRenderDrawColor(renderer, *color, 255)
        pico2d.SDL_RenderFillRects(renderer, (pico2d.SDL_Rect * len(pixels))(*pixels), len(pixels))


def draw_expedition_stop_glyph(map_type, center_x, center_y, scale, *, used=False):
    glyph, palette = _EXPEDITION_STOPS[map_type]
    _draw_route_pixels(glyph, palette, center_x, center_y, scale, muted=used)


def _draw_route_marker(marker, center_x, center_y, scale):
    glyph, palette = _ROUTE_MARKERS[marker]
    _draw_route_pixels(glyph, palette, center_x, center_y, scale)


def _draw_route_tile(kind, center_x, center_y, scale, route_accent):
    size = _ROUTE_TILE_SIZE * scale
    left, top = center_x - size // 2, center_y - size // 2
    edge = _ROUTE_TILE_ACCENTS.get(kind, route_accent)
    draw_ui_rect((left, top, size, size), (10, 16, 23, 255))
    draw_ui_rect((left + scale, top + scale, size - 2 * scale, size - 2 * scale), (*edge, 255))
    draw_ui_rect((left + 2 * scale, top + 2 * scale, size - 4 * scale, size - 4 * scale), (25, 34, 45, 255))

    icon_size = _ROUTE_ICON_SIZE * scale
    draw_ui_rect((center_x - icon_size // 2, center_y - icon_size // 2, icon_size, icon_size),
                 (*_ROUTE_TILE_FILLS[kind], 255))
    if kind in _EXPEDITION_STOPS:
        draw_expedition_stop_glyph(kind, center_x, center_y, scale)
    else:
        marker = "start" if kind == MapType.START else kind
        marker_scale = 2 if kind in ("current", "cleared") else scale
        _draw_route_marker(marker, center_x, center_y, marker_scale)


def _route_legend_slot(index):
    return (147 + index * 52, 560, 38, _ROUTE_TILE_SIZE)


def route_legend_label_at(x, y):
    return next((label for index, (_, label) in enumerate(_ROUTE_LEGEND)
                 if rect_contains(_route_legend_slot(index), x, y)), None)


def _draw_route_legend(route_accent):
    for index, (kind, _) in enumerate(_ROUTE_LEGEND):
        left, top, width, height = _route_legend_slot(index)
        center_x, center_y = left + width // 2, top + height // 2
        _draw_route_tile(kind, center_x, center_y, 1, route_accent)


def draw_route(image, visited, cleared, *, current=None, font=None, hovered=None):
    region = route_rooms[START_ROOM_NUMBER].region
    _draw_route_board(image, region)
    _, _, edge, accent = _ROUTE_THEMES[region]
    visible = visible_rooms(visited, cleared)
    opened = visited.union(cleared)
    explored_edge = tuple(value * 3 // 4 for value in edge)

    for first, second in route_links:
        if first not in visible or second not in visible:
            continue
        unexplored = first not in opened or second not in opened
        highlighted = unexplored and current in (first, second)
        color = accent if highlighted else edge if unexplored else explored_edge
        _draw_route_connection(route_rooms[first], route_rooms[second], color, highlighted=highlighted)

    for number in visible:
        room = route_rooms[number]
        left, top = room.left, room.top
        center_x, center_y = left + ROOM_SIZE // 2, top + ROOM_SIZE // 2
        completed = number in cleared or (room.map_type in _EXPEDITION_STOPS and number in visited)
        kind = "elite" if room.elite else room.map_type
        draw_ui_rect((left + 3, top + 4, ROOM_SIZE, ROOM_SIZE), (9, 13, 19, 155))
        _draw_route_tile(kind, center_x, center_y, 2, accent)
        if completed:
            draw_ui_rect((left, top, ROOM_SIZE, ROOM_SIZE), (12, 20, 25, 92))
            _draw_route_marker("cleared", left + 12, top + ROOM_SIZE - 11, 2)
        is_current = number == current
        if is_current or number == hovered:
            focus = (255, 223, 146) if is_current else accent
            draw_ui_rect((left - 2, top - 2, ROOM_SIZE + 4, ROOM_SIZE + 4), (*focus, 255), filled=False)
        if is_current:
            _draw_route_marker("current", center_x, top - 1, 2)

    _draw_route_legend(accent)
