import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game/code"))

from character import Player
from monster import Monster
from player_combat import PlayerCombat


def member(profile, **overrides):
    values = dict(attackSpeed=1, damage=100, hp=100, cost=5, deployed=True, champion_copies=3)
    return Player(profile=profile, **(values | overrides))


def enemy(profile="goblin-scout", **overrides):
    values = dict(attackSpeed=1, damage=10, hp=1000, pos=[0, -1])
    return Monster(profile=profile, **(values | overrides))


class RelicCombatTests(unittest.TestCase):
    def test_ranged_basic_and_direct_skill_damage_get_their_own_relic_bonus(self):
        boss = enemy("castle-overlord")
        archer = member("3-crossbowman", mp=100)
        archer.apply_relics((0, 10, 11, 16, 23), upgraded=True)
        combat = PlayerCombat(boss_profiles={"castle-overlord"})
        combat.update([archer], [boss], 0)
        combat.update([archer], [boss], .5)
        combat.update([archer], [boss], .6)
        self.assertEqual(boss.hp, 815)

        self.assertTrue(combat.use_character_skill(archer, 2, [archer], [boss], .6))
        combat.update([archer], [boss], .7)
        self.assertEqual(boss.hp, 297)
        self.assertEqual(archer.damage, 100)

    def test_direct_guard_skill_respects_attack_power_and_skill_relics(self):
        guard = member("23-thunder-fist", mp=100)
        guard.apply_relics((0, 10))
        target = enemy()
        combat = PlayerCombat()
        self.assertTrue(combat.use_character_skill(guard, 2, [guard], [target], 0))
        self.assertEqual(target.hp, 772)

    def test_healing_relics_add_on_immediate_heal_and_leave_regeneration_alone(self):
        cleric = member("4-cleric", mp=100)
        cleric.apply_relics((2, 16, 19), upgraded=True)
        injured = member("0-swordsman", hp=15, maxHp=100, pos=[0, -1])
        combat = PlayerCombat()
        self.assertTrue(combat.use_character_skill(cleric, 1, [cleric, injured], [], 0))
        self.assertEqual(injured.hp, 75)

        herbalist = member("5-herbalist", mp=100)
        herbalist.apply_relics((2, 16, 19), upgraded=True)
        party = [herbalist, injured]
        self.assertTrue(combat.use_character_skill(herbalist, 2, party, [], 0))
        combat.update(party, [], 1)
        self.assertEqual(injured.hp, 81)

    def test_health_armor_and_regeneration_compose_without_stacking_between_battles(self):
        guard = member("1-guardian", hp=80, maxHp=100)
        guard.apply_relics((1, 8, 13, 18))
        self.assertEqual((guard.hp, guard.maxHp), (98, 118))
        self.assertEqual(guard.mitigate_damage(100, 0), 74)
        archer = member("2-archer")
        archer.apply_relics((8, 18))
        self.assertEqual(archer.mitigate_damage(100, 0), 88)

        combat = PlayerCombat()
        combat.update([guard], [], 1.99)
        self.assertEqual(guard.hp, 98)
        combat.update([guard], [], 4.01)
        self.assertEqual(guard.hp, 100)
        guard.apply_relics((1, 8, 13, 18))
        self.assertEqual((guard.hp, guard.maxHp), (100, 118))
        guard.deployed = False
        guard.reset_animation(5)
        guard.deployed = True
        guard.reset_animation(8)
        combat.update([guard], [], 9.99)
        self.assertEqual(guard.hp, 100)
        combat.update([guard], [], 10)
        self.assertEqual(guard.hp, 101)

    def test_scout_lens_expands_displayed_and_actual_attack_range_in_facing_direction(self):
        archer = member("2-archer", direction="right")
        target = enemy(pos=[4, 0])
        self.assertNotIn((4, 0), archer.attack_cells(base=True))
        archer.apply_relics((4,))
        self.assertIn((4, 0), archer.attack_cells(base=True))
        self.assertEqual(archer.targets_in_range([target]), [target])
        guard = member("1-guardian", direction="right")
        cells = guard.attack_cells()
        guard.apply_relics((4,))
        self.assertEqual(guard.attack_cells(), cells)

    def test_saving_gold_and_opening_drums_advance_the_real_hit_clock(self):
        guard = member("0-swordsman", mp=0)
        guard.reset_animation(0)
        guard.apply_relics((6, 7, 21), gold=9, now=0)
        combat = PlayerCombat()
        target = enemy()
        combat.update([guard], [target], 0)
        combat.update([guard], [target], .48)
        self.assertEqual(target.hp, 900)  # .48 · 1.35 crosses the attack frame at .625.
        self.assertAlmostEqual(guard.attack_cycles(16), 21.4)
        guard.update_mp(10)
        self.assertAlmostEqual(guard.mp, 13.5)

    def test_control_relics_extend_stuns_with_a_slow_and_add_slow_to_basic_projectiles(self):
        mage = member("6-frost-mage", mp=100)
        mage.apply_relics((14, 22))
        target = enemy()
        combat = PlayerCombat()
        self.assertTrue(combat.use_character_skill(mage, 2, [mage], [target], 10))
        self.assertAlmostEqual(target._movement_seconds(10, 13), 0)
        self.assertAlmostEqual(target._movement_seconds(13, 15), 1.5)

        ordinary = enemy()
        combat.update([mage], [ordinary], 10)
        combat.update([mage], [ordinary], 10.625)
        combat.update([mage], [ordinary], 11)
        self.assertEqual(ordinary.hp, 900)
        self.assertAlmostEqual(ordinary._movement_seconds(11, 12.5), 1.2)


if __name__ == "__main__":
    unittest.main()
