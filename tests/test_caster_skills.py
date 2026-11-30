import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game/code"))

from character import Player
from monster import Monster
from player_combat import PlayerCombat


def caster(profile, **overrides):
    settings = dict(attackSpeed=0, damage=20, hp=100, cost=8, mp=100, deployed=True, champion_copies=2,
                    direction="down", attackRange=[(0, 0), (0, -1), (1, -1), (-1, -1), (0, -2)])
    return Player(profile=profile, **{**settings, **overrides})


def enemy(position, *, profile="goblin", **overrides):
    return Monster(attackSpeed=1, damage=5, hp=100, pos=list(position), profile=profile, **overrides)


class CasterSkillTests(unittest.TestCase):
    def setUp(self):
        self.combat = PlayerCombat(boss_profiles={"boss"})

    def test_wave_hits_only_the_shown_extended_cells_and_cannot_control_boss(self):
        ripple = caster("24-ripple-mage", direction="right", attackRange=[(0, 0), (0, -1)])
        regular = enemy((2.15, 0))
        regular.assign_route((-2, 0), (4, 0), [(x, 0) for x in range(-2, 5)], 0)
        regular.pos, regular.routeIndex = [2.15, 0], 5
        boss = enemy((2.15, 0), profile="boss", hit_armor=1)
        boss.assign_route((-2, 0), (4, 0), [(x, 0) for x in range(-2, 5)], 0)
        boss.pos, boss.routeIndex = [2.15, 0], 5
        outside = enemy((3, 0))
        monsters = [regular, boss, outside]

        self.assertNotIn((2, 0), ripple.attack_cells())
        self.assertTrue(self.combat.use_character_skill(ripple, 2, [ripple], monsters, 0))
        self.assertEqual(ripple.mp, 70)
        self.combat.update([ripple], monsters, .23)
        self.assertEqual(regular.hp, 100)
        self.combat.update([ripple], monsters, .24)
        area, = self.combat.impact_areas
        self.assertEqual(area.cells, {(0, 0), (1, 0), (2, 0)})
        self.assertEqual((regular.hp, boss.hp, boss.hit_armor, outside.hp), (89, 100, 0, 100))
        self.assertAlmostEqual(regular.pos[0], 1.90)
        self.assertAlmostEqual(regular._movement_seconds(.24, .72), .48 * .65)
        self.assertTrue(any(event.kind == "echo-pulse" for event in self.combat.effects))

        self.combat.update([ripple], monsters, .72)
        self.combat.update([ripple], monsters, 1.20)
        self.assertEqual((regular.hp, boss.hp, outside.hp), (67, 78, 100))
        self.assertAlmostEqual(regular.pos[0], 1.40)
        self.assertEqual(boss.pos, [2.15, 0])
        self.assertAlmostEqual(boss._movement_seconds(.24, .72), .48)

    def test_wave_does_not_accept_targets_excluded_from_rendered_terrain(self):
        ripple = caster("24-ripple-mage", direction="right", attackRange=[(0, -1)])
        target = enemy((2, 0))
        self.assertFalse(self.combat.use_character_skill(ripple, 2, [ripple], [target], 0,
                                                        ground_cells={(1, 0)}))
        self.assertEqual(ripple.mp, 100)

    def test_dream_seeds_pause_two_ordinary_targets_then_burst_at_each_position(self):
        dream = caster("25-dream-mage")
        first, second = enemy((0, -1)), enemy((1, -1))
        extra, outside = enemy((0, -2)), enemy((2, -2))
        boss = enemy((-1, -1), profile="boss")
        targets = [first, second, extra, outside, boss]
        self.assertTrue(self.combat.use_character_skill(dream, 2, [dream], targets, 0))
        self.assertEqual(dream.mp, 72)
        self.combat.update([dream], targets, 2.39)
        self.assertTrue(first.is_stunned(2.39) and second.is_stunned(2.39))
        self.assertFalse(extra.is_stunned(2.39) or boss.is_stunned(2.39))
        self.assertFalse(first.try_attack([dream], now=2.39))
        self.assertEqual([target.hp for target in targets], [100] * 5)
        self.assertEqual([event.target for event in self.combat.effects if event.kind == "dream-mark"], [first, second])

        self.combat.update([dream], targets, 2.4)
        self.assertFalse(first.is_stunned(2.4) or second.is_stunned(2.4))
        self.assertEqual([target.hp for target in targets], [56, 56, 78, 100, 78])
        self.assertEqual([(area.center, area.radius) for area in self.combat.impact_areas],
                         [((0, -1), 1.15), ((1, -1), 1.15)])
        self.assertEqual([event.pos for event in self.combat.effects if event.kind == "dream-burst"],
                         [(0, -1), (1, -1)])

    def test_dream_boss_only_does_not_spend_mp_and_retreat_cancels_pending_burst(self):
        dream = caster("25-dream-mage")
        boss = enemy((0, -1), profile="boss")
        self.assertFalse(self.combat.use_character_skill(dream, 2, [dream], [boss], 0))
        self.assertEqual(dream.mp, 100)
        seed = enemy((1, -1))
        self.assertTrue(self.combat.use_character_skill(dream, 2, [dream], [boss, seed], 0))
        self.combat.forget_character_skills(dream)
        self.combat.update([dream], [boss, seed], 2.4)
        self.assertEqual((boss.hp, seed.hp), (100, 100))
        self.assertFalse(self.combat.impact_areas)

    def test_route_retreat_stops_at_the_arrival_side_of_a_teleport(self):
        target = enemy((6.15, 0))
        target.assign_route((0, 0), (7, 0), [(0, 0), (1, 0), (6, 0), (7, 0)], 0, teleports=(2,))
        target.pos, target.routeIndex = [6.15, 0], 3
        self.assertTrue(target.retreat_along_route(1, distance=.25))
        self.assertEqual((target.pos, target.routeIndex), ([6, 0], 3))
        self.assertFalse(target.retreat_along_route(1, distance=.25))


if __name__ == "__main__":
    unittest.main()
