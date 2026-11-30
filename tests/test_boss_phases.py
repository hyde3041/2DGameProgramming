import sys
import unittest
from math import dist
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game/code"))

import map as dungeon
from boss_phases import CASTLE_OVERLORD, FOREST_BOSS_FAST, FOREST_BOSS_HEAVY, FOREST_SPLIT_BOSS, BossPhases
from main import BOSS_ESCAPE_PROFILES, BOSS_HALF_HEALTH_PROFILES
from monster import Monster, split_defeated_monsters
from player_combat import PlayerCombat


class BossPhaseTests(unittest.TestCase):
    def test_half_health_immunity_blocks_follow_up_hits_then_expires_once(self):
        for profile in BOSS_HALF_HEALTH_PROFILES:
            with self.subTest(profile=profile):
                combat = PlayerCombat(half_health_profiles=BOSS_HALF_HEALTH_PROFILES)
                boss = Monster(profile=profile, hp=175, attackSpeed=1, damage=5)
                boss.assign_route((0, 0), (2, 0), [(0, 0), (1, 0), (2, 0)], now=0)
                boss.pos = [0.5, 0]

                combat._hit(boss, 400, "1-swordsman", "right", 4)
                self.assertEqual((boss.hp, boss.half_health_started_at), (88, 4))
                combat._hit(boss, 400, "1-swordsman", "right", 4, kind="skill")
                self.assertFalse(boss.pull_toward((1, 0), 4.5, distance=.5))
                self.assertEqual((boss.hp, len(combat.effects)), (88, 1))

                expires_at = boss.half_health_invulnerable_until
                self.assertFalse(boss.is_half_health_invulnerable(expires_at))
                combat._hit(boss, 400, "1-swordsman", "right", expires_at)
                self.assertEqual((boss.hp, boss.half_health_started_at), (0, 4))

    def test_boss_fragments_and_regular_monsters_keep_normal_hp(self):
        combat = PlayerCombat(boss_profiles=BOSS_ESCAPE_PROFILES, half_health_profiles=BOSS_HALF_HEALTH_PROFILES)
        for profile in (FOREST_BOSS_FAST, FOREST_BOSS_HEAVY, "goblin"):
            with self.subTest(profile=profile):
                monster = Monster(profile=profile, hp=100, attackSpeed=1, damage=5)
                combat._hit(monster, 400, "1-swordsman", "right", 4)
                self.assertEqual(monster.hp, 0)
                self.assertIsNone(monster.half_health_started_at)

    def test_forest_boss_splits_once_onto_two_walkable_paths_from_the_altar(self):
        with (patch.object(dungeon, "load_image", return_value=object()),
              patch.object(dungeon, "battle_cells", {}), patch.object(dungeon, "battle_grid", {}),
              patch.object(dungeon, "battle_entrances", []), patch.object(dungeon, "battle_goals", []),
              patch.object(dungeon, "_monster_routes", {}), patch.object(dungeon, "_monster_portals", {}),
              patch.object(dungeon, "dungeon_map", None), patch.object(dungeon, "map_type", dungeon.MapType.START),
              patch.object(dungeon, "map_index", 0)):
            dungeon.load_map(2, dungeon.MapType.BOSS, region=dungeon.FOREST_REGION)
            room = dungeon.Room(dungeon.MapType.BOSS, 0, 0, 2, region=dungeon.FOREST_REGION)
            spawn_time, profile, hp = next(entry for entry in dungeon.monster_spawn_schedule(room)
                                           if entry[1] == FOREST_SPLIT_BOSS)
            parent = dungeon.spawn_monster(profile, dungeon.battle_entrances[0], now=spawn_time, hp=hp)
            parent.update(spawn_time + 2)
            self.assertEqual(tuple(parent.pos), dungeon.FOREST_BOSS_ROOT)
            parent.hp = 0
            phases = BossPhases()
            fast, heavy = phases.split_defeated([parent, parent], 30, route_for=dungeon.forest_split_routes)

            self.assertEqual((fast.profile, heavy.profile), (FOREST_BOSS_FAST, FOREST_BOSS_HEAVY))
            self.assertGreater(fast.moveSpeed, heavy.moveSpeed)
            self.assertLess(fast.hp, heavy.hp)
            self.assertNotEqual(fast.route[1], heavy.route[1])
            self.assertNotEqual(fast.pos, heavy.pos)
            for child in fast, heavy:
                self.assertEqual(tuple(child.route[0]), dungeon.FOREST_BOSS_ROOT)
                self.assertIn(tuple(child.route[-1]), dungeon.battle_goals)
                self.assertTrue(all(dungeon.battle_cells[tuple(tile)]["walkable"] for tile in child.route))
                self.assertTrue(all(dist(a, b) == 1 for a, b in zip(child.route, child.route[1:])))
                self.assertFalse(child.reachedGoal)
                child.update(60)
                self.assertTrue(child.reachedGoal)
            self.assertEqual(phases.split_defeated([parent, fast, heavy], 31, route_for=dungeon.forest_split_routes), [])
            fast.hp = heavy.hp = 0
            self.assertEqual(split_defeated_monsters([fast, heavy], 60), [])
            effect, = phases.visuals(30.2)
            self.assertEqual(effect.kind, "forest-split")
            self.assertEqual(effect.cells, (tuple(fast.route[1]), tuple(heavy.route[1])))

    def test_overlord_recharges_once_even_if_first_health_bar_takes_overkill(self):
        phases = BossPhases()
        boss = Monster(profile=CASTLE_OVERLORD, hp=268, attackSpeed=1, damage=5, hit_armor=12)
        boss.hit_armor = 0
        phases.after_damage(boss, boss.hp, 1, 4)
        self.assertEqual(phases.before_damage(boss, 100, 4.2), 150)
        self.assertEqual(phases.before_damage(boss, 100, 8.6), 100)

        boss.hp = 0
        phases.after_damage(boss, 268, 0, 4.5)
        self.assertEqual((boss.hp, boss.hit_armor), (134, 12))
        self.assertEqual(phases.before_damage(boss, 100, 4.5), 100)
        event, = phases.visuals(4.6)
        self.assertEqual(event.kind, "castle-shield-renew")

        boss.hit_armor = 0
        phases.after_damage(boss, 134, 1, 6)
        self.assertEqual(phases.before_damage(boss, 100, 6.5), 150)
        boss.hp = 0
        phases.after_damage(boss, 134, 0, 6.5)
        self.assertEqual((boss.hp, boss.hit_armor), (0, 0))

    def test_regular_armor_has_no_overlord_damage_bonus_or_recharge(self):
        phases = BossPhases()
        knight = Monster(profile="castle-knight", hp=50, maxHp=100, attackSpeed=1, damage=5, hit_armor=5)
        knight.hit_armor = 0
        phases.after_damage(knight, 100, 1, 4)
        self.assertEqual(phases.before_damage(knight, 10, 4.2), 10)
        self.assertEqual((knight.hp, knight.hit_armor, phases.visuals(4.2)), (50, 0, ()))


if __name__ == "__main__":
    unittest.main()
