import json
import random
from collections import Counter, deque
from dataclasses import dataclass, field
from enum import IntEnum
from functools import lru_cache
from pathlib import Path

from pico2d import load_image
from boss_phases import CASTLE_OVERLORD, FOREST_SPLIT_BOSS
from character import Player
from monster import BLOOM_SPROUT, SPLIT_BLOOM, Monster
from pixel_assets import pixel_asset


class MapType(IntEnum):
    START = 0
    BATTLE = 1
    SHOP = 2
    TREASURE = 3
    BOSS = 4


class TileType(IntEnum):
    BLOCKED = 0
    GROUND = 1
    ELEVATED = 2


DEPLOYABLE_TILES = (TileType.GROUND, TileType.ELEVATED)
CAVE_REGION = "cave"
FOREST_REGION = "forest"
CASTLE_REGION = "castle"
NEXT_REGION = {CAVE_REGION: FOREST_REGION, FOREST_REGION: CASTLE_REGION}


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
BATTLE_ROOM_COUNT = sum(
    room_type == MapType.BATTLE for room_type, _, _ in ROUTE_LAYOUTS["routes"][0]
)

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
AIRBORNE_STATS = {
    CAVE_BAT: {"moveSpeed": .88, "attackSpeed": 1.25, "damage": 2},
    CAVE_MOTH: {"moveSpeed": .61, "attackSpeed": .88, "damage": 2},
    CAVE_WISP: {"moveSpeed": .69, "attackSpeed": 1.0, "damage": 2},
    CAVE_STALACTITE_BAT_BOSS: {"moveSpeed": .48, "attackSpeed": .95, "damage": 5},
    FOREST_BUTTERFLY: {"moveSpeed": .66, "attackSpeed": .92, "damage": 2},
    FOREST_HORNET: {"moveSpeed": 1.02, "attackSpeed": 1.42, "damage": 3},
    FOREST_FIREFLY: {"moveSpeed": .76, "attackSpeed": 1.0, "damage": 2},
    CASTLE_IMP: {"moveSpeed": .83, "attackSpeed": 1.35, "damage": 2},
    CASTLE_EYE: {"moveSpeed": .59, "attackSpeed": 1.0, "damage": 4},
    CASTLE_WRAITH: {"moveSpeed": .72, "attackSpeed": .95, "damage": 3},
}


def _cave_monster_counts(tier):
    """Diversify the front line within the existing encounter size."""
    hounds = 1 + tier // 3
    scarabs = max(0, (tier - 2) // 2)
    return {
        GOBLIN: 5 + tier - hounds - scarabs,
        CAVE_HOUND: hounds,
        SKELETON: max(0, tier - 1),
        CRYSTAL_SCARAB: scarabs,
        **dict.fromkeys(AIRBORNE_PROFILES[CAVE_REGION], 1),
    }


CAVE_MONSTERS = {
    number: _cave_monster_counts(entry["tier"])
    for number, entry in MAP_MANIFEST.items() if entry["category"] != "boss"
}
CAVE_BOSS_HP = {
    CAVE_DRILL_BOSS: 190,
    CAVE_STALACTITE_BAT_BOSS: 100,
    CAVE_CENTIPEDE_BOSS: 155,
    CAVE_LAMPLIGHTER_BOSS: 170,
}
CAVE_HP_MULTIPLIERS = {CAVE_HOUND: .75, CRYSTAL_SCARAB: 1.30}
CAVE_MONSTER_STATS = {
    CAVE_HOUND: {"moveSpeed": .96, "attackSpeed": 1.35, "damage": 2},
    CRYSTAL_SCARAB: {"moveSpeed": .42, "attackSpeed": .76, "damage": 4},
    CAVE_DRILL_BOSS: {"moveSpeed": .43, "attackSpeed": .68, "damage": 8},
    CAVE_CENTIPEDE_BOSS: {"moveSpeed": .65, "attackSpeed": 1.12, "damage": 5},
    CAVE_LAMPLIGHTER_BOSS: {"moveSpeed": .52, "attackSpeed": .8, "damage": 7},
}
FOREST_BOSS_HP = {
    FOREST_SPLIT_BOSS: 320,
    FOREST_WARDEN_BOSS: 500,
    FOREST_ANTLER_BOSS: 340,
    FOREST_CARAPACE_BOSS: 345,
}
FOREST_MONSTER_STATS = {
    SPLIT_BLOOM: {"moveSpeed": .54, "attackSpeed": .78, "damage": 3},
    BLOOM_SPROUT: {"moveSpeed": .95, "attackSpeed": 1.25, "damage": 1},
    FOREST_SPLIT_BOSS: {
        "moveSpeed": 0.0,
        "attackSpeed": .73,
        "damage": 5,
        "attackRange": ((0, 0), (0, -1), (0, 1), (-1, 0), (1, 0)),
    },
    FOREST_WARDEN_BOSS: {"moveSpeed": .39, "attackSpeed": .70, "damage": 7},
    FOREST_ANTLER_BOSS: {"moveSpeed": .50, "attackSpeed": .94, "damage": 5},
    FOREST_CARAPACE_BOSS: {"moveSpeed": .34, "attackSpeed": .76, "damage": 6},
}
FOREST_ENCOUNTERS = {
    0: ((8, SPLIT_BLOOM, 72), (11, FOREST_BUTTERFLY, 43), (13, BLOOM_SPROUT, 34),
        (18, FOREST_HORNET, 32), (23, SPLIT_BLOOM, 85), (27, BLOOM_SPROUT, 36), (31, FOREST_FIREFLY, 44)),
    1: ((8, BLOOM_SPROUT, 34), (10, SPLIT_BLOOM, 84), (14, SPLIT_BLOOM, 84), (17, FOREST_BUTTERFLY, 52),
        (21, FOREST_HORNET, 37), (25, SPLIT_BLOOM, 94), (28, BLOOM_SPROUT, 36),
        (32, SPLIT_BLOOM, 96), (37, FOREST_FIREFLY, 55)),
    2: ((8, BLOOM_SPROUT, 38), (11, BLOOM_SPROUT, 38), (14, FOREST_FIREFLY, 53),
        (18, SPLIT_BLOOM, 130), (21, FOREST_HORNET, 42),
        (24, FOREST_SPLIT_BOSS, FOREST_BOSS_HP[FOREST_SPLIT_BOSS]),
        (29, BLOOM_SPROUT, 40), (33, FOREST_BUTTERFLY, 61)),
}
CASTLE_ENCOUNTERS = {
    0: ((8, CASTLE_IMP, 64), (12, CASTLE_KNIGHT, 96), (16, CASTLE_EYE, 68),
        (26, CASTLE_KNIGHT, 108), (30, CASTLE_WRAITH, 75), (34, CASTLE_KNIGHT, 118)),
    1: ((8, CASTLE_IMP, 70), (11, CASTLE_EYE, 80), (15, CASTLE_KNIGHT, 106),
        (19, CASTLE_KNIGHT, 112), (29, CASTLE_WRAITH, 84), (33, CASTLE_KNIGHT, 128),
        (37, CASTLE_KNIGHT, 110), (41, CASTLE_KNIGHT, 134)),
    2: ((8, CASTLE_IMP, 86), (12, CASTLE_KNIGHT, 135), (18, CASTLE_EYE, 90),
        (24, CASTLE_OVERLORD, 268), (30, CASTLE_WRAITH, 94)),
    3: ((8, CASTLE_KNIGHT, 112), (12, CASTLE_IMP, 77), (16, CASTLE_KNIGHT, 118),
        (21, CASTLE_WRAITH, 80), (25, CASTLE_EYE, 88), (30, CASTLE_KNIGHT, 135), (35, CASTLE_KNIGHT, 146)),
}
REGION_ENCOUNTERS = {FOREST_REGION: FOREST_ENCOUNTERS, CASTLE_REGION: CASTLE_ENCOUNTERS}
CASTLE_MONSTER_STATS = {
    CASTLE_KNIGHT: {"moveSpeed": .54, "attackSpeed": .86, "damage": 4, "hit_armor": 5},
    CASTLE_OVERLORD: {"moveSpeed": .51, "attackSpeed": .78, "damage": 7, "hit_armor": 12},
}

map_list = random.sample(BATTLE_MAP_NUMBERS, BATTLE_ROOM_COUNT)
map_index = map_list[0]
map_type = MapType.START
dungeon_map = None
battle_cells = {}
battle_grid = {}
battle_entrances: list[tuple[int, int]] = []
battle_goals: list[tuple[int, int]] = []
_monster_routes: dict[tuple[int, int], tuple[tuple[int, int], ...] | None] = {}
_monster_portals: dict[tuple[int, int], set[tuple[int, int]]] = {}
route_rooms: list[Room] = []
route_links = []
route_cover = None

@lru_cache(maxsize=2)
def _region_maps(region):
    if region == CAVE_REGION:
        return MAP_MANIFEST
    manifest = json.loads((METADATA_DIRECTORY / f"map/{region}-manifest.json").read_text(encoding="utf-8"))
    return {entry["number"]: entry for entry in manifest["maps"]}


def _map_layout(entry):
    return json.loads((GAME_DIRECTORY.parent / entry["metadata"]).read_text(encoding="utf-8"))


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
    _monster_routes.clear()
    _monster_portals.clear()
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
    map_type = MapType.START


def monster_route(start=None):
    """Return a fixed route to the nearest reachable goal, in logical tile coordinates."""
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
                    if (distance != 0 and cell["tileType"] not in DEPLOYABLE_TILES
                            and neighbor not in goals and neighbor not in _monster_portals):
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
    return [entrance for entrance in battle_entrances if monster_route(entrance) is not None]


def airborne_spawns():
    """Prefer ground routes with enough space to intercept a flier from high ground."""
    spawns = monster_spawns()
    if len(spawns) < 2:
        return spawns
    archer = Player(profile="2-archer", attackSpeed=0, damage=0, hp=1, cost=0)
    firing_areas = [archer.attack_cells(pos=pos, direction=facing)
                    for pos, cell in battle_cells.items() if cell["tileType"] == TileType.ELEVATED
                    for facing in ("down", "up", "left", "right")]
    covered = []
    for start in spawns:
        path = set(monster_route(start)[2][:-1])
        if any(len(path & area) >= 2 for area in firing_areas):
            covered.append(start)
    return covered or spawns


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


def monster_spawn_schedule(room):
    """Return (battle time, profile, HP) entries for all waves in this room."""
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

    profiles = [profile for profile, count in room.monsters.items()
                if profile not in AIRBORNE_STATS for _ in range(count)]
    wing_profiles = [profile for profile in AIRBORNE_PROFILES[CAVE_REGION]
                     for _ in range(room.monsters.get(profile, 0))]
    if not profiles:
        return [(first_spawn + index * 2.5, profile, 100) for index, profile in enumerate(wing_profiles)]

    entry = MAP_MANIFEST[room.map_index]
    spawn_interval = 2.5 if entry["tier"] <= 3 else 2.0
    wave_gap = 4.0 + max(entry["columns"], entry["rows"])
    # Scouts open the encounter, hounds join from the second wave, and scarabs enter last.
    first_end = len(profiles) // 5
    second_end = first_end + len(profiles) // 3
    hounds = room.monsters.get(CAVE_HOUND, 0)
    if hounds:
        profiles = [profile for profile in profiles if profile != CAVE_HOUND]
        for index in range(hounds):
            profiles.insert(first_end + 1 + 2 * index, CAVE_HOUND)
    waves = (
        (profiles[:first_end], 80),
        (profiles[first_end:second_end], 100),
        (profiles[second_end:], 115),
    )
    schedule = []
    for wave, hp in waves:
        schedule.extend((first_spawn + index * spawn_interval, profile,
                         round(hp * CAVE_HP_MULTIPLIERS.get(profile, 1)))
                        for index, profile in enumerate(wave))
        first_spawn += (len(wave) - 1) * spawn_interval + wave_gap
    ground_count = len(schedule)
    for index, profile in enumerate(wing_profiles, 1):
        waypoint = index * ground_count // (len(wing_profiles) + 1)
        spawn_at = schedule[waypoint][0] + 1
        schedule.append((spawn_at, profile, 26 + 5 * entry["tier"] + (6 if profile == CAVE_MOTH else 0)))
    return sorted(schedule)


def spawn_monster(profile, start=None, *, now=0.0, hp=100):
    if profile in FOREST_BOSS_HP:
        start = FOREST_BOSS_ROOT
    airborne = profile in AIRBORNE_STATS
    if airborne and start is None:
        spawns = airborne_spawns()
        if spawns:
            start = random.choice(spawns)
    plan = monster_route(start)
    if profile == FOREST_ANTLER_BOSS:
        paths = forest_boss_branch_paths()
        if paths:
            primary = paths[0]
            plan = primary[0], primary[-1], primary
    if plan is None:
        return None
    # Initial tuning values, kept independent of the source game's enemy statistics.
    frame_count = MONSTER_MOTION["frame_count"]
    hit_frame = MONSTER_MOTION["monsters"].get(profile, {}).get("impact_frame", frame_count / 2)
    stats = ({"attackSpeed": 1, "damage": 1} | CAVE_MONSTER_STATS.get(profile, {})
             | FOREST_MONSTER_STATS.get(profile, {}) | CASTLE_MONSTER_STATS.get(profile, {})
             | AIRBORNE_STATS.get(profile, {}))
    monster = Monster(profile=profile, hp=hp, attack_hit_phase=hit_frame / frame_count,
                      lethal_attacks=False, airborne=airborne, **stats)
    monster.assign_route(*plan, now=now, teleports=monster_teleports(plan[2]))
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
    """Keep the airborne boss within reach of elevated anti-air units."""
    return [number for number in BOSS_MAP_NUMBERS
            if any(cell["tileType"] == TileType.ELEVATED for cell in _map_layout(MAP_MANIFEST[number])["cells"])]


def load_route():
    global route_rooms, route_links, route_cover

    routes = ROUTE_LAYOUTS["routes"]
    route_index = random.randrange(len(routes))
    rooms = [Room(MapType(kind), left, top) for kind, left, top in routes[route_index]]
    battles = sorted(
        (room for room in rooms if room.map_type == MapType.BATTLE),
        key=lambda room: (room.top, room.left),
    )
    for room, index in zip(battles, map_list, strict=True):
        room.map_index = index
        room.monsters = CAVE_MONSTERS[index].copy()

    relics = random.sample(RELIC_NUMBERS, 4)
    for room in rooms:
        if room.map_type == MapType.SHOP:
            room.shop_items = relics[:3]
        elif room.map_type == MapType.TREASURE:
            room.treasure_items = relics[3:]
        elif room.map_type == MapType.BOSS:
            profile = random.choice(tuple(CAVE_BOSS_HP))
            maps = _cave_airborne_boss_maps() if profile in AIRBORNE_STATS else BOSS_MAP_NUMBERS
            room.map_index = random.choice(maps)
            room.monsters = {profile: 1}
            room.title = MONSTER_MOTION["monsters"][profile]["name"]

    image = load_image(str(pixel_asset(ROUTE_DIRECTORY / f"cave-route-{route_index}.png")))
    cover = load_image(str(pixel_asset(ROUTE_COVER_PATH)))
    route_rooms = rooms
    route_links = ROUTE_LAYOUTS["links"][route_index]
    route_cover = cover
    return image


def load_region_route(region):
    global route_rooms, route_links, route_cover

    layout = json.loads((METADATA_DIRECTORY / f"map/{region}-route.json").read_text(encoding="utf-8"))
    entries = _region_maps(region)
    rooms = []
    for kind, left, top, index, *titles in layout["rooms"]:
        room = Room(MapType(kind), left, top, index, region=region)
        if index is not None:
            room.title = entries[index]["name"]
            if region == FOREST_REGION and room.map_type == MapType.BOSS:
                boss = random.choice(tuple(FOREST_BOSS_HP))
                room.monsters[boss] = 1
                room.title = MONSTER_MOTION["monsters"].get(boss, {}).get("name", room.title)
            room.monsters = dict(Counter(profile for _, profile, _ in monster_spawn_schedule(room)))
        if titles:
            room.title = titles[0]
        rooms.append(room)
    image = load_image(str(ROUTE_DIRECTORY / f"{region}-route.png"))
    cover = load_image(str(ROUTE_DIRECTORY / f"{region}-cover.png"))
    route_rooms, route_links, route_cover = rooms, layout["links"], cover
    return image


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


def draw_route(image, visited, cleared):
    image.draw(image.w // 2, image.h // 2)
    visible = visible_rooms(visited, cleared)

    def cover(left, top, width=ROOM_SIZE, height=ROOM_SIZE):
        route_cover.draw(left + width / 2, image.h - top - height / 2, width, height)

    for number, room in enumerate(route_rooms):
        if number not in visible:
            cover(room.left, room.top)

    for first, second in route_links:
        if first in visible and second in visible:
            continue
        first_room = route_rooms[first]
        second_room = route_rooms[second]
        x1, y1 = first_room.left, first_room.top
        x2, y2 = second_room.left, second_room.top
        if y1 == y2:
            cover(min(x1, x2) + ROOM_SIZE, y1, abs(x2 - x1) - ROOM_SIZE)
        else:
            cover(x1, min(y1, y2) + ROOM_SIZE, ROOM_SIZE, abs(y2 - y1) - ROOM_SIZE)

    if cleared:
        route_cover.opacify(0.5)
        for number in cleared:
            room = route_rooms[number]
            cover(room.left, room.top)
        route_cover.opacify(1.0)
