import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game/code"))

from boss_phases import CASTLE_OVERLORD, BossPhases
from castle_boss_patterns import FIREBALL, POISON, SEAL, SEAL_BREAK, CastleBossPatterns
from character import Player
from monster import Monster, update_monsters
from player_combat import PlayerCombat


def ally(x, y, *, profile="1-guardian"):
    return Player(profile=profile, attackSpeed=1.0, hp=100, damage=10, cost=1, canStop=1,
                  deployed=True, pos=[x, y])


def overlord():
    monster = Monster(profile=CASTLE_OVERLORD, hp=268, attackSpeed=.78, damage=7, hit_armor=12)
    route = [(x, 0) for x in range(8)]
    monster.assign_route(route[0], route[-1], route, 0.0)
    return monster


class CastleBossPatternTests(unittest.TestCase):
    def setUp(self):
        self.patterns = CastleBossPatterns()
        self.combat = PlayerCombat(boss_phases=BossPhases(), castle_patterns=self.patterns,
                                   half_health_profiles=(CASTLE_OVERLORD,))
        self.boss = overlord()
        self.tiles = {(x, y) for x in range(8) for y in range(-2, 3)}

    def update(self, roster, now):
        self.patterns.update([self.boss], roster, now, damage_tiles=self.tiles,
                             ground_tiles={(x, 0) for x in range(8)})

    def event(self, now, kind):
        event = self.patterns.active(self.boss, now)
        self.assertIsNotNone(event)
        self.assertEqual(event.kind, kind)
        return event

    def hit(self, member, damage, now, *, direct=True):
        self.combat._hit(self.boss, damage, member.profile, member.direction, now,
                         source_pos=member.pos, source=member if direct else None)

    def test_poison_uses_hp_damage_not_raw_damage_and_locks_deployment_cells(self):
        closest = ally(1, 0)
        contributor = ally(4, 0)
        adjacent = ally(4, 1)
        roster = [closest, contributor, adjacent]
        self.update(roster, 0)
        self.hit(closest, 80, .1)  # An armor hit does not count toward the damage ranking.
        self.boss.hit_armor = 0
        self.hit(contributor, 11, .2, direct=False)
        self.update(roster, 3.39)
        self.assertIsNone(self.patterns.active(self.boss, 3.39))
        self.update(roster, 3.4)
        event = self.event(3.4, POISON)
        self.assertEqual(event.target, (4, 0))
        self.assertEqual(set(event.cells), {(4, 0), (5, 0), (3, 0), (4, -1), (4, 1)})

        contributor.pos[:] = [7, 0]
        self.update(roster, event.impact_at - .01)
        self.assertEqual(adjacent.hp, 100)
        self.update(roster, event.impact_at)
        self.update(roster, event.impact_at)
        self.assertEqual((closest.hp, contributor.hp, adjacent.hp), (100, 100, 97))
        self.update(roster, event.ends_at + .4)
        self.assertEqual((closest.hp, contributor.hp, adjacent.hp), (100, 100, 88))
        self.assertIsNone(self.patterns.active(self.boss, event.ends_at + .4))

    def test_two_fireball_volleys_use_their_visual_path_and_stop_at_first_occupant(self):
        front, back, outside = ally(2, 0), ally(4, 0), ally(3, 2)
        roster = [front, back, outside]
        self.update(roster, 0)
        self.update(roster, 3.4)
        poison = self.event(3.4, POISON)
        self.update(roster, poison.ends_at)
        now = poison.ends_at + 3.15
        self.update(roster, now)
        event = self.event(now, FIREBALL)
        self.assertEqual(len(event.fireballs), 6)
        self.assertEqual(len({shot.starts_at for shot in event.fireballs}), 2)
        self.assertTrue(all(shot.path[0] == event.origin for shot in event.fireballs))
        center = [shot for shot in event.fireballs if shot.path[1][1] == 0]
        self.assertEqual(len(center), 2)
        self.assertEqual(center[0].position(event.impact_at), event.origin)
        collision = center[0].arrivals[center[0].path.index((2, 0))]
        self.assertAlmostEqual(center[0].position(collision - .01)[0], 1.95)

        hp = front.hp
        self.update(roster, collision - .01)
        self.assertEqual(front.hp, hp)
        self.update(roster, event.ends_at)
        self.assertEqual([shot.hit_cell for shot in center], [(2, 0), (2, 0)])
        self.assertEqual((front.hp, back.hp, outside.hp), (hp - 14, 100, 100))
        self.assertIsNone(center[0].position(collision))

    def test_poison_tracks_a_projectile_caster_across_redeployment(self):
        caster = ally(4, 0, profile="2-archer")
        substitute = ally(4, 0, profile=caster.profile)
        self.update([caster], 0)
        self.boss.hit_armor = 0
        self.combat._launch_to(caster, self.boss, 20, 9)
        caster.pos[:] = [6, 0]
        self.update([caster, substitute], 1)
        self.combat._advance_projectiles([self.boss], 1, 1)
        self.update([caster, substitute], 3.4)
        self.assertEqual(self.event(3.4, POISON).target, (6, 0))

    def test_six_hits_interrupt_seal_spend_armor_and_open_damage_window(self):
        front = ally(2, 0)
        self.boss.hp = self.boss.maxHp // 2
        self.update([front], 0)
        event = self.event(0, SEAL)
        self.assertEqual(event.hits_left, 6)
        self.assertEqual(event.impact_at, 3.8)
        for index in range(5):
            self.hit(front, 10, .15 * (index + 1))
        self.assertEqual(event.hits_left, 1)
        self.hit(front, 0, .8)
        self.assertEqual(event.hits_left, 1)
        self.hit(front, 10, .9)
        self.assertEqual(self.boss.hit_armor, 0)
        broken = self.event(.91, SEAL_BREAK)
        self.assertEqual(broken.hits_left, 0)
        self.assertTrue(self.boss.is_stunned(.91))
        self.assertFalse(self.boss.is_stunned(broken.ends_at))
        self.assertEqual(self.patterns.before_damage(self.boss, 10, 1.5), 15)
        self.assertEqual(self.patterns.before_damage(self.boss, 10, 5.5), 10)
        # An overlapping ordinary armor-break bonus does not double the multiplier.
        legacy_phases = BossPhases()
        legacy_phases.after_damage(self.boss, self.boss.hp, 1, 1)
        combat = PlayerCombat(boss_phases=legacy_phases, castle_patterns=self.patterns)
        previous_hp = self.boss.hp
        combat._hit(self.boss, 10, front.profile, front.direction, 1.5, source=front)
        self.assertEqual(previous_hp - self.boss.hp, 15)
        self.update([front], event.impact_at + .01)
        self.assertEqual(front.hp, 100)

    def test_seal_timeout_has_no_late_interrupt_and_only_strikes_warned_tiles(self):
        front, side, outside = ally(1, 0), ally(3, 1), ally(4, 0)
        roster = [front, side, outside]
        self.boss.hp = self.boss.maxHp // 2
        self.update(roster, 0)
        event = self.event(0, SEAL)
        self.assertIn((3, 1), event.cells)
        self.assertNotIn((4, 0), event.cells)
        for index in range(5):
            self.hit(front, 10, .2 * (index + 1))
        self.hit(front, 10, event.impact_at)
        self.assertEqual(event.hits_left, 1)
        self.update(roster, event.impact_at)
        self.update(roster, event.impact_at)
        self.assertEqual((front.hp, side.hp, outside.hp), (85, 85, 100))

    def test_half_health_replaces_pending_poison_and_allows_six_hits_after_immunity(self):
        front = ally(1, 0)
        roster = [front]
        self.update(roster, 0)
        self.update(roster, 3.4)
        poison = self.event(3.4, POISON)
        self.boss.hit_armor = 0
        self.hit(front, self.boss.maxHp, 3.5)
        self.assertEqual((self.boss.hp, self.boss.hit_armor), (self.boss.maxHp // 2, self.boss.max_hit_armor))
        immunity = self.boss.half_health_invulnerable_until - 3.5
        self.update(roster, 3.55)
        seal = self.event(3.55, SEAL)
        self.assertIsNot(seal, poison)
        self.assertAlmostEqual(seal.impact_at - seal.started_at, 3.8)
        self.assertAlmostEqual(self.boss.half_health_invulnerable_until - seal.started_at, immunity)
        self.hit(front, 10, 3.6)
        self.assertEqual(seal.hits_left, 6)
        self.assertEqual(self.boss.hit_armor, self.boss.max_hit_armor)
        for index in range(6):
            now = self.boss.half_health_invulnerable_until + .05 + index * .4
            self.assertLess(now, seal.impact_at)
            self.update(roster, now)
            self.hit(front, 10, now)
        self.event(now, SEAL_BREAK)
        self.update(roster, poison.ends_at)
        self.assertEqual(front.hp, 100)

    def test_half_health_seal_warns_an_available_tile_without_allies(self):
        self.boss.hp = self.boss.maxHp // 2
        self.patterns.update([self.boss], [], 0, damage_tiles={(7, 2)}, ground_tiles={(0, 0)})
        self.assertEqual(self.event(0, SEAL).cells, ((7, 2),))

    def test_active_seal_holds_boss_through_a_late_movement_tick(self):
        front = ally(2, 0)
        self.boss.hp = self.boss.maxHp // 2
        self.update([front], 0)
        event = self.event(0, SEAL)
        self.update([front], 1.25)
        update_monsters([self.boss], [front], 1.25)
        self.assertEqual(tuple(self.boss.pos), event.origin)

    def test_defeat_and_battle_reset_clear_visuals_and_pending_damage(self):
        front = ally(2, 0)
        self.update([front], 0)
        self.update([front], 3.4)
        event = self.event(3.4, POISON)
        self.boss.hp = 0
        self.update([front], event.impact_at)
        self.assertEqual(front.hp, 100)
        self.assertEqual(tuple(self.patterns.visuals(event.impact_at)), ())
        self.combat.clear()
        self.assertEqual(tuple(self.patterns.visuals(0)), ())


if __name__ == "__main__":
    unittest.main()
