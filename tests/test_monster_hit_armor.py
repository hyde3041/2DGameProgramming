import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game/code"))

from character import Player
from monster import Monster
from player_combat import PlayerCombat
from synergy import SKILL_THRESHOLD, SYNERGIES


def player(profile, **overrides):
    stats = dict(attackSpeed=1, damage=20, hp=100, cost=5, mp=100, deployed=True, champion_copies=3)
    return Player(profile=profile, **(stats | overrides))


def enemy(x, y, *, armor=0, hp=100, **overrides):
    stats = dict(attackSpeed=1, damage=1, hp=hp, pos=[x, y], hit_armor=armor)
    return Monster(**(stats | overrides))


class MonsterHitArmorTests(unittest.TestCase):
    def setUp(self):
        self.combat = PlayerCombat()

    def cast(self, champion, targets, now=0):
        return self.combat.use_character_skill(champion, 2, [champion], targets, now)

    def test_a_strike_breaks_one_layer_even_if_its_damage_would_be_lethal(self):
        sword = player("0-swordsman", damage=900)
        target = enemy(0, -1, armor=2)
        self.combat.update([sword], [target], 0)
        first = sword.attack_hit_phase
        for cycle, armor in ((0, 1), (1, 0)):
            self.combat.update([sword], [target], first + cycle)
            self.combat.update([sword], [target], first + cycle)
            self.assertEqual((target.hit_armor, target.max_hit_armor, target.hp), (armor, 2, 100))
            hit, = self.combat.effects
            self.assertEqual((hit.armor_hits_left, hit.damage), (armor, 0))

        sword.damage = 20
        self.combat.update([sword], [target], first + 2)
        hit, = self.combat.effects
        self.assertEqual((target.hp, hit.armor_hits_left, hit.damage), (80, None, 20))

    def test_the_ten_white_storm_attacks_count_individually(self):
        whitehair = player("9-whitehair")
        target = enemy(0, -1, armor=3)
        self.assertTrue(self.cast(whitehair, [target]))
        self.assertEqual((target.hit_armor, target.hp), (2, 100))
        for time, armor, hp in ((.1, 1, 100), (.2, 0, 100), (.3, 0, 92)):
            self.combat.update([whitehair], [target], time)
            self.assertEqual((target.hit_armor, target.hp), (armor, hp))
        self.combat.update([whitehair], [target], .9)
        self.assertEqual(target.hp, 44)

    def test_projectiles_spend_armor_on_their_locked_target_only_at_impact(self):
        archer = player("2-archer")
        target = enemy(0, -1, armor=1)
        other = enemy(0, -2, armor=2)
        monsters = [target, other]
        self.combat.update([archer], monsters, 0)
        release = archer.attack_hit_phase
        self.combat.update([archer], monsters, release)
        self.assertEqual((len(self.combat.projectiles), target.hit_armor), (1, 1))
        other.pos = [0, -.5]
        self.combat.update([archer], monsters, release + .06)
        self.assertEqual((target.hit_armor, other.hit_armor), (1, 2))
        self.combat.update([archer], monsters, release + .2)
        self.assertEqual((target.hit_armor, target.hp, other.hit_armor), (0, 100, 2))
        impact, = self.combat.effects
        self.assertIs(impact.target, target)
        self.assertEqual(impact.armor_hits_left, 0)

    def test_area_resolves_one_layer_per_armored_recipient_and_hp_for_the_rest(self):
        bulwark = player("13-ember-bulwark")
        warded = enemy(0, -1, armor=2)
        plain = enemy(1, 0)
        outside = enemy(0, -2, armor=3)
        self.assertTrue(self.cast(bulwark, [warded, plain, outside, warded]))
        self.assertEqual((warded.hit_armor, warded.hp, plain.hp, outside.hit_armor), (1, 100, 60, 3))
        impacts = [effect for effect in self.combat.effects if effect.target is not None]
        self.assertEqual([(item.damage, item.armor_hits_left) for item in impacts], [(0, 1), (40, None)])
        self.assertEqual(len(self.combat.impact_areas), 1)

    def test_stun_only_and_zero_damage_leave_layers_intact(self):
        mage = player("6-frost-mage", damage=0)
        target = enemy(0, -1, armor=2)
        self.assertTrue(self.cast(mage, [target]))
        self.assertTrue(target.is_stunned(.2))
        self.assertEqual((target.hit_armor, target.hp), (2, 100))
        self.assertTrue(all(effect.armor_hits_left is None for effect in self.combat.effects))
        sword = player("0-swordsman", damage=0)
        self.combat.update([sword], [target], 0)
        self.combat.update([sword], [target], sword.attack_hit_phase)
        self.assertEqual((target.hit_armor, target.hp), (2, 100))

    def test_shield_bash_applies_stun_when_armor_absorbs_the_lethal_blow(self):
        defender = player("1-guardian", damage=100)
        target = enemy(0, -1, armor=1, hp=20)
        target.blockedBy = defender
        self.assertTrue(self.cast(defender, [target]))
        self.assertTrue(target.is_stunned(.2))
        self.assertEqual((target.hit_armor, target.hp), (0, 20))
        impact = next(effect for effect in self.combat.effects if effect.target is target)
        self.assertGreater(impact.visual_delay, 0)
        self.assertEqual((impact.armor_hits_left, impact.damage), (0, 0))

    def test_mastered_thunder_forms_counts_both_hits_and_keeps_their_visual_delays(self):
        fist = player("23-thunder-fist", maxMp=150)
        target = enemy(0, -1, armor=7)
        for time in range(6):
            fist.mp = fist.maxMp
            self.assertTrue(self.cast(fist, [target], time))
        combo = [effect for effect in self.combat.effects if effect.started_at == 5 and effect.target is target]
        self.assertEqual((target.hit_armor, target.hp), (0, 100))
        self.assertEqual([effect.armor_hits_left for effect in combo], [1, 0])
        self.assertLess(0, combo[0].visual_delay)
        self.assertLess(combo[0].visual_delay, combo[1].visual_delay)

    def test_synergy_hit_spends_a_single_layer_per_monster(self):
        allies = [player(profile) for profile in sorted(SYNERGIES["tactics"].profiles)[:SKILL_THRESHOLD]]
        warded = enemy(5, -2, armor=2)
        plain = enemy(6, -2)
        self.assertTrue(self.combat.use_synergy_skill("tactics", allies, [warded, warded, plain], 0))
        self.assertEqual((warded.hit_armor, warded.hp), (1, 100))
        self.assertEqual(plain.hp, 100 - SYNERGIES["tactics"].skill_damage)

    def test_castle_overlord_swing_triggers_the_heavy_shield_response(self):
        defender = player("15-stone-shell", hp=60, maxHp=100)
        ruler = enemy(0, 0, profile="castle-overlord")
        self.assertTrue(self.cast(defender, [ruler]))
        self.assertTrue(ruler.try_attack([defender], now=0))
        ruler.update(ruler.attack_hit_phase, allies=[defender])
        self.assertEqual(defender.hp, 90)


if __name__ == "__main__":
    unittest.main()
