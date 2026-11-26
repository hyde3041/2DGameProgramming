import json
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game/code"))

import map as dungeon
from character import Player
from monster import update_monsters


class MonsterRouteTests(unittest.TestCase):
    def setUp(self):
        for name, value in (
            ("battle_cells", {}), ("battle_grid", {}), ("battle_entrances", []),
            ("battle_goals", []), ("_monster_routes", {}), ("_monster_portals", {}),
            ("dungeon_map", None), ("map_type", dungeon.MapType.START), ("map_index", 0),
        ):
            patcher = patch.object(dungeon, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def terrain(self, walkable, goals, entrances=()):
        dungeon.battle_cells.update({pos: {"walkable": True, "tileType": dungeon.TileType.GROUND} for pos in walkable})
        dungeon.battle_goals[:] = goals
        dungeon.battle_entrances[:] = entrances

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
        self.assertEqual(second.moveSpeed, 0.6)
        first.route.clear()
        self.assertEqual(len(second.route), 4)
        self.assertEqual(len(dungeon.monster_route((0, 0))[2]), 4)
        second.update(6)
        self.assertAlmostEqual(second.pos[0], 0.6)
        self.assertIsNone(dungeon.spawn_monster("goblin-scout", (99, 99), now=5))

    def test_spawned_monster_deals_one_damage_and_cannot_defeat_its_blocker(self):
        self.terrain([(0, 0), (1, 0), (2, 0)], [(2, 0)], [(0, 0)])
        enemy = dungeon.spawn_monster(dungeon.GOBLIN)
        ally = Player(attackSpeed=1, damage=10, hp=3, cost=5, pos=[1, 0], deployed=True)
        update_monsters([enemy], [ally], 1)
        self.assertIs(enemy.blockedBy, ally)
        for cycle, expected_hp in enumerate([2, 1, 1]):
            update_monsters([enemy], [ally], 1 + enemy.attack_hit_phase + cycle)
            self.assertEqual(ally.hp, expected_hp)
        self.assertTrue(ally.deployed)
        self.assertIs(enemy.blockedBy, ally)

    def test_cave_waves_add_three_fliers_alongside_the_ground_schedule(self):
        cave_profiles = set()
        for number, entry in dungeon.MAP_MANIFEST.items():
            if entry["category"] != "battle":
                continue
            tier = entry["tier"]
            counts = dungeon.CAVE_MONSTERS[number]
            room = dungeon.Room(dungeon.MapType.BATTLE, 0, 0, number, counts)
            schedule = dungeon.monster_spawn_schedule(room)

            with self.subTest(map_number=number):
                self.assertEqual(Counter(profile for _, profile, _ in schedule), +Counter(counts))
                cave_profiles.update(profile for _, profile, _ in schedule)
                ground_schedule = [entry for entry in schedule if entry[1] not in dungeon.AIRBORNE_STATS]
                self.assertEqual(len(ground_schedule), 5 + tier + max(0, tier - 1))
                self.assertCountEqual([profile for _, profile, _ in schedule if profile in dungeon.AIRBORNE_STATS],
                                      dungeon.AIRBORNE_PROFILES[dungeon.CAVE_REGION])
                self.assertEqual(schedule[0], (8.0, dungeon.GOBLIN, 80))
                hound_health = [hp for _, profile, hp in schedule if profile == dungeon.CAVE_HOUND]
                self.assertTrue(hound_health)
                self.assertLess(max(hound_health), 100)
                scarab_health = [hp for _, profile, hp in schedule if profile == dungeon.CRYSTAL_SCARAB]
                self.assertEqual(bool(scarab_health), tier >= 4)
                if scarab_health:
                    self.assertGreater(min(scarab_health), 115)
                    self.assertEqual(ground_schedule[-1][1], dungeon.CRYSTAL_SCARAB)

        self.assertEqual(cave_profiles, {
            dungeon.GOBLIN, dungeon.SKELETON, dungeon.CAVE_HOUND, dungeon.CRYSTAL_SCARAB,
        } | set(dungeon.AIRBORNE_PROFILES[dungeon.CAVE_REGION]))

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
                    raised = [tile for tile, cell in dungeon.battle_cells.items()
                              if cell["tileType"] == dungeon.TileType.ELEVATED]
                    self.assertEqual(number in eligible_maps, bool(raised))
                    if not raised:
                        continue
                    start = dungeon.airborne_spawns()[0]
                    path = set(dungeon.monster_route(start)[2][:-1])
                    self.assertTrue(any(
                        len(archer.attack_cells(pos=tile, direction=direction) & path) >= 2
                        for tile in raised for direction in ("down", "up", "left", "right")
                    ))

    def test_airborne_spawns_use_ground_routes_with_coverable_sections(self):
        with patch.object(dungeon, "load_image", return_value=object()):
            dungeon.load_map(21)
        ground = dungeon.monster_spawns()
        self.assertIn((10, -1), ground)
        air = dungeon.airborne_spawns()
        self.assertTrue(air)
        self.assertNotIn((10, -1), air)
        self.assertTrue(set(air) <= set(ground))
        for start in air:
            ground_enemy = dungeon.spawn_monster(dungeon.GOBLIN, start)
            flier = dungeon.spawn_monster(dungeon.CAVE_BAT, start)
            self.assertTrue(flier.airborne)
            self.assertEqual(flier.route, ground_enemy.route)
            self.assertEqual(flier.teleports, ground_enemy.teleports)

    def test_forest_route_unlocks_three_original_encounters_in_order(self):
        with (patch.object(dungeon, "load_image", side_effect=lambda path: Path(path)),
              patch.object(dungeon, "route_rooms", []), patch.object(dungeon, "route_links", []),
              patch.object(dungeon, "route_cover", None)):
            route = dungeon.load_region_route(dungeon.FOREST_REGION)
            self.assertTrue(route.is_file())
            self.assertTrue(dungeon.route_cover.is_file())
            self.assertEqual(dungeon.visible_rooms({0}, []), {0, 1})
            self.assertEqual(dungeon.visible_rooms({0}, [1]), {0, 1, 2})
            self.assertEqual(dungeon.visible_rooms({0}, [1, 2]), {0, 1, 2, 3})
            self.assertFalse(dungeon.route_boss_cleared([1, 2]))
            self.assertTrue(dungeon.route_boss_cleared([1, 2, 3]))

            for room in dungeon.route_rooms[1:]:
                with self.subTest(map_number=room.map_index):
                    image = dungeon.load_map(room.map_index, map_kind=room.map_type, region=room.region)
                    self.assertTrue(image.is_file())
                    self.assertIn("forest-", image.name)
                    self.assertEqual(dungeon.monster_spawns(), dungeon.battle_entrances)
                    self.assertTrue(dungeon.monster_spawns())
                    schedule = dungeon.monster_spawn_schedule(room)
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
            self.assertEqual(dungeon.visible_rooms({0}, []), {0, 1, 2})
            self.assertEqual(dungeon.visible_rooms({0}, [1]), {0, 1, 2, 3})
            self.assertEqual(dungeon.visible_rooms({0, 3}, [1]), {0, 1, 2, 3, 4})
            self.assertEqual(dungeon.visible_rooms({0, 3}, [1, 4]), {0, 1, 2, 3, 4, 6})
            self.assertEqual(dungeon.visible_rooms({0}, [2]), {0, 1, 2, 5})
            self.assertEqual(dungeon.visible_rooms({0, 5}, [2]), {0, 1, 2, 5, 6})
            self.assertFalse(dungeon.route_boss_cleared([1, 2, 4]))
            self.assertTrue(dungeon.route_boss_cleared([2, 6]))
            self.assertEqual(dungeon.route_rooms[3].map_type, dungeon.MapType.TREASURE)
            self.assertEqual(dungeon.route_rooms[3].title, "왕실 금고")
            self.assertEqual(dungeon.route_rooms[5].title, "철책 전실")
            rooms = [room for room in dungeon.route_rooms if room.map_index is not None]
            self.assertEqual([room.title for room in rooms],
                             ["붉은 성문", "흑철 회랑", "근위병 숙소", "마왕의 옥좌"])
            self.assertEqual(rooms[-1].map_type, dungeon.MapType.BOSS)
            self.assertIn(dungeon.CASTLE_OVERLORD, rooms[-1].monsters)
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
