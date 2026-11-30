import sys
import unittest
from math import ceil
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game/code"))

from boss_patterns import CaveBossPatterns
from character import Player
from monster import Monster, update_monsters


def fighter(x, y, hp=100):
    return Player(profile="1-guardian", attackSpeed=1, damage=10, hp=hp, cost=1, canStop=1,
                  deployed=True, pos=[x, y])


def boss(profile, *, airborne=False):
    unit = Monster(profile=profile, attackSpeed=1, damage=10, hp=100, airborne=airborne,
                   lethal_attacks=False)
    route = [(x, 0) for x in range(6)]
    unit.assign_route(route[0], route[-1], route, 0)
    return unit


class CaveBossPatternTests(unittest.TestCase):
    def setUp(self):
        self.patterns = CaveBossPatterns()
        self.tiles = {(x, y) for x in range(6) for y in (-1, 0, 1)}

    def update(self, unit, allies, now):
        self.patterns.update([unit], allies, now, damage_tiles=self.tiles,
                             ground_tiles={(x, 0) for x in range(6)})

    def begin(self, unit, allies):
        self.update(unit, allies, 0)
        self.update(unit, allies, 2.99)
        self.assertIsNone(self.patterns.active(unit, 2.99))
        self.update(unit, allies, 3)
        event = self.patterns.active(unit, 3)
        self.assertIsNotNone(event)
        return event

    def test_drill_has_exact_two_tile_strike_and_four_second_exposure(self):
        unit = boss("cave-drill-boss")
        front, second, outside = fighter(1, 0), fighter(2, 0), fighter(3, 0)
        event = self.begin(unit, [front, second, outside])
        self.assertEqual(event.cells, ((1, 0), (2, 0)))
        self.assertTrue(unit.is_stunned(event.impact_at))
        self.update(unit, [front, second, outside], event.impact_at - .01)
        self.assertEqual([ally.hp for ally in (front, second, outside)], [100, 100, 100])

        self.update(unit, [front, second, outside], event.impact_at)
        self.update(unit, [front, second, outside], event.impact_at)
        self.assertEqual([ally.hp for ally in (front, second, outside)], [85, 85, 100])
        self.assertEqual(self.patterns.damage_multiplier(unit, outside.pos, event.impact_at), 1.45)
        self.assertAlmostEqual(event.ends_at - event.impact_at, 4)
        self.assertEqual(self.patterns.damage_multiplier(unit, outside.pos, event.ends_at), 1)

    def test_bat_lands_on_the_warned_route_tile_and_releases_block_at_takeoff(self):
        unit = boss("cave-stalactite-bat-boss", airborne=True)
        hit, avoid = fighter(1, 0), fighter(2, 0)
        event = self.begin(unit, [hit, avoid])
        self.assertEqual(event.target, (1, 0))
        self.assertTrue(unit.airborne)
        self.update(unit, [hit, avoid], event.impact_at)
        self.assertEqual((tuple(unit.pos), unit.routeIndex, unit.airborne), ((1, 0), 2, False))
        self.assertEqual((hit.hp, avoid.hp), (86, 100))
        unit.blockedBy = hit
        self.update(unit, [hit, avoid], event.ends_at)
        self.assertTrue(unit.airborne)
        self.assertIsNone(unit.blockedBy)

    def test_lamp_targets_a_locked_cross_and_late_update_is_nonlethal_and_once_only(self):
        unit = boss("cave-lamplighter-boss")
        marked, avoid, adjacent = fighter(1, 0, hp=6), fighter(2, 1), fighter(2, 0)
        event = self.begin(unit, [marked, avoid, adjacent])
        self.assertEqual(event.target, (1, 0))
        self.assertIn((2, 0), event.cells)
        marked.pos[:] = (4, 0)
        new_occupant = fighter(1, 0, hp=6)
        self.update(unit, [marked, avoid, adjacent, new_occupant], event.ends_at + 1)
        self.update(unit, [marked, avoid, adjacent, new_occupant], event.ends_at + 1)
        self.assertEqual((marked.hp, avoid.hp, adjacent.hp, new_occupant.hp), (6, 100, 86, 1))

    def test_lethal_cast_removes_a_wounded_unit_but_withdrawal_avoids_the_hit(self):
        unit = boss("cave-lamplighter-boss")
        unit.lethal_attacks = True
        marked, adjacent = fighter(1, 0, hp=6), fighter(2, 0, hp=6)
        event = self.begin(unit, [marked, adjacent])
        self.assertGreaterEqual(event.impact_at - event.started_at, 2)
        marked.deployed = False
        self.update(unit, [marked, adjacent], event.impact_at)
        self.assertEqual((marked.hp, adjacent.hp), (6, 0))
        self.assertFalse(adjacent.deployed)

    def test_defeat_before_impact_cancels_warning_and_damage(self):
        unit = boss("cave-lamplighter-boss")
        ally = fighter(1, 0)
        event = self.begin(unit, [ally])
        self.assertEqual(tuple(self.patterns.visuals(event.started_at)), (event,))
        unit.hp = 0
        self.update(unit, [ally], event.impact_at)
        self.assertEqual(ally.hp, 100)
        self.assertEqual(tuple(self.patterns.visuals(event.impact_at)), ())

    def test_centipede_armor_follows_the_boss_facing(self):
        unit = boss("cave-centipede-boss")
        self.assertEqual(self.patterns.damage_multiplier(unit, (2, 0), 0), .55)
        self.assertEqual(self.patterns.damage_multiplier(unit, (-2, 0), 0), 1)
        self.assertEqual(self.patterns.damage_multiplier(unit, (0, 2), 0), 1)
        unit.direction = "left"
        self.assertEqual(self.patterns.damage_multiplier(unit, (-2, 0), 0), .55)
        self.assertEqual(self.patterns.damage_multiplier(unit, (2, 0), 0), 1)

    def test_half_health_starts_each_pattern_once_with_its_own_footprint(self):
        for profile, kind, expected in (
            ("cave-drill-boss", "drill", (3, 1)),
            ("cave-stalactite-bat-boss", "bat", (2, 0)),
            ("cave-centipede-boss", "centipede-sweep", (1, 1)),
            ("cave-lamplighter-boss", "lamp", (2, 0)),
        ):
            with self.subTest(profile=profile):
                self.patterns.clear()
                unit = boss(profile, airborne=kind == "bat")
                self.update(unit, [], 0)
                unit.hp = 50
                unit.half_health_started_at = 1.0
                unit.half_health_invulnerable_until = 2.2
                self.update(unit, [], 1.0)
                event = self.patterns.active(unit, 1.0)
                self.assertEqual(event.kind, kind)
                self.assertIn(expected, event.cells)
                self.assertEqual(unit.half_health_invulnerable_until, event.impact_at)
                victim = fighter(*expected)
                self.update(unit, [victim], event.impact_at)
                self.assertLess(victim.hp, 100)
                self.update(unit, [], event.ends_at)
                self.update(unit, [], event.ends_at + .05)
                self.assertIsNone(self.patterns.active(unit, event.ends_at + .05))

    def test_half_health_restarts_grounded_bat_dive_and_hits_only_once(self):
        unit, blocker = boss("cave-stalactite-bat-boss", airborne=True), fighter(1, 0)
        previous = self.begin(unit, [blocker])
        self.update(unit, [blocker], previous.impact_at)
        unit.blockedBy = blocker
        self.assertFalse(unit.airborne)

        now = previous.impact_at + .1
        unit.hp = 50
        unit.half_health_started_at = now
        unit.half_health_invulnerable_until = now + 1.2
        self.assertIsNone(self.patterns.active(unit, now))
        self.update(unit, [blocker], now)
        event = self.patterns.active(unit, now)
        self.assertIsNot(event, previous)
        self.assertTrue(unit.airborne)
        self.assertIsNone(unit.blockedBy)
        self.update(unit, [blocker], event.impact_at)
        self.update(unit, [blocker], event.impact_at)
        self.assertEqual(blocker.hp, 72)

    def test_guard_flash_is_a_short_visual_event_separate_from_attacks(self):
        unit = boss("cave-centipede-boss")
        self.patterns.note_guard(unit, (2, 0), 1.0)
        self.patterns.note_guard(unit, (3, 0), 1.05)
        event, = self.patterns.visuals(1.05)
        self.assertEqual((event.kind, event.cells, event.origin, event.target),
                         ("centipede-guard", (), (0, 0), (2, 0)))
        self.assertIsNone(self.patterns.active(unit, 1.05))
        self.assertEqual(tuple(self.patterns.visuals(1.3)), ())
        self.patterns.note_guard(unit, (3, 0), 1.31)
        event, = self.patterns.visuals(1.31)
        self.assertEqual(event.target, (3, 0))
        self.patterns.clear()
        self.assertEqual(tuple(self.patterns.visuals(1.32)), ())

    def test_real_time_drill_keeps_its_warned_origin_and_retains_its_blocker(self):
        for x in (1, 3):
            with self.subTest(blocked=x == 1):
                self.patterns.clear()
                unit, ally = boss("cave-drill-boss"), fighter(x, 0)
                blockers = [ally] if x == 1 else []
                for tick in range(61):
                    now = tick / 20
                    self.update(unit, [ally], now)
                    update_monsters([unit], [ally], now, blockers=blockers)
                event = self.patterns.active(unit, now)
                self.assertIsNotNone(event)
                self.assertEqual(tuple(unit.pos), event.origin)
                self.assertIs(unit.blockedBy, ally if blockers else None)

                for tick in range(61, ceil(event.impact_at * 20)):
                    now = tick / 20
                    self.update(unit, [ally], now)
                    update_monsters([unit], [ally], now, blockers=blockers)
                    self.assertEqual(tuple(unit.pos), event.origin)
                previous_hp = ally.hp
                for now in (event.impact_at, event.impact_at + .05, event.ends_at - .05):
                    self.update(unit, [ally], now)
                    update_monsters([unit], [ally], now, blockers=blockers)
                    self.assertEqual(tuple(unit.pos), event.origin)
                    self.assertEqual(ally.hp, previous_hp - 15)
                    self.assertIs(unit.blockedBy, ally if blockers else None)

    def test_real_time_bat_can_be_blocked_when_grounded_and_resumes_same_route(self):
        unit, blocker = boss("cave-stalactite-bat-boss", airborne=True), fighter(1, 0)
        for tick in range(61):
            now = tick / 20
            self.update(unit, [blocker], now)
            update_monsters([unit], [blocker], now, blockers=[blocker])
        event = self.patterns.active(unit, now)
        self.assertEqual(tuple(unit.pos), event.origin)
        blocker.pos[:] = event.target
        takeoff_tick = ceil(event.ends_at * 20)
        for tick in range(61, takeoff_tick):
            now = tick / 20
            self.update(unit, [blocker], now)
            update_monsters([unit], [blocker], now, blockers=[blocker])
        self.assertFalse(unit.airborne)
        self.assertIs(unit.blockedBy, blocker)
        self.assertEqual((tuple(unit.pos), unit.routeIndex), (event.target, event.landing_index + 1))

        for tick in range(takeoff_tick, takeoff_tick + 10):
            now = tick / 20
            self.update(unit, [blocker], now)
            update_monsters([unit], [blocker], now, blockers=[blocker])
        self.assertTrue(unit.airborne)
        self.assertIsNone(unit.blockedBy)
        self.assertGreater(unit.pos[0], event.target[0])
        self.assertEqual(unit.routeIndex, event.landing_index + 1)
