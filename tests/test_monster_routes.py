import json
import sys
import tempfile
import unittest
from collections import Counter
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game/code"))

import map as dungeon
from character import Player
from monster import update_monsters


class MonsterRouteTests(unittest.TestCase):
    def setUp(self):
        dungeon._region_maps.cache_clear()
        self.addCleanup(dungeon._region_maps.cache_clear)
        for name, value in (
            ("battle_cells", {}), ("battle_grid", {}), ("battle_entrances", []),
            ("battle_goals", []), ("_monster_routes", {}), ("_monster_portals", {}),
            ("_authored_enemy_lanes", []), ("_authored_air_lanes", []),
            ("dungeon_map", None), ("map_type", dungeon.MapType.START), ("map_index", 0),
        ):
            patcher = patch.object(dungeon, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def terrain(self, walkable, goals, entrances=()):
        dungeon.battle_cells.update({pos: {"walkable": True, "tileType": dungeon.TileType.GROUND} for pos in walkable})
        dungeon.battle_goals[:] = goals
        dungeon.battle_entrances[:] = entrances

    def assert_planned_routes_cover_gates(self, room, planned):
        layout = dungeon._map_layout(dungeon._region_maps(room.region)[room.map_index])
        painted_entrances = {(column, -row) for column, row in layout["entrances"]}
        painted_goals = {(column, -row) for column, row in layout["goals"]}
        self.assertTrue(planned)
        self.assertLessEqual(painted_entrances, {lane[0] for _, _, _, lane in planned})
        self.assertEqual(painted_goals, {lane[-1] for _, _, _, lane in planned})

    def test_forest_and_castle_reuse_all_cave_chart_layouts(self):
        layouts = dungeon.ROUTE_LAYOUTS["routes"]
        links = dungeon.ROUTE_LAYOUTS["links"]
        with (patch.object(dungeon, "load_image", side_effect=Path),
              patch.object(dungeon, "route_rooms", []),
              patch.object(dungeon, "route_links", []),
              patch.object(dungeon, "route_cover", None)):
            for region in (dungeon.FOREST_REGION, dungeon.CASTLE_REGION):
                entries = dungeon._region_maps(region)
                pool = {index for index, entry in entries.items() if entry["category"] == "battle"}
                for variant, shape in enumerate(layouts):
                    with self.subTest(region=region, variant=variant), patch.object(
                            dungeon.random, "randrange", return_value=variant):
                        image = dungeon.load_region_route(region)
                        self.assertEqual(image.name, f"{region}-route-{variant}.png")
                        self.assertTrue(image.is_file())
                        self.assertEqual(dungeon.route_cover.name, f"{region}-empty.png")
                        self.assertTrue(dungeon.route_cover.is_file())
                        rooms = dungeon.route_rooms
                        stops = (dungeon.MapType.CAMP, dungeon.MapType.EVENT)
                        self.assertEqual([[int(dungeon.MapType.BATTLE if room.map_type in stops else room.map_type),
                                           room.left, room.top] for room in rooms], shape)
                        self.assertEqual(dungeon.route_links, links[variant])
                        self.assertEqual(len(dungeon.visible_rooms({0}, set())), 5)
                        self.assertFalse(dungeon.route_boss_cleared({12}))
                        self.assertTrue(dungeon.route_boss_cleared({15}))
                        self.assertEqual(rooms[15].map_index, 2)
                        self.assertEqual(len(set(rooms[13].shop_items + rooms[14].treasure_items)), 4)

                        order = [room.map_index for room in rooms if room.map_type == dungeon.MapType.BATTLE]
                        self.assertEqual(set(order), pool)
                        for start in range(0, len(order), len(pool)):
                            group = order[start:start + len(pool)]
                            self.assertEqual(len(set(group)), len(group))
                        for first, second in links[variant]:
                            a, b = rooms[first], rooms[second]
                            if a.map_type == b.map_type == dungeon.MapType.BATTLE:
                                self.assertNotEqual(a.map_index, b.map_index)
                        for number, room in enumerate(rooms):
                            self.assertEqual(dungeon.room_at(room.left + 32, room.top + 32), number)

    def test_camp_and_event_extend_existing_paths_across_all_regions_and_layouts(self):
        regions = dungeon.CAVE_REGION, dungeon.FOREST_REGION, dungeon.CASTLE_REGION
        for name, value in (("route_rooms", []), ("route_links", []), ("route_cover", None)):
            self.enterContext(patch.object(dungeon, name, value))
        self.enterContext(patch.object(dungeon, "load_image", return_value=object()))
        safe = (dungeon.MapType.CAMP, dungeon.MapType.SHOP, dungeon.MapType.TREASURE)
        for region in regions:
            for variant in range(len(dungeon.ROUTE_LAYOUTS["routes"])):
                with self.subTest(region=region, variant=variant), patch.object(
                        dungeon.random, "randrange", return_value=variant):
                    dungeon.load_route(region)
                    rooms = dungeon.route_rooms
                    camp, = (number for number, room in enumerate(rooms) if room.map_type == dungeon.MapType.CAMP)
                    event, = (number for number, room in enumerate(rooms) if room.map_type == dungeon.MapType.EVENT)
                    elite, = (number for number, room in enumerate(rooms) if room.elite)
                    start = {dungeon.START_ROOM_NUMBER}
                    opening = dungeon.visible_rooms(start, ())
                    self.assertIn(camp, opening)
                    self.assertNotIn(event, opening)
                    self.assertTrue(any(rooms[number].map_type == dungeon.MapType.BATTLE and not rooms[number].elite
                                        for number in opening))
                    before_combat = set(start)
                    while True:
                        visible = dungeon.visible_rooms(before_combat, ())
                        approachable = {number for number in visible if rooms[number].map_type in safe}
                        if approachable <= before_combat:
                            break
                        before_combat.update(approachable)
                    self.assertNotIn(event, visible)
                    blocked = {camp, event, elite}
                    reachable = start
                    while True:
                        opened = dungeon.visible_rooms(reachable, ()) - blocked
                        if opened == reachable:
                            break
                        reachable = opened
                    self.assertTrue(dungeon.route_boss_cleared(reachable))
                    for number in (camp, event):
                        self.assertIsNone(rooms[number].map_index)
                        self.assertEqual(dungeon.monster_spawn_schedule(rooms[number]), [])

    def test_opening_elite_is_bypassable_and_uses_the_same_paths_as_its_base_wave(self):
        with (patch.object(dungeon, "load_image", return_value=object()),
              patch.object(dungeon, "route_rooms", []),
              patch.object(dungeon, "route_links", []),
              patch.object(dungeon, "route_cover", None)):
            for region in (dungeon.CAVE_REGION, dungeon.FOREST_REGION, dungeon.CASTLE_REGION):
                for variant in range(len(dungeon.ROUTE_LAYOUTS["routes"])):
                    with self.subTest(region=region, variant=variant), patch.object(
                            dungeon.random, "randrange", return_value=variant):
                        dungeon.load_route(region)
                        elite, = (number for number, room in enumerate(dungeon.route_rooms) if room.elite)
                        start = {dungeon.START_ROOM_NUMBER}
                        opening = dungeon.visible_rooms(start, ())
                        self.assertIn(elite, opening)
                        self.assertTrue(any(dungeon.route_rooms[number].map_type in (
                            dungeon.MapType.SHOP, dungeon.MapType.TREASURE) for number in opening))

                        reachable = start
                        while True:
                            opened = dungeon.visible_rooms(reachable, ()) - {elite}
                            if opened == reachable:
                                break
                            reachable = opened
                        self.assertTrue(dungeon.route_boss_cleared(reachable))

                        room = dungeon.route_rooms[elite]
                        self.assertEqual(room.map_type, dungeon.MapType.BATTLE)
                        dungeon.load_map(room.map_index, map_kind=room.map_type, region=room.region)
                        normal = dungeon.routed_monster_schedule(replace(room, elite=False))
                        boosted = dungeon.routed_monster_schedule(room)
                        self.assertTrue(normal)
                        self.assertEqual(boosted, [(at, profile, round(hp * 1.25), lane)
                                                   for at, profile, hp, lane in normal])

    def test_nearest_means_traversable_distance_not_straight_distance(self):
        self.terrain(
            [(0, 0), (0, -1), (0, -2), (0, -3), (1, -3), (2, -3), (2, -2), (2, -1), (2, 0)],
            [(2, 0), (0, -3)],
        )
        dungeon.battle_cells[(1, 0)] = {"walkable": True, "tileType": dungeon.TileType.BLOCKED}
        start, goal, route = dungeon.monster_route((0, 0))
        self.assertEqual(start, (0, 0))
        self.assertEqual(goal, (0, -3))
        self.assertEqual(route, [(0, 0), (0, -1), (0, -2), (0, -3)])

    def test_unreachable_spawn_does_not_cross_a_nonwalkable_deployable_tile(self):
        self.terrain([(0, 0), (2, 0)], [(2, 0)], [(0, 0)])
        dungeon.battle_cells[(1, 0)] = {"walkable": False, "tileType": 1}
        self.assertIsNone(dungeon.monster_route((0, 0)))
        self.assertIsNone(dungeon.monster_route((1, 0)))
        self.assertIsNone(dungeon.monster_route((99, 0)))
        self.assertEqual(dungeon.monster_spawns(), [])
        self.assertIsNone(dungeon.monster_route())

    def test_blocked_ground_except_the_selected_entrance_and_goal_is_excluded(self):
        self.terrain([(0, 0), (1, 0), (2, 0), (3, 0)], [(3, 0)], [(0, 0), (2, 0)])
        for point in ((0, 0), (2, 0), (3, 0)):
            dungeon.battle_cells[point]["tileType"] = dungeon.TileType.BLOCKED
        self.assertIsNone(dungeon.monster_route((0, 0)))
        self.assertEqual(dungeon.monster_route((2, 0))[2], [(2, 0), (3, 0)])

    def test_each_monster_receives_a_copy_of_the_cached_fixed_route(self):
        self.terrain([(0, 0), (1, 0), (2, 0)], [(2, 0)], [(0, 0)])
        first = dungeon.monster_route((0, 0))
        first[2].clear()
        dungeon.battle_cells[(1, 0)]["walkable"] = False
        second = dungeon.monster_route((0, 0))
        self.assertEqual(second[2], [(0, 0), (1, 0), (2, 0)])
        self.assertIsNot(first[2], second[2])

    def test_default_spawn_uses_only_reachable_entrances(self):
        self.terrain([(0, 0), (1, 0), (2, 0), (5, 0)], [(2, 0)], [(5, 0), (0, 0)])
        self.assertEqual(dungeon.monster_spawns(), [(0, 0)])
        self.assertEqual(dungeon.monster_route()[0], (0, 0))

    def test_recorded_portal_is_a_jump_and_counts_no_walking_distance(self):
        self.terrain([(0, 0), (1, 0), (0, -1), (0, -2), (0, -3), (9, 0), (10, 0)],
                     [(0, -3), (10, 0)], [(0, 0)])
        for point in ((1, 0), (9, 0)):
            dungeon.battle_cells[point]["tileType"] = dungeon.TileType.BLOCKED
        dungeon._monster_portals[(1, 0)] = {(9, 0)}
        start, goal, route = dungeon.monster_route((0, 0))
        self.assertEqual(goal, (10, 0))
        self.assertEqual(route, [(0, 0), (1, 0), (9, 0), (10, 0)])
        self.assertEqual(dungeon.monster_teleports(route), {2})
        self.assertEqual(dungeon.monster_teleports(list(reversed(route))), set())

    def test_blocked_portal_cannot_be_used_as_an_ordinary_shortcut(self):
        self.terrain([(0, 0), (1, 0), (2, 0), (9, 0)], [(2, 0)], [(0, 0)])
        dungeon.battle_cells[(1, 0)]["tileType"] = dungeon.TileType.BLOCKED
        dungeon._monster_portals[(1, 0)] = {(9, 0)}
        self.assertIsNone(dungeon.monster_route((0, 0)))

    def test_factory_passes_independent_fixed_plan_to_each_monster(self):
        self.terrain([(0, 0), (1, 0), (9, 0), (10, 0)], [(10, 0)], [(0, 0)])
        dungeon._monster_portals[(1, 0)] = {(9, 0)}
        first = dungeon.spawn_monster("goblin-scout", now=5)
        second = dungeon.spawn_monster("armored-skeleton", now=5)
        self.assertEqual(first.pos, [0, 0])
        self.assertEqual(first.goalPos, [10, 0])
        self.assertEqual(first.teleports, {2})
        self.assertEqual(first.moveSpeed, 0.6)
        self.assertEqual(second.moveSpeed, 0.54)
        first.route.clear()
        self.assertEqual(len(second.route), 4)
        self.assertEqual(len(dungeon.monster_route((0, 0))[2]), 4)
        second.update(6)
        self.assertAlmostEqual(second.pos[0], 0.54)
        self.assertIsNone(dungeon.spawn_monster("goblin-scout", (99, 99), now=5))

    def test_opening_enemy_hits_but_cannot_defeat_its_blocker(self):
        self.terrain([(0, 0), (1, 0), (2, 0)], [(2, 0)], [(0, 0)])
        room = dungeon.Room(dungeon.MapType.BATTLE, 0, 0, 0, cave_depth=0)
        enemy = dungeon.spawn_monster(dungeon.GOBLIN, room=room)
        ally = Player(attackSpeed=1, damage=10, hp=5, cost=5, pos=[1, 0], deployed=True)
        update_monsters([enemy], [ally], 1)
        self.assertIs(enemy.blockedBy, ally)
        for cycle in range(3):
            update_monsters([enemy], [ally], 1 + (enemy.attack_hit_phase + cycle) / enemy.attackSpeed)
            self.assertEqual(ally.hp, 1)
        self.assertTrue(ally.deployed)
        self.assertIs(enemy.blockedBy, ally)

    def test_later_enemy_defeats_weak_blocker_and_resumes_its_route(self):
        self.terrain([(0, 0), (1, 0), (2, 0)], [(2, 0)], [(0, 0)])
        room = dungeon.Room(dungeon.MapType.BATTLE, 0, 0, 0, cave_depth=1)
        enemy = dungeon.spawn_monster(dungeon.GOBLIN, room=room)
        ally = Player(attackSpeed=1, damage=10, hp=5, cost=5, pos=[1, 0], deployed=True)
        update_monsters([enemy], [ally], 1)
        self.assertIs(enemy.blockedBy, ally)
        impact = 1 + enemy.attack_hit_phase / enemy.attackSpeed
        update_monsters([enemy], [ally], impact)
        self.assertEqual(ally.hp, 0)
        self.assertFalse(ally.deployed)
        self.assertIsNone(enemy.blockedBy)
        update_monsters([enemy], [ally], impact + 4)
        self.assertTrue(enemy.reachedGoal)

    def test_cave_waves_scale_with_clears_and_not_map_dimensions(self):
        easy_map, large_map = dungeon.BATTLE_MAP_NUMBERS[0], dungeon.BATTLE_MAP_NUMBERS[-1]
        previous_hp = 0
        for depth, (total, wing_count) in enumerate(((9, 1), (12, 2), (15, 3), (18, 3))):
            with self.subTest(cave_depth=depth):
                easy = dungeon.Room(dungeon.MapType.BATTLE, 0, 0, easy_map, cave_depth=depth)
                large = dungeon.Room(dungeon.MapType.BATTLE, 0, 0, large_map, cave_depth=depth)
                schedule = dungeon.monster_spawn_schedule(easy)
                self.assertEqual(schedule, dungeon.monster_spawn_schedule(large))
                self.assertEqual(schedule, dungeon.monster_spawn_schedule(easy))
                self.assertEqual(len(schedule), total)
                self.assertEqual(sum(profile in dungeon.AIRBORNE_STATS for _, profile, _ in schedule), wing_count)
                self.assertEqual(sum(b[0] - a[0] > 5 for a, b in zip(schedule, schedule[1:])), 2)
                self.assertEqual(schedule[0][:2], (8.0, dungeon.GOBLIN))
                total_hp = sum(hp for _, _, hp in schedule)
                self.assertGreater(total_hp, previous_hp)
                previous_hp = total_hp

        self.assertEqual({profile for _, profile, _ in schedule},
                         set(dungeon.AIRBORNE_PROFILES[dungeon.CAVE_REGION])
                         | {dungeon.GOBLIN, dungeon.SKELETON, dungeon.CAVE_HOUND, dungeon.CRYSTAL_SCARAB})

    def test_every_cave_battle_uses_its_painted_gates_in_the_regular_wave_slots(self):
        with patch.object(dungeon, "load_image", return_value=object()):
            for number in dungeon.BATTLE_MAP_NUMBERS:
                dungeon.load_map(number)
                ground = dungeon.enemy_spawn_lanes()
                air = dungeon.enemy_spawn_lanes(airborne=True)
                first_depth = 0 if number in dungeon.CAVE_OPENING_MAPS else 1
                for depth in range(first_depth, 4):
                    with self.subTest(map_number=number, cave_depth=depth):
                        room = dungeon.Room(dungeon.MapType.BATTLE, 0, 0, number, cave_depth=depth)
                        base_wave = dungeon.monster_spawn_schedule(room)
                        planned = dungeon.routed_monster_schedule(room)
                        self.assertEqual([entry[0] for entry in planned], [entry[0] for entry in base_wave])
                        self.assert_planned_routes_cover_gates(room, planned)
                        for _, profile, _, lane in planned:
                            self.assertIn(lane, air if profile in dungeon.AIRBORNE_STATS else ground)

    def test_cave_34_left_gate_has_a_ground_wave_through_non_deployable_toxic_floor(self):
        with patch.object(dungeon, "load_image", return_value=object()):
            dungeon.load_map(34)
        room = dungeon.Room(dungeon.MapType.BATTLE, 0, 0, 34, cave_depth=1)
        planned = dungeon.routed_monster_schedule(room)
        entrance, toxic, goal = (0, -6), (1, -6), (8, -6)
        at, profile, hp, lane = next(entry for entry in planned if entry[3][0] == entrance)
        self.assertNotIn(profile, dungeon.AIRBORNE_STATS)
        self.assertIn(toxic, lane)
        self.assertEqual(lane[-1], goal)
        self.assertEqual(dungeon.battle_cells[toxic]["source_tile_key"], "tile_toxic")
        self.assertTrue(dungeon.battle_cells[toxic]["walkable"])
        ally = Player(profile="1-guardian", attackSpeed=1, damage=10, hp=100, cost=5,
                      allowedTiles=list(dungeon.DEPLOYABLE_TILES))
        self.assertFalse(dungeon.can_place(toxic, [], ally))

        enemy = dungeon.spawn_monster(profile, now=at, hp=hp, lane=lane, room=room)
        enemy.update(at + 120)
        self.assertTrue(enemy.reachedGoal)
        self.assertEqual(tuple(enemy.pos), goal)

    def test_every_route_opens_with_interceptable_cave_layouts(self):
        for name, value in (("route_rooms", []), ("route_links", []), ("route_cover", None)):
            self.enterContext(patch.object(dungeon, name, value))
        self.enterContext(patch.object(dungeon, "load_image", return_value=object()))
        for index in range(len(dungeon.ROUTE_LAYOUTS["routes"])):
            with self.subTest(route=index), patch.object(dungeon.random, "randrange", return_value=index):
                dungeon.load_route()
                visited = {dungeon.START_ROOM_NUMBER}
                while True:
                    visible = dungeon.visible_rooms(visited, ())
                    free = {number for number in visible - visited
                            if dungeon.route_rooms[number].map_type in (dungeon.MapType.SHOP, dungeon.MapType.TREASURE)}
                    if not free:
                        break
                    visited.update(free)
                opening = [dungeon.route_rooms[number] for number in visible
                           if dungeon.route_rooms[number].map_type == dungeon.MapType.BATTLE]
                self.assertTrue(opening)
                for room in opening:
                    self.assertIn(room.map_index, dungeon.CAVE_OPENING_MAPS)
        for number in dungeon.CAVE_OPENING_MAPS:
            dungeon.load_map(number)
            lanes = dungeon.enemy_spawn_lanes()
            shared = set(lanes[0][1:-1]).intersection(*(lane[1:-1] for lane in lanes))
            self.assertTrue(any(dungeon.battle_cells[cell]["tileType"] == dungeon.TileType.GROUND
                                for cell in shared))
            self.assertTrue(any(dungeon._air_cover(lane, dungeon._current_elevated_attack_areas()) >= 2
                                for lane in lanes))

    def test_each_cave_boss_is_rolled_once_per_route_and_kept_for_retries(self):
        expected_profiles = (
            "cave-drill-boss", "cave-stalactite-bat-boss", "cave-centipede-boss", "cave-lamplighter-boss",
        )
        self.assertCountEqual(dungeon.CAVE_BOSS_HP, expected_profiles)
        dungeon._region_maps.cache_clear()
        self.addCleanup(dungeon._region_maps.cache_clear)

        with (patch.object(dungeon, "load_image", return_value=object()),
              patch.object(dungeon, "route_rooms", []), patch.object(dungeon, "route_links", []),
              patch.object(dungeon, "route_cover", None)):
            for profile in expected_profiles:
                airborne = profile == dungeon.CAVE_STALACTITE_BAT_BOSS
                eligible_maps = dungeon._cave_airborne_boss_maps() if airborne else dungeon.BOSS_MAP_NUMBERS
                with self.subTest(profile=profile), patch.object(
                    dungeon.random, "choice", side_effect=(profile, eligible_maps[-1]),
                ) as choose:
                    dungeon.load_route()
                    room_number, = (index for index, room in enumerate(dungeon.route_rooms)
                                    if room.map_type == dungeon.MapType.BOSS)
                    room = dungeon.route_rooms[room_number]
                    self.assertCountEqual(choose.call_args_list[0].args[0], expected_profiles)
                    self.assertEqual(choose.call_args_list[1].args[0], eligible_maps)
                    self.assertEqual(room.monsters, {profile: 1})
                    self.assertEqual(room.title, dungeon.MONSTER_MOTION["monsters"][profile]["name"])
                    self.assertTrue(dungeon.route_boss_cleared([room_number]))

                    for _ in range(2):
                        dungeon.load_map(room.map_index, map_kind=room.map_type)
                        schedule = dungeon.monster_spawn_schedule(room)
                        self.assertEqual(schedule, [(8.0, profile, dungeon.CAVE_BOSS_HP[profile])])
                        spawns = dungeon.airborne_spawns() if airborne else dungeon.monster_spawns()
                        monster = dungeon.spawn_monster(profile, spawns[0], now=schedule[0][0], hp=schedule[0][2])
                        self.assertEqual((monster.profile, monster.hp, monster.airborne),
                                         (profile, dungeon.CAVE_BOSS_HP[profile], airborne))
                        self.assertEqual(monster.route, [list(tile) for tile in dungeon.monster_route(spawns[0])[2]])
                        dungeon.clear_map()
                    self.assertEqual(choose.call_count, 2)

    def test_stalactite_bat_maps_allow_elevated_ranged_interception(self):
        dungeon._region_maps.cache_clear()
        self.addCleanup(dungeon._region_maps.cache_clear)
        archer = Player(profile="2-archer", attackSpeed=1, damage=10, hp=100, cost=5)
        eligible_maps = dungeon._cave_airborne_boss_maps()
        self.assertTrue(eligible_maps)
        with patch.object(dungeon, "load_image", return_value=object()):
            for number in dungeon.BOSS_MAP_NUMBERS:
                with self.subTest(map_number=number):
                    dungeon.load_map(number, map_kind=dungeon.MapType.BOSS)
                    room = dungeon.Room(dungeon.MapType.BOSS, 0, 0, number,
                                        {dungeon.CAVE_STALACTITE_BAT_BOSS: 1})
                    _, _, _, lane = dungeon.routed_monster_schedule(room)[0]
                    path = set(lane[:-1])
                    coverage = max(
                        (len(archer.attack_cells(pos=tile, direction=direction) & path)
                         for tile, cell in dungeon.battle_cells.items() if cell["tileType"] == dungeon.TileType.ELEVATED
                         for direction in ("down", "up", "left", "right")),
                        default=0,
                    )
                    self.assertEqual(number in eligible_maps, coverage >= 4)

    def test_cave_boss_plans_cover_gates_and_keep_one_boss_on_retry(self):
        airborne_maps = dungeon._cave_airborne_boss_maps()
        with patch.object(dungeon, "load_image", return_value=object()):
            for profile, hp in dungeon.CAVE_BOSS_HP.items():
                maps = airborne_maps if profile in dungeon.AIRBORNE_STATS else dungeon.BOSS_MAP_NUMBERS
                for number in maps:
                    with self.subTest(profile=profile, map_number=number):
                        room = dungeon.Room(dungeon.MapType.BOSS, 0, 0, number, {profile: 1})
                        dungeon.load_map(number, map_kind=room.map_type)
                        planned = dungeon.routed_monster_schedule(room)
                        self.assert_planned_routes_cover_gates(room, planned)
                        bosses = [entry[:3] for entry in planned if entry[1] in dungeon.CAVE_BOSS_HP]
                        self.assertEqual(bosses, [(8.0, profile, hp)])

                        dungeon.clear_map()
                        dungeon.load_map(number, map_kind=room.map_type)
                        self.assertEqual(dungeon.routed_monster_schedule(room), planned)

    def test_airborne_spawns_use_ground_routes_with_coverable_sections(self):
        with patch.object(dungeon, "load_image", return_value=object()):
            dungeon.load_map(21)
        ground = dungeon.monster_spawns()
        self.assertIn((10, -1), ground)
        air = dungeon.airborne_spawns()
        self.assertTrue(air)
        self.assertTrue(set(air) <= set(ground))
        archer = Player(profile="2-archer", attackSpeed=1, damage=10, hp=100, cost=5)
        anti_air_ranges = [
            archer.attack_cells(pos=tile, direction=direction)
            for tile, cell in dungeon.battle_cells.items() if cell["tileType"] == dungeon.TileType.ELEVATED
            for direction in ("up", "down", "left", "right")
        ]
        for lane in dungeon.enemy_spawn_lanes(airborne=True):
            self.assertTrue(any(len(area.intersection(lane[:-1])) >= 2 for area in anti_air_ranges))
        for start in air:
            ground_enemy = dungeon.spawn_monster(dungeon.GOBLIN, start)
            flier = dungeon.spawn_monster(dungeon.CAVE_BAT, start)
            self.assertTrue(flier.airborne)
            self.assertEqual(flier.route, ground_enemy.route)
            self.assertEqual(flier.teleports, ground_enemy.teleports)

    def test_all_playable_maps_load_every_configured_lane(self):
        for region in (dungeon.CAVE_REGION, dungeon.FOREST_REGION, dungeon.CASTLE_REGION):
            authored = dungeon._region_enemy_lanes(region)
            maps = (dungeon.BATTLE_MAP_NUMBERS + dungeon.BOSS_MAP_NUMBERS if region == dungeon.CAVE_REGION
                    else dungeon._region_maps(region))
            self.assertEqual(set(map(int, authored)), set(maps))
            with patch.object(dungeon, "load_image", return_value=object()):
                for number in maps:
                    with self.subTest(region=region, map_number=number):
                        dungeon.load_map(number, region=region)
                        lanes = dungeon.enemy_spawn_lanes()
                        expected = tuple(tuple((x, -row) for x, row in path) for path in authored[str(number)])
                        self.assertEqual(lanes, expected)
                        self.assertTrue(lanes)
                        for lane in lanes:
                            self.assertIn(lane[0], dungeon.battle_entrances)
                            self.assertIn(lane[-1], dungeon.battle_goals)
                            self.assertNotIn(lane[0], dungeon.battle_goals)
                        dungeon.clear_map()

    def test_flight_routes_include_air_only_lanes_and_coverable_ground_lanes(self):
        region = dungeon.CAVE_REGION
        authored = dungeon._region_enemy_lanes(region, airborne=True)
        self.assertTrue(authored)
        with patch.object(dungeon, "load_image", return_value=object()):
            for number, paths in authored.items():
                with self.subTest(map_number=number):
                    dungeon.load_map(int(number), region=region)
                    air_only = tuple(tuple((column, -row) for column, row in path) for path in paths)
                    ground = dungeon.enemy_spawn_lanes()
                    areas = dungeon._current_elevated_attack_areas()
                    covered = tuple(lane for lane in ground if dungeon._air_cover(lane, areas) >= 2)
                    self.assertEqual(dungeon.enemy_spawn_lanes(airborne=True), air_only + (covered or ground))
                    self.assertTrue(set(air_only).isdisjoint(ground))
                    dungeon.clear_map()
                    self.assertEqual(dungeon.enemy_spawn_lanes(airborne=True), ())

    def test_spawn_schedule_cycles_distinct_routes_from_same_gate(self):
        room = dungeon.Room(dungeon.MapType.BATTLE, 0, 0, 0, {dungeon.GOBLIN: 6}, region=dungeon.FOREST_REGION)
        schedule = [(8.0 + index * 2, dungeon.GOBLIN, 30) for index in range(4)]
        with (patch.object(dungeon, "load_image", return_value=object()),
              patch.object(dungeon, "monster_spawn_schedule", return_value=schedule)):
            dungeon.load_map(0, region=dungeon.FOREST_REGION)
            first, second = dungeon.enemy_spawn_lanes()
            self.assertEqual(first[0], second[0])
            self.assertNotEqual(first[1:-1], second[1:-1])
            planned = dungeon.routed_monster_schedule(room)
        self.assertEqual([entry[:3] for entry in planned], schedule)
        self.assertEqual([entry[3] for entry in planned], [first, second, first, second])
        for at, profile, hp, lane in planned:
            unit = dungeon.spawn_monster(profile, now=at, hp=hp, lane=lane)
            self.assertEqual(tuple(map(tuple, unit.route)), lane)
            self.assertEqual(unit.teleports, dungeon.monster_teleports(lane))

    def test_castle_boss_and_knight_take_different_approaches(self):
        room = dungeon.Room(dungeon.MapType.BOSS, 0, 0, 2, region=dungeon.CASTLE_REGION)
        with patch.object(dungeon, "load_image", return_value=object()):
            dungeon.load_map(2, map_kind=room.map_type, region=room.region)
        ground = dungeon.enemy_spawn_lanes()
        planned = dungeon.routed_monster_schedule(room)
        boss = next(lane for _, profile, _, lane in planned if profile == dungeon.CASTLE_OVERLORD)
        first_knight = next(lane for _, profile, _, lane in planned if profile == dungeon.CASTLE_KNIGHT)
        self.assertEqual(boss, ground[0])
        self.assertEqual(first_knight, ground[1])

    def test_forest_route_branches_and_loads_each_encounter(self):
        with (patch.object(dungeon, "load_image", side_effect=lambda path: Path(path)),
              patch.object(dungeon, "route_rooms", []), patch.object(dungeon, "route_links", []),
              patch.object(dungeon, "route_cover", None)):
            route = dungeon.load_region_route(dungeon.FOREST_REGION)
            self.assertTrue(route.is_file())
            self.assertTrue(dungeon.route_cover.is_file())
            encounters = {room.map_index: room for room in dungeon.route_rooms if room.map_index is not None}
            for room in encounters.values():
                with self.subTest(map_number=room.map_index):
                    image = dungeon.load_map(room.map_index, map_kind=room.map_type, region=room.region)
                    self.assertTrue(image.is_file())
                    self.assertIn("forest-", image.name)
                    self.assertEqual(dungeon.monster_spawns(), dungeon.battle_entrances)
                    self.assertTrue(dungeon.monster_spawns())
                    schedule = dungeon.monster_spawn_schedule(room)
                    planned = dungeon.routed_monster_schedule(room)
                    self.assertEqual([entry[:3] for entry in planned], schedule)
                    self.assert_planned_routes_cover_gates(room, planned)
                    self.assertEqual(Counter(profile for _, profile, _ in schedule), room.monsters)
                    self.assertEqual(set(room.monsters) & dungeon.AIRBORNE_STATS.keys(),
                                     set(dungeon.AIRBORNE_PROFILES[dungeon.FOREST_REGION]))
                    self.assertGreater(room.monsters[dungeon.SPLIT_BLOOM], 0)
                    self.assertTrue(any(cell["tileType"] == dungeon.TileType.ELEVATED
                                        for cell in dungeon.battle_cells.values()))

    def test_forest_roll_sets_one_stable_boss_and_preserves_other_waves(self):
        variants = tuple(dungeon.FOREST_BOSS_HP)
        self.assertEqual(len(variants), 4)
        support_waves = [(at, profile, hp) for at, profile, hp in dungeon.FOREST_ENCOUNTERS[2]
                         if profile != dungeon.FOREST_SPLIT_BOSS]
        with (patch.object(dungeon, "load_image", return_value=object()),
              patch.object(dungeon, "route_rooms", []), patch.object(dungeon, "route_links", []),
              patch.object(dungeon, "route_cover", None)):
            for variant in variants:
                with self.subTest(variant=variant), patch.object(dungeon.random, "choice", return_value=variant) as roll:
                    dungeon.load_region_route(dungeon.FOREST_REGION)
                    room = next(room for room in dungeon.route_rooms if room.map_type == dungeon.MapType.BOSS)
                    wave = dungeon.monster_spawn_schedule(room)
                    self.assertEqual(dungeon.monster_spawn_schedule(room), wave)
                    self.assertEqual([entry for entry in wave if entry[1] in variants],
                                     [(24, variant, dungeon.FOREST_BOSS_HP[variant])])
                    self.assertEqual([entry for entry in wave if entry[1] not in variants], support_waves)
                    self.assertEqual(Counter(profile for _, profile, _ in wave), room.monsters)
                    roll.assert_called_once_with(variants)

                    dungeon.load_map(room.map_index, map_kind=room.map_type, region=room.region)
                    planned = dungeon.routed_monster_schedule(room)
                    self.assert_planned_routes_cover_gates(room, planned)
                    self.assertEqual([entry[:3] for entry in planned], wave)
                    dungeon.clear_map()
                    dungeon.load_map(room.map_index, map_kind=room.map_type, region=room.region)
                    self.assertEqual(dungeon.routed_monster_schedule(room), planned)
                    unit = dungeon.spawn_monster(variant, dungeon.battle_entrances[0], hp=dungeon.FOREST_BOSS_HP[variant])
                    self.assertEqual(tuple(unit.pos), dungeon.FOREST_BOSS_ROOT)
                    self.assertIn(tuple(unit.goalPos), dungeon.battle_goals)
                    self.assertTrue(all(dungeon.battle_cells[tuple(tile)]["walkable"] for tile in unit.route))
                    if variant == dungeon.FOREST_ANTLER_BOSS:
                        primary, echo = dungeon.forest_boss_branch_paths()
                        self.assertEqual(tuple(map(tuple, unit.route)), primary)
                        self.assertNotEqual(primary[1], echo[1])

    def test_castle_branches_lead_to_the_throne_room(self):
        self.assertEqual(dungeon.NEXT_REGION[dungeon.FOREST_REGION], dungeon.CASTLE_REGION)
        self.assertNotIn(dungeon.CASTLE_REGION, dungeon.NEXT_REGION)
        with (patch.object(dungeon, "load_image", side_effect=lambda path: Path(path)),
              patch.object(dungeon, "route_rooms", []), patch.object(dungeon, "route_links", []),
              patch.object(dungeon, "route_cover", None)):
            region = dungeon.CASTLE_REGION
            self.assertTrue(dungeon.load_region_route(region).is_file())
            self.assertTrue(dungeon.route_cover.is_file())
            treasury, = (room for room in dungeon.route_rooms if room.map_type == dungeon.MapType.TREASURE)
            self.assertEqual(treasury.title, "왕실 금고")
            rooms = list({room.map_index: room for room in dungeon.route_rooms if room.map_index is not None}.values())
            self.assertLessEqual({"붉은 성문", "흑철 회랑", "근위병 숙소", "마왕의 옥좌"},
                                 {room.title for room in rooms})
            for room in rooms:
                with self.subTest(map_number=room.map_index):
                    image = dungeon.load_map(room.map_index, map_kind=room.map_type, region=region)
                    self.assertEqual(image.name, f"castle-{room.map_index}.png")
                    self.assertTrue(image.is_file())
                    self.assertTrue(dungeon.monster_spawns())
                    self.assertEqual(dungeon.monster_spawns(), dungeon.battle_entrances)
                    self.assertTrue(any(cell["tileType"] == dungeon.TileType.ELEVATED
                                        for cell in dungeon.battle_cells.values()))
                    schedule = dungeon.monster_spawn_schedule(room)
                    planned = dungeon.routed_monster_schedule(room)
                    self.assertEqual([entry[:3] for entry in planned], schedule)
                    self.assert_planned_routes_cover_gates(room, planned)
                    if room.map_type == dungeon.MapType.BOSS:
                        self.assertEqual(sum(profile == dungeon.CASTLE_OVERLORD for _, profile, _, _ in planned), 1)
                        dungeon.clear_map()
                        dungeon.load_map(room.map_index, map_kind=room.map_type, region=region)
                        self.assertEqual(dungeon.routed_monster_schedule(room), planned)
                    self.assertEqual(Counter(profile for _, profile, _ in schedule), room.monsters)
                    fliers = set(dungeon.AIRBORNE_PROFILES[region])
                    self.assertEqual(set(room.monsters) & dungeon.AIRBORNE_STATS.keys(), fliers)
                    self.assertTrue(set(room.monsters) <= fliers | {dungeon.CASTLE_KNIGHT, dungeon.CASTLE_OVERLORD})
                    start = dungeon.monster_spawns()[0]
                    for _, profile, hp in schedule:
                        enemy = dungeon.spawn_monster(profile, start, hp=hp)
                        self.assertEqual(enemy.hit_armor, {
                            dungeon.CASTLE_KNIGHT: 5, dungeon.CASTLE_OVERLORD: 12,
                        }.get(profile, 0))
                        self.assertEqual(enemy.airborne, profile in fliers)

    def test_new_monsters_share_the_ground_route_with_distinct_movement_and_attack_rates(self):
        entrance, goal = (0, 0), (2, 0)
        self.terrain([entrance, (1, 0), goal], [goal], [entrance])
        scout = dungeon.spawn_monster(dungeon.GOBLIN, entrance, now=0)
        hound = dungeon.spawn_monster(dungeon.CAVE_HOUND, entrance, now=0, hp=75)
        scarab = dungeon.spawn_monster(dungeon.CRYSTAL_SCARAB, entrance, now=0, hp=150)

        for monster in (scout, hound, scarab):
            self.assertEqual(monster.route, [[0, 0], [1, 0], [2, 0]])
            monster.update(1)

        self.assertLess(scarab.pos[0], scout.pos[0])
        self.assertLess(scout.pos[0], hound.pos[0])
        self.assertLess(scarab.attackSpeed, scout.attackSpeed)
        self.assertLess(scout.attackSpeed, hound.attackSpeed)
        self.assertLess(hound.damage, scarab.damage)
        self.assertEqual((hound.hp, scarab.hp), (75, 150))

    def test_load_converts_row_coordinates_and_clear_discards_old_routes(self):
        layout = {
            "grid": {"columns": 3, "rows": 2},
            "cells": [{"column": x, "row": 1, "walkable": True, "tileType": int(x == 1)} for x in range(3)],
            "entrances": [[0, 1]], "goals": [[2, 1]],
        }
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "game").mkdir()
            (root / "layout.json").write_text(json.dumps(layout), encoding="utf-8")
            with patch.object(dungeon, "GAME_DIRECTORY", root / "game"), patch.object(
                dungeon, "MAP_MANIFEST", {0: {"file": "map.png", "metadata": "layout.json"}}
            ), patch.object(dungeon, "load_image", return_value=object()):
                dungeon.load_map(0)
                self.assertEqual(dungeon.battle_entrances, [(0, -1)])
                self.assertEqual(dungeon.battle_goals, [(2, -1)])
                self.assertEqual(dungeon.monster_route((0, -1))[2], [(0, -1), (1, -1), (2, -1)])
                self.assertIn((0, -1), dungeon._monster_routes)
                dungeon.clear_map()
                self.assertEqual(dungeon.battle_entrances, [])
                self.assertEqual(dungeon.battle_goals, [])
                self.assertEqual(dungeon._monster_routes, {})
                self.assertEqual(dungeon._monster_portals, {})
                self.assertIsNone(dungeon.monster_route())
                layout["cells"][1]["walkable"] = False
                (root / "layout.json").write_text(json.dumps(layout), encoding="utf-8")
                dungeon.load_map(0)
                self.assertIsNone(dungeon.monster_route((0, -1)))

    def test_load_extracts_only_recorded_walk_portals_and_fallback_starts(self):
        layout = {
            "grid": {"columns": 6, "rows": 2},
            "cells": [{"column": x, "row": 1, "walkable": True, "tileType": 0} for x in (0, 1, 4, 5)],
            "entrances": [], "goals": [[5, 1]],
            "routes": [
                {"motion_mode": "WALK", "start": [0, 1], "end": [5, 1], "checkpoints": [
                    {"type": "MOVE", "position": [1, 1]}, {"type": "DISAPPEAR"},
                    {"type": "WAIT_FOR_SECONDS", "time": 3}, {"type": "APPEAR_AT_POS", "position": [4, 1]},
                ]},
                {"motion_mode": "FLY", "start": [5, 1], "end": [0, 1], "checkpoints": [
                    {"type": "DISAPPEAR"}, {"type": "APPEAR_AT_POS", "position": [0, 1]},
                ]},
            ],
        }
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "game").mkdir()
            (root / "layout.json").write_text(json.dumps(layout), encoding="utf-8")
            with patch.object(dungeon, "GAME_DIRECTORY", root / "game"), patch.object(
                dungeon, "MAP_MANIFEST", {0: {"file": "map.png", "metadata": "layout.json"}}
            ), patch.object(dungeon, "load_image", return_value=object()):
                dungeon.load_map(0)
        self.assertEqual(dungeon.battle_entrances, [(0, -1)])
        self.assertEqual(dungeon._monster_portals, {(1, -1): {(4, -1)}})
        self.assertEqual(dungeon.monster_route((0, -1))[2], [(0, -1), (1, -1), (4, -1), (5, -1)])


if __name__ == "__main__":
    unittest.main()
