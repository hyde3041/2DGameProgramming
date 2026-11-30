import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game/code"))

from character import Player
from monster import Monster
from player_combat import PlayerCombat


def member(profile):
    return Player(profile=profile, attackSpeed=0, damage=20, hp=100, cost=0, mp=100,
                  champion_copies=2, deployed=True, direction="right")


def enemy(x, y=0, **kwargs):
    return Monster(**(dict(attackSpeed=0, damage=0, hp=500, pos=[x, y], moveSpeed=1) | kwargs))


def traveler(x, **kwargs):
    target = enemy(x, **kwargs)
    path = [(i, 0) for i in range(9, -3, -1)]
    target.assign_route(path[0], path[-1], path, 0)
    target.pos, target.routeIndex = [x, 0], 10 - int(x)
    return target


class SpecialistCombatTests(unittest.TestCase):
    def setUp(self):
        self.battle = PlayerCombat(boss_profiles={"boss"})

    def test_corrosion_stacks_caps_and_spreads_to_a_neighbor_outside_attack_range(self):
        owner = member("32-ascalon")
        victim, outside, flyer = enemy(1), enemy(2), enemy(1, airborne=True)
        monsters = [victim, outside, flyer]
        self.assertTrue(self.battle.use_character_skill(owner, 2, [owner], monsters, 0))
        self.battle.update([owner], monsters, 3.25)
        self.assertEqual((victim.hp, outside.hp, flyer.hp), (446, 500, 500))
        self.assertAlmostEqual(victim._movement_seconds(3.25, 4.25), .55)
        victim.hp = 0
        self.battle.update([owner], [outside, flyer], 3.5)
        self.assertEqual([a.center for a in self.battle.impact_areas if a.skill_id == "shadow-spread"], [(1, 0)])
        self.battle.update([owner], [outside, flyer], 4.5)
        self.assertEqual((outside.hp, flyer.hp), (493, 500))
        self.assertAlmostEqual(outside._movement_seconds(3.5, 4.5), .85)

    def test_vortex_anchors_farthest_and_final_pull_keeps_boss_stationary(self):
        owner = member("33-gladiia")
        closest, anchor, boss = traveler(1), traveler(2), traveler(1, profile="boss")
        enemies = [closest, anchor, boss]
        self.assertTrue(self.battle.use_character_skill(owner, 2, [owner], enemies, 0))
        self.battle.update([owner], enemies, .25)
        self.assertEqual(self.battle.impact_areas[-1].center, (2, 0))
        self.assertEqual(anchor._movement_seconds(.25, 1.25), 0)
        self.assertGreater(closest.pos[0], 1)
        self.battle.update([owner], enemies, 3.25)
        self.assertEqual(anchor.pos, [.5, 0])
        self.assertEqual((boss.pos, boss.hp), ([1, 0], 446))
        self.assertEqual(anchor._movement_seconds(3.25, 4.25), 1)

    def test_cannon_damage_counts_push_and_walk_only_inside_four_second_window(self):
        owner = member("34-weedy")
        mobile, stationary = traveler(2), enemy(3)
        off_lane, flyer = enemy(2, 1), enemy(2, airborne=True)
        targets = [mobile, stationary, off_lane, flyer]
        ground = {(x, 0) for x in range(8)}
        self.assertTrue(self.battle.use_character_skill(owner, 2, [owner], targets, 0, ground_cells=ground))
        self.battle.update([owner], targets, .25)
        self.assertEqual(mobile.pos, [3.5, 0])
        self.assertEqual((mobile.hp, stationary.hp, off_lane.hp, flyer.hp), (454, 471, 500, 500))
        mobile.update(5.25)
        self.battle.update([owner], targets, 5.25)
        self.assertEqual((mobile.hp, stationary.hp), (410, 471))
        self.assertFalse(mobile.travel_meters)

    def test_cannon_stops_at_corner_and_teleport_is_not_counted_as_movement(self):
        owner = member("34-weedy")
        target = enemy(2)
        path = [(2, 0), (3, 0), (3, 7), (3, 8)]
        target.assign_route(path[0], path[-1], path, 0, teleports=(2,))
        targets = [target]
        self.assertTrue(self.battle.use_character_skill(owner, 2, [owner], targets, 0))
        self.battle.update([owner], targets, .25)
        self.assertEqual((target.pos, target.hp), ([3, 0], 460))
        target.update(.75)
        self.battle.update([owner], targets, .75)
        self.assertEqual((target.pos, target.hp), ([3, 7.5], 454))

    def test_antigravity_uses_extended_cells_and_lightens_both_push_and_pull(self):
        owner, weedy = member("35-angelina"), member("34-weedy")
        squad = [owner, weedy]
        targets = [traveler(2), enemy(3, 1, airborne=True), enemy(1), enemy(1), enemy(3)]
        boss = traveler(2, profile="boss")
        self.assertNotIn((3, 1), owner.attack_cells())
        self.assertTrue(self.battle.use_character_skill(owner, 2, squad, targets, 0))
        self.battle.update(squad, targets, .25)
        self.assertIn((3, 1), owner.extended_attack_range()[1])
        self.assertEqual(sum(target.hp < 500 for target in targets), 4)
        self.assertTrue(self.battle.use_character_skill(weedy, 2, squad, [targets[0], boss], .25))
        self.battle.update(squad, [*targets, boss], .5)
        self.assertEqual((targets[0].pos, boss.pos), ([4.25, 0], [2, 0]))
        targets[0].pull_toward((0, 0), 1, distance=1)
        self.assertEqual(targets[0].pos, [2.75, 0])
        self.battle.forget_character_skills(owner)
        self.assertEqual(owner.extended_attack_range(), (set(), set()))
        targets[0].pull_toward((0, 0), 2, distance=1)
        self.assertEqual(targets[0].pos, [1.75, 0])

    def test_scout_lens_field_previews_the_same_extra_row_that_takes_damage(self):
        owner = member("35-angelina")
        owner.apply_relics([4])
        target = enemy(4)
        base = owner.attack_cells()
        self.assertNotIn((4, 0), base)
        self.assertTrue(self.battle.use_character_skill(owner, 2, [owner], [target], 0))
        cells, gained = owner.extended_attack_range()
        self.assertIn((4, 0), gained)
        self.battle.update([owner], [target], .25)
        self.assertEqual(cells, self.battle.impact_areas[-1].cells)
        self.assertLess(target.hp, target.maxHp)
        self.battle.clear()
        self.assertEqual(owner.attack_cells(), base)

    def test_unusable_cannon_does_not_spend_mp_or_damage_airborne_units(self):
        owner = member("34-weedy")
        self.assertFalse(self.battle.use_character_skill(owner, 2, [owner], [enemy(1, airborne=True)], 0))
        self.assertFalse(self.battle.use_character_skill(owner, 2, [owner], [enemy(1)], 0, ground_cells={(2, 0)}))
        self.assertEqual(owner.mp, 100)


if __name__ == "__main__":
    unittest.main()
