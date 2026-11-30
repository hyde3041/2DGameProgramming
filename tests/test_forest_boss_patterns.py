import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game/code"))

from character import Player
from forest_boss_patterns import (
    FOREST_ANTLER_BOSS,
    FOREST_CARAPACE_BOSS,
    FOREST_SPLIT_BOSS,
    FOREST_WARDEN_BOSS,
    FOREST_WARDEN_FIST,
    ForestBossPatterns,
)
from monster import Monster, update_monsters
from player_combat import PlayerCombat


class ForestBossPatternTests(unittest.TestCase):
    def setUp(self):
        self.patterns = ForestBossPatterns()
        self.tiles = {(x, y) for x in range(-3, 7) for y in range(-3, 4)}
        self.primary = tuple((x, 0) for x in range(6))
        self.alternate = ((0, 0), (0, -1), (0, -2), (1, -2))

    @staticmethod
    def fighter(x, y):
        return Player(profile="1-guardian", attackSpeed=1, damage=10, hp=100,
                      cost=1, deployed=True, pos=[x, y], canStop=0)

    def boss(self, profile):
        monster = Monster(profile=profile, attackSpeed=1, damage=10, hp=100, moveSpeed=0,
                          lethal_attacks=False)
        monster.assign_route(self.primary[0], self.primary[-1], self.primary, 0)
        return monster

    def update(self, monsters, allies, now):
        return self.patterns.update(monsters, allies, now, damage_tiles=self.tiles, ground_tiles=self.tiles,
                                    branch_paths=(self.primary, self.alternate))

    def find(self, kind, now):
        return next(event for event in self.patterns.visuals(now) if event.kind == kind)

    def test_root_lash_keeps_basic_attacks_and_exactly_one_special_hit(self):
        root = self.boss(FOREST_SPLIT_BOSS)
        front, outside = self.fighter(1, 0), self.fighter(1, 2)
        for step in range(27):
            now = step / 10
            self.update([root], [front, outside], now)
            update_monsters([root], [front, outside], now)
        event = self.find("forest-root-lash", 2.6)
        self.assertEqual(event.cells, ((1, 0), (2, 0)))
        self.assertLess(front.hp, 100)
        previous = front.hp
        self.update([root], [front, outside], event.impact_at - .01)
        update_monsters([root], [front, outside], event.impact_at - .01)
        self.assertEqual(front.hp, previous)
        for _ in range(2):
            self.update([root], [front, outside], event.impact_at)
            update_monsters([root], [front, outside], event.impact_at)
        self.assertEqual((front.hp, outside.hp), (previous - 14, 100))

    def test_half_hp_war_gear_detaches_only_once_and_break_weakens_slam(self):
        warden = self.boss(FOREST_WARDEN_BOSS)
        fighter = self.fighter(1, 0)
        combat = PlayerCombat(forest_patterns=self.patterns, half_health_profiles=(warden.profile,))
        self.update([warden], [fighter], 0)
        combat._hit(warden, 100, fighter.profile, fighter.direction, .1)
        self.assertEqual(warden.hp, 50)
        combat._hit(warden, 100, fighter.profile, fighter.direction, .1)
        self.assertEqual(warden.hp, 50)
        self.update([warden], [fighter], .1)
        detach = self.find("warden-detach", .1)
        self.assertEqual(detach.cells, ())
        self.assertEqual(self.update([warden], [fighter], detach.impact_at - .01), [])
        fist, = self.update([warden], [fighter], detach.impact_at)
        self.assertEqual((fist.profile, tuple(fist.pos), fist.moveSpeed), (FOREST_WARDEN_FIST, detach.target, 0))
        self.assertTrue(self.patterns.is_detached(warden))
        self.assertEqual(self.update([warden, fist], [fighter], detach.impact_at), [])
        fist.hp = 0
        self.update([warden, fist], [fighter], detach.impact_at + .2)
        self.find("warden-fist-break", detach.impact_at + .2)
        self.assertTrue(self.patterns.is_detached(warden))
        next_cast = detach.ends_at + 6.5
        self.update([warden], [fighter], next_cast)
        slam = self.find("warden-slam", next_cast)
        self.assertEqual(slam.cells, ((1, 0),))

    def test_half_hp_pattern_interrupts_a_regular_windup_for_every_forest_boss(self):
        for profile, regular, phase in (
            (FOREST_SPLIT_BOSS, "forest-root-lash", "forest-root-lash"),
            (FOREST_WARDEN_BOSS, "warden-slam", "warden-detach"),
            (FOREST_ANTLER_BOSS, "antler-charge", "antler-charge"),
            (FOREST_CARAPACE_BOSS, "spore-cloud", "spore-cloud"),
        ):
            with self.subTest(profile=profile):
                self.patterns.clear()
                boss = self.boss(profile)
                fighter = self.fighter(1, 0)
                combat = PlayerCombat(forest_patterns=self.patterns, half_health_profiles=(profile,))
                self.update([boss], [fighter], 0)
                self.update([boss], [fighter], 2.6)
                usual = self.find(regular, 2.6)
                self.assertTrue(boss.is_stunned(2.7))

                combat._hit(boss, 100, fighter.profile, fighter.direction, 2.7)
                self.update([boss], [], 2.7)
                event = self.find(phase, 2.7)
                self.assertEqual(event.started_at, 2.7)
                self.assertNotIn(usual, self.patterns.visuals(2.7))
                before_impact = min(usual.impact_at, event.impact_at - .01)
                self.assertFalse(self.update([boss], [fighter], before_impact))
                self.assertEqual(fighter.hp, 100)
                combat._hit(boss, 100, fighter.profile, fighter.direction, event.impact_at - .01)
                self.assertEqual(boss.hp, 50)

                self.update([boss], [fighter], event.impact_at)
                combat._hit(boss, 100, fighter.profile, fighter.direction, boss.half_health_invulnerable_until)
                self.assertEqual(boss.hp, 0)

    def test_defeated_warden_cleans_up_detached_fist(self):
        warden = self.boss(FOREST_WARDEN_BOSS)
        warden.hp = 50
        self.update([warden], [], 0)
        event = self.find("warden-detach", 0)
        fist, = self.update([warden], [], event.impact_at)
        self.update([warden, fist], [], event.impact_at + .1)
        warden.hp = 0
        self.update([fist], [], event.impact_at + .2)
        self.assertEqual(fist.hp, 0)
        self.find("warden-fist-break", event.impact_at + .2)

    def test_antler_phase_hits_two_paths_without_duplicate_ticks_or_finishing_route(self):
        stag = self.boss(FOREST_ANTLER_BOSS)
        stag.hp = 50
        root, primary, echo, safe = (self.fighter(*point) for point in ((0, 0), (2, 0), (0, -2), (2, 1)))
        allies = [root, primary, echo, safe]
        self.update([stag], allies, 0)
        cast = self.find("antler-charge", 0)
        self.assertEqual(cast.paths, (self.primary[:4], self.alternate))
        self.assertEqual(set(cast.cells), set(self.primary[:4]) | set(self.alternate))
        self.update([stag], allies, cast.impact_at - .01)
        self.assertEqual([ally.hp for ally in allies], [100] * 4)
        for _ in range(2):
            self.update([stag], allies, cast.impact_at)
        self.assertEqual([ally.hp for ally in allies], [84, 84, 84, 100])
        self.assertEqual((tuple(stag.pos), stag.routeIndex, stag.reachedGoal), ((3, 0), 4, False))

    def test_antler_cannot_skip_the_same_defender_on_a_second_charge(self):
        stag = self.boss(FOREST_ANTLER_BOSS)
        guard = self.fighter(1, 0)
        guard.canStop = 1
        self.update([stag], [guard], 0)
        self.update([stag], [guard], 2.6)
        usual = self.find("antler-charge", 2.6)
        self.assertEqual(usual.target, (1, 0))
        self.update([stag], [guard], usual.impact_at)
        self.assertEqual(stag.routeIndex, 2)
        update_monsters([stag], [guard], usual.ends_at)
        self.assertIs(stag.blockedBy, guard)
        stag.hp = 50
        self.update([stag], [guard], usual.ends_at)
        self.assertEqual(tuple(self.patterns.visuals(usual.ends_at)), ())
        self.update([stag], [guard], usual.ends_at + 1)
        phase = self.find("antler-charge", usual.ends_at + 1)
        self.assertEqual(phase.target, (1, 0))
        self.assertEqual(len(phase.paths), 2)

    def test_spore_cloud_slows_only_targets_on_two_locked_patches(self):
        shell = self.boss(FOREST_CARAPACE_BOSS)
        inside = self.fighter(1, 0)
        self.update([shell], [inside], 0)
        self.update([shell], [inside], 2.6)
        event = self.find("spore-cloud", 2.6)
        first, second = event.affected_groups
        self.assertTrue(set(first).isdisjoint(second))
        self.assertEqual(set(event.cells), set(first) | set(second))
        self.assertAlmostEqual(event.ends_at - event.impact_at, 6)
        outside = self.fighter(*min(self.tiles.difference(event.cells)))
        calls = []

        def record_slow(ally, now, duration, multiplier):
            calls.append((ally, now, duration, multiplier))

        with patch.object(Player, "apply_attack_slow", record_slow, create=True):
            self.update([shell], [inside, outside], event.impact_at - .01)
            self.assertEqual(calls, [])
            self.update([shell], [inside, outside], event.impact_at)
            self.assertEqual(calls, [(inside, event.impact_at, .12, .7)])
            calls.clear()
            inside.pos[:] = outside.pos
            self.update([shell], [inside, outside], event.impact_at + .3)
            self.update([shell], [inside, outside], event.ends_at)
            self.assertEqual(calls, [])
        self.assertEqual(tuple(self.patterns.visuals(event.ends_at)), ())

    def test_spore_changes_real_attack_cycles_for_six_seconds(self):
        shell = self.boss(FOREST_CARAPACE_BOSS)
        inside = self.fighter(1, 0)
        self.update([shell], [inside], 0)
        self.update([shell], [inside], 2.6)
        event = self.find("spore-cloud", 2.6)
        outside = self.fighter(*min(self.tiles.difference(event.cells)))
        for fighter in (inside, outside):
            fighter.sync_animation_time(event.impact_at)
            fighter.state = "attack"
        for step in range(60):
            self.update([shell], [inside, outside], event.impact_at + step / 10)
        self.assertAlmostEqual(inside.attack_cycles(event.ends_at), 4.2)
        self.assertAlmostEqual(outside.attack_cycles(event.ends_at), 6)
        self.update([shell], [inside, outside], event.ends_at)
        self.assertAlmostEqual(inside.attack_cycles(event.ends_at + .8), 5)
        self.assertAlmostEqual(outside.attack_cycles(event.ends_at + .8), 6.8)


if __name__ == "__main__":
    unittest.main()
