import sys
import unittest
from pathlib import Path
from types import SimpleNamespace


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game/code"))

from character import Player
from monster import Monster, update_monsters
from user import User


def ally(**overrides):
    settings = dict(attackSpeed=1, damage=10, hp=100, cost=5, deployed=True, pos=[0, 0])
    return Player(**{**settings, **overrides})


def enemy(**overrides):
    settings = dict(attackSpeed=1, damage=5, hp=50, moveSpeed=1)
    monster = Monster(**{**settings, **overrides})
    monster.assign_route([0, 0], [10, 0], [[0, 0], [10, 0]], 0)
    return monster


class PlayerStatusTests(unittest.TestCase):
    def test_attack_speed_integrates_only_buff_window_without_resetting_cycles(self):
        player = ally()
        target = SimpleNamespace(race="monster", hp=10, pos=[0, -1])
        player.update_state([target], now=0)
        self.assertTrue(player.apply_skill_buff(0.5, 1.0, attack_speed_multiplier=2.0))
        for now, cycles in ((0.25, .25), (0.5, .5), (1.0, 1.5), (1.5, 2.5), (3.0, 4.0)):
            with self.subTest(now=now):
                player.update_state([target], now=now)
                self.assertAlmostEqual(player.attack_cycles(now), cycles)
                self.assertEqual(player.motion_frame(16, 16), int(cycles * 16) % 16)
        self.assertEqual(player.attackSpeed, 1)

    def test_clear_removes_effect_but_preserves_elapsed_attack_progress(self):
        player = ally()
        target = SimpleNamespace(race="monster", hp=10, pos=[0, -1])
        player.update_state([target], now=0)
        self.assertTrue(player.apply_skill_buff(0, 3, damage_bonus=30, attack_speed_multiplier=2))
        player.sync_animation_time(0.5)
        self.assertEqual(player.attack_cycles(), 1)
        player.clear_skill_buffs()
        self.assertEqual(player.skill_damage_bonus(0.5), 0)
        self.assertEqual(player.attack_cycles(), 1)
        self.assertEqual(player.attack_cycles(1.0), 1.5)

    def test_recasting_identical_buff_extends_one_window_without_stacking(self):
        player = ally()
        target = SimpleNamespace(race="monster", hp=10, pos=[0, -1])
        player.update_state([target], now=0)
        bonus = dict(damage_bonus=35, attack_speed_multiplier=1.4)
        self.assertTrue(player.apply_skill_buff(0, 2, first_skill=True, **bonus))
        self.assertTrue(player.apply_skill_buff(.5, 2, **bonus))
        self.assertFalse(player.apply_skill_buff(.5, 1, **bonus))
        self.assertEqual(player.skill_damage_bonus(.75), 35)
        self.assertEqual(player.skill_buff_kinds(.75, first_skill_only=True), ("power", "haste"))
        self.assertEqual(player.skill_damage_bonus(2.25), 35)
        self.assertEqual(player.skill_buff_kinds(2.25, first_skill_only=True), ())
        self.assertEqual(player.skill_damage_bonus(2.5), 0)
        self.assertAlmostEqual(player.attack_cycles(2.25), 3.15)
        self.assertAlmostEqual(player.attack_cycles(3), 4)

    def test_damage_and_reduction_expire_and_keep_base_stats_and_hp_integral(self):
        player = ally()
        self.assertTrue(player.apply_skill_buff(1, 1, damage_bonus=35, damage_reduction=.5))
        self.assertTrue(player.apply_skill_buff(1.5, 1, damage_bonus=20, damage_reduction=.25))
        self.assertEqual(player.skill_damage_bonus(0.99), 0)
        self.assertEqual(player.skill_damage_bonus(1), 35)
        self.assertEqual(player.skill_damage_bonus(1.75), 55)
        self.assertEqual(player.skill_damage_bonus(2), 20)
        self.assertEqual(player.skill_damage_bonus(2.5), 0)
        self.assertEqual(player.mitigate_damage(7, 1.75), 3)
        self.assertEqual(player.mitigate_damage(7, 2), 5)
        self.assertEqual(player.mitigate_damage(7, 2.5), 7)
        self.assertEqual(player.mitigate_damage(1, 1.25), 0)
        self.assertEqual(player.damage, 10)

    def test_monster_uses_shield_at_actual_hit_even_if_update_crosses_expiry(self):
        player = ally(canStop=1)
        monster = enemy()
        update_monsters([monster], [player], 0)
        self.assertTrue(player.apply_skill_buff(.25, .5, damage_reduction=.5))
        update_monsters([monster], [player], 1.0)
        self.assertEqual(player.hp, 98)
        self.assertIs(type(player.hp), int)
        update_monsters([monster], [player], 1.5)
        self.assertEqual(player.hp, 93)

    def test_withdraw_and_battle_boundaries_remove_statuses_but_keep_copies_and_gold(self):
        player = ally(champion_copies=3)
        user = User(money=9, scene=1)
        user.character = [player]
        user.begin_battle(1, 0)
        self.assertTrue(user.deploy_character(player, [0, 0], 0))
        self.assertTrue(player.apply_skill_buff(0, 60, damage_bonus=40))
        self.assertTrue(user.withdraw_character(player, 1))
        self.assertEqual(player.skill_damage_bonus(1), 0)
        self.assertTrue(player.apply_skill_buff(1, 60, damage_bonus=40))
        self.assertFalse(user.finish_battle(cleared=False))
        self.assertEqual(player.skill_damage_bonus(1), 0)
        self.assertEqual((user.money, player.champion_copies), (9, 3))
        self.assertTrue(player.apply_skill_buff(1, 60, damage_bonus=40))
        user.begin_battle(2, 10)
        self.assertEqual(player.skill_damage_bonus(10), 0)


class MonsterStatusTests(unittest.TestCase):
    def test_stun_integrates_move_before_cast_and_after_expiry(self):
        monster = enemy()
        target = ally(pos=[1, 0], canStop=0)
        self.assertTrue(monster.apply_stun(.5, 1.5))
        monster.update(1)
        self.assertTrue(monster.is_stunned(1))
        self.assertEqual(monster.pos, [.5, 0])
        self.assertFalse(monster.try_attack([target], now=1))
        monster.update(3)
        self.assertFalse(monster.is_stunned(3))
        self.assertEqual(monster.pos, [1.5, 0])

    def test_stunned_monster_keeps_blocker_cancels_windup_and_restarts_on_recovery(self):
        monster = enemy()
        player = ally(canStop=1)
        update_monsters([monster], [player], 0)
        self.assertIs(monster.blockedBy, player)
        self.assertTrue(monster.apply_stun(.25, 1))
        update_monsters([monster], [player], .75)
        self.assertTrue(monster.apply_stun(.75, 1))
        self.assertFalse(monster.apply_stun(1, .25))
        for now in (1, 1.5, 1.75, 2.24):
            with self.subTest(now=now):
                update_monsters([monster], [player], now)
                self.assertIs(monster.blockedBy, player)
                self.assertEqual(monster.pos, [0, 0])
                self.assertEqual(player.hp, 100)
        update_monsters([monster], [player], 2.25)
        self.assertEqual(player.hp, 95)
        self.assertIs(monster.blockedBy, player)

    def test_slow_and_stun_keep_strongest_slow_and_use_exact_elapsed_windows(self):
        monster = enemy()
        self.assertTrue(monster.apply_slow(.5, 2, .5))
        self.assertTrue(monster.apply_slow(1, 1, .25))
        self.assertFalse(monster.apply_slow(1, .5, .75))
        self.assertTrue(monster.apply_stun(1.5, .5))
        monster.update(3)
        self.assertAlmostEqual(monster.pos[0], 1.625)
        monster.update(4)
        self.assertAlmostEqual(monster.pos[0], 2.625)
        self.assertEqual(monster.moveSpeed, 1)

    def test_stun_stops_teleport_until_recovery_and_route_reset_clears_statuses(self):
        monster = enemy()
        route = [[0, 0], [3, 0], [5, 0]]
        monster.assign_route(route[0], route[-1], route, 0, teleports={1})
        self.assertTrue(monster.apply_stun(0, 1))
        monster.update(.5)
        self.assertEqual(monster.pos, [0, 0])
        monster.update(1.25)
        self.assertEqual(monster.pos, [3.25, 0])

        self.assertTrue(monster.apply_slow(1.25, 10, .5))
        self.assertTrue(monster.apply_stun(1.25, 10))
        monster.assign_route([0, 0], [5, 0], [[0, 0], [5, 0]], 2)
        self.assertFalse(monster.is_stunned(2))
        monster.update(3)
        self.assertEqual(monster.pos, [1, 0])


if __name__ == "__main__":
    unittest.main()
