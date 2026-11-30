import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game/code"))

from character import DEPLOYMENT_COSTS, Player
from main import battle_synergy_at, battle_synergy_rects
from monster import Monster
from player_combat import ATTACK_HIT_FRAMES, PlayerCombat
from synergy import PASSIVE_THRESHOLD, SKILL_THRESHOLD, SYNERGIES, champion_synergies, synergy_counts


def champion(profile, **overrides):
    attributes = dict(attackSpeed=1, damage=20, hp=100, maxHp=100, cost=5, deployed=True)
    attributes.update(overrides)
    return Player(profile=profile, **attributes)


def enemy(x, y, *, hp=100):
    return Monster(attackSpeed=1, damage=10, hp=hp, pos=[x, y])


def members(key):
    return [champion(profile) for profile in DEPLOYMENT_COSTS if key in champion_synergies(profile)]


class SynergyTests(unittest.TestCase):
    def setUp(self):
        self.combat = PlayerCombat()

    def test_every_synergy_can_reach_both_thresholds_with_the_existing_roster(self):
        self.assertEqual((PASSIVE_THRESHOLD, SKILL_THRESHOLD), (3, 5))
        self.assertEqual(tuple(SYNERGIES), ("attack", "ranged", "support", "tactics"))
        counts = synergy_counts(champion(profile) for profile in DEPLOYMENT_COSTS)
        self.assertEqual(counts, dict(attack=16, ranged=31, support=16, tactics=14))
        new_run = synergy_counts(champion(profile) for profile in DEPLOYMENT_COSTS if profile != "6-frost-mage")
        self.assertTrue(all(count >= SKILL_THRESHOLD for count in new_run.values()))

    def test_counts_exclude_undeployed_defeated_and_duplicate_profiles(self):
        roster = [
            champion("0-swordsman", champion_copies=3),
            champion("0-swordsman"),
            champion("1-guardian", deployed=False),
            champion("2-archer", hp=0),
            champion("3-crossbowman"),
            champion("unregistered"),
        ]
        self.assertEqual(synergy_counts(roster), dict(attack=2, ranged=1, support=0, tactics=1))

    def test_sidebar_compacts_active_icons_and_hits_only_available_skill_tiers(self):
        icons = battle_synergy_rects(dict(attack=2, ranged=3, support=0, tactics=5))
        self.assertEqual(tuple(icons), ("ranged", "tactics"))
        first, second = icons.values()
        self.assertLess(first[0], 64)
        self.assertEqual(first[0], second[0])
        self.assertGreater(second[1], first[1] + first[3])

        allies = members("attack")[:SKILL_THRESHOLD]
        left, top, _, _ = battle_synergy_rects(synergy_counts(allies))["attack"]
        self.assertEqual(battle_synergy_at(allies, left + 1, top + 1), "attack")
        self.assertIsNone(battle_synergy_at(allies[:-1], left + 1, top + 1))
        self.assertFalse(battle_synergy_rects(synergy_counts(allies[:2])))

    def test_basic_melee_damage_only_buffs_members_and_ends_on_retreat(self):
        sword = champion("0-swordsman", damage=20)
        guardian = champion("1-guardian", pos=[10, 0])
        archer = champion("2-archer", pos=[20, 0])
        outsider = champion("unregistered", pos=[4, 0])
        roster = [sword, guardian, archer, outsider]
        sword_target, outsider_target = enemy(0, -1), enemy(4, -1)
        enemies = [sword_target, outsider_target]
        self.combat.update(iter(roster), enemies, 0)
        self.combat.update(iter(roster), enemies, 0.625)
        self.assertEqual((sword_target.hp, outsider_target.hp, sword.damage), (76, 80, 20))

        guardian.deployed = False
        self.combat.update(roster, enemies, 1.625)
        self.assertEqual((sword_target.hp, outsider_target.hp, sword.damage), (56, 60, 20))

    def test_projectile_retains_additive_buff_calculated_at_launch(self):
        shooter = champion("3-crossbowman")
        roster = [shooter] + [
            champion(profile, pos=[index * 10 + 10, 0])
            for index, profile in enumerate(("2-archer", "5-herbalist", "7-shadow-thief", "9-whitehair"))
        ]
        target = enemy(0, -1)
        release = ATTACK_HIT_FRAMES[shooter.profile] / 16
        self.combat.update(roster, [target], 0)
        self.combat.update(roster, [target], release)
        shot, = self.combat.projectiles
        self.assertEqual((shot.damage, shooter.damage), (31, 20))
        for character in roster[1:]:
            character.deployed = False
        self.combat.update(roster, [target], release + 0.2)
        self.assertEqual(target.hp, 69)

    def test_support_passive_heals_deployed_allies_over_battle_time(self):
        support = [champion(profile) for profile in ("1-guardian", "4-cleric", "5-herbalist")]
        wounded = champion("0-swordsman", hp=94)
        waiting = champion("2-archer", hp=40, deployed=False)
        dead = champion("9-whitehair", hp=0)
        roster = support + [wounded, waiting, dead]
        for time in (0, 0.1, 0.2, 0.2, 1.0):
            self.combat.update(roster, [], time)
        self.assertEqual((wounded.hp, waiting.hp, dead.hp), (97, 40, 0))

        waiting.deployed = True
        self.combat.update(roster, [], 2.0)
        self.assertEqual((wounded.hp, waiting.hp), (100, 40))
        self.combat.update(roster, [], 3.0)
        self.assertEqual(waiting.hp, 43)
        support[0].deployed = False
        self.combat.update(roster, [], 4.0)
        self.assertEqual(waiting.hp, 43)

    def test_attack_skill_hits_the_union_once_and_requires_a_target(self):
        allies = members("attack")[:SKILL_THRESHOLD]
        allies[0].pos = [10, 0]
        first, second, out = enemy(0, -1), enemy(10, -1), enemy(25, 0)
        self.assertFalse(self.combat.use_synergy_skill("attack", allies[:-1], [first], 0))
        self.assertFalse(self.combat.use_synergy_skill("attack", allies, [out], 0))
        self.assertTrue(self.combat.use_synergy_skill("attack", allies, [first, second, out, first], 0))
        self.assertEqual((first.hp, second.hp, out.hp), (70, 70, 100))
        self.assertEqual({effect.pos for effect in self.combat.effects}, {(0, -1), (10, -1)})
        self.assertFalse(self.combat.use_synergy_skill("attack", allies, [first, second], 1))
        self.combat.clear()
        self.assertTrue(self.combat.use_synergy_skill("attack", allies, [first], 2))

    def test_ranged_skill_selects_at_most_three_enemies_in_range(self):
        allies = members("ranged")
        escaped = enemy(0, -1)
        escaped.reachedGoal = True
        targets = [enemy(0, -1), enemy(0, -2), enemy(0, -3), enemy(0, -4)]
        out_of_range = enemy(0, -5)
        self.assertTrue(self.combat.use_synergy_skill("ranged", allies, [escaped, out_of_range, *targets], 0))
        self.assertEqual([target.hp for target in targets], [75, 75, 75, 100])
        self.assertEqual((escaped.hp, out_of_range.hp), (100, 100))

    def test_support_skill_spends_only_when_an_ally_actually_recovers(self):
        allies = members("support")
        outsider = champion("0-swordsman", hp=90, mp=88)
        waiting = champion("2-archer", hp=20, deployed=False)
        dead = champion("9-whitehair", hp=0)
        roster = allies + [outsider, waiting, dead]
        for character in allies:
            character.mp = character.maxMp
        self.assertFalse(self.combat.use_synergy_skill("support", allies, [], 0))
        allies[0].hp, allies[0].mp = 30, 62
        self.assertTrue(self.combat.use_synergy_skill("support", roster + [allies[0]], [], 0))
        self.assertEqual((allies[0].hp, allies[0].mp, outsider.hp, outsider.mp), (65, 87, 100, 100))
        self.assertEqual((waiting.hp, waiting.mp, dead.hp, dead.mp), (20, 0, 0, 0))
        self.assertFalse(self.combat.use_synergy_skill("support", roster, [], 1))

    def test_tactics_skill_hits_all_living_enemies_still_on_the_field(self):
        allies = members("tactics")
        far = enemy(50, 50)
        low_health = enemy(0, 0, hp=5)
        escaped = enemy(0, 0)
        escaped.reachedGoal = True
        defeated = enemy(0, 0, hp=0)
        self.assertFalse(self.combat.use_synergy_skill("tactics", allies, [escaped, defeated], 0))
        self.assertTrue(self.combat.use_synergy_skill("tactics", allies, [far, low_health, escaped, defeated], 0))
        self.assertEqual((far.hp, low_health.hp, escaped.hp, defeated.hp), (80, 0, 100, 0))
        self.assertEqual(self.combat.synergy_skills_used, {"tactics"})


if __name__ == "__main__":
    unittest.main()
