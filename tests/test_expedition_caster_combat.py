import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game/code"))

from castle_boss_patterns import CastleFireball
from character import Player
from monster import Monster, update_monsters
from player_combat import PlayerCombat


def mage(profile, **overrides):
    settings = dict(attackSpeed=0, damage=20, hp=100, cost=10, mp=100, deployed=True,
                    champion_copies=2, profile=profile, direction="right")
    return Player(**(settings | overrides))


def enemy(x, y=0, **overrides):
    settings = dict(attackSpeed=0, damage=10, hp=200, profile="goblin", pos=[x, y])
    return Monster(**(settings | overrides))


class ExpeditionCasterTests(unittest.TestCase):
    def setUp(self):
        self.combat = PlayerCombat(boss_profiles={"boss"})

    def test_oracle_hits_all_targets_in_expanded_cells_together(self):
        caster = mage("26-oracle-mage")
        targets = [enemy(1, 1), enemy(3, 0, airborne=True), enemy(3, -1), enemy(4, 0)]
        self.assertNotIn((3, -1), caster.attack_cells())
        self.assertTrue(self.combat.use_character_skill(caster, 2, [caster], targets, 0))
        self.combat.update([caster], targets, .29)
        self.assertEqual([target.hp for target in targets], [200] * 4)
        self.combat.update([caster], targets, .30)
        self.assertEqual([target.hp for target in targets], [184, 184, 184, 200])
        self.assertTrue(all(effect.started_at == .30 for effect in self.combat.effects if effect.kind == "oracle-hit"))
        self.assertIn((3, -1), self.combat.impact_areas[-1].cells)
        self.combat.update([caster], targets, 3)
        self.assertEqual([target.hp for target in targets], [136, 136, 136, 200])

    def test_cinder_uses_facing_ground_cells_and_ignores_aerial_targets(self):
        caster = mage("27-cinder-mage", direction="up")
        ground = {(0, 1), (0, 3), (0, 4)}
        targets = [enemy(0, 4), enemy(0, 1, airborne=True), enemy(0, 2), enemy(1, 2), enemy(0, -1)]
        self.assertFalse(self.combat.use_character_skill(caster, 2, [caster], targets[1:], 0, ground_cells=ground))
        self.assertTrue(self.combat.use_character_skill(caster, 2, [caster], targets, 0, ground_cells=ground))
        self.combat.update([caster], targets, .30)
        self.assertEqual(self.combat.impact_areas[-1].cells, ground)
        self.combat.update([caster], targets, 4.31)
        self.assertEqual([target.hp for target in targets], [104, 200, 200, 200, 200])

    def test_tempest_chains_to_real_next_enemy_beyond_cast_range(self):
        caster = mage("28-tempest-mage")
        anchor = enemy(3, 0, hp=220)
        second, third, isolated = enemy(4.4, airborne=True), enemy(5.8), enemy(7.4)
        targets = [anchor, second, third, isolated]
        self.assertTrue(self.combat.use_character_skill(caster, 2, [caster], targets, 0))
        self.combat.update([caster], targets, .3)
        self.assertEqual([target.hp for target in targets], [204, 184, 184, 200])
        edges = [(effect.kind, effect.source_pos, effect.pos) for effect in self.combat.effects if effect.damage]
        self.assertEqual(edges, [("tempest-hit", (0, 0), (3, 0)), ("tempest-bounce", (3, 0), (4.4, 0)),
                                 ("tempest-bounce", (4.4, 0), (5.8, 0))])
        self.assertEqual([effect.source_monster for effect in self.combat.effects if effect.damage],
                         [None, anchor, second])
        self.assertEqual(self.combat.impact_areas[-1].center, (3, 0))

    def test_beacon_flies_across_board_and_tracks_the_living_target(self):
        caster = mage("29-beacon-mage")
        far = enemy(-9, 4, airborne=True)
        self.assertTrue(self.combat.use_character_skill(caster, 2, [caster], [far], 0))
        self.combat.update([caster], [far], .30)
        shot, = self.combat.projectiles
        self.assertEqual((shot.kind, shot.pos, far.hp), ("beacon-hit", (0, 0), 200))
        self.combat.update([caster], [far], .5)
        self.assertNotEqual(shot.pos, (0, 0))
        self.assertEqual(far.hp, 200)
        far.pos[0] = -10
        self.combat.update([caster], [far], 1.3)
        self.assertEqual(far.hp, 184)

    def test_elegy_slows_and_erases_actual_enemy_shot_but_allows_melee(self):
        caster = mage("30-elegy-mage")
        enemies = [enemy(1, hp=400, attackSpeed=1, projectile_speed=2, direction="left")]
        ranged = enemies[0]
        self.assertTrue(self.combat.use_character_skill(caster, 2, [caster], enemies, 0))
        self.assertTrue(ranged.try_attack([caster], now=.5))
        update_monsters(enemies, [caster], 1, blockers=(), launch_projectile=self.combat.launch_hostile)
        self.combat.update([caster], enemies, 1)
        shot, = self.combat.hostile_projectiles
        self.combat.update([caster], enemies, 1.5)
        self.assertAlmostEqual(shot.pos[0], .92)
        enemy(1).hit_player(caster, [caster], 2)
        self.assertEqual(caster.hp, 90)
        self.combat.update([caster], enemies, 4.31)
        self.assertEqual(caster.hp, 90)
        self.assertFalse(self.combat.hostile_projectiles)
        self.assertTrue(any(effect.kind == "elegy-dispel" for effect in self.combat.effects))
        self.combat.launch_hostile(ranged, caster, 5)
        self.combat.update([caster], enemies, 5.6)
        self.assertEqual(caster.hp, 80)

    def test_elegy_limits_hits_and_leaves_unrelated_projectiles_at_full_speed(self):
        caster = mage("30-elegy-mage")
        ally = mage("0-swordsman", pos=[-4, 1])
        source = enemy(-5, 1, projectile_speed=4)
        targets = [enemy(1) for _ in range(6)]
        self.assertTrue(self.combat.use_character_skill(caster, 2, [caster, ally], targets, 0))
        self.combat.launch_hostile(source, ally, 1)
        self.combat.update([caster, ally], targets, 1.4)
        self.assertEqual(ally.hp, 90)
        self.assertEqual([target.hp for target in targets], [166] * 4 + [200, 200])

    def test_elegy_shows_one_field_between_pulses_and_removes_it_on_retreat(self):
        caster = mage("30-elegy-mage")
        self.assertTrue(self.combat.use_character_skill(caster, 2, [caster], [], 0))
        ward, = self.combat.impact_areas
        self.assertEqual((ward.skill_id, ward.started_at, ward.duration, ward.owner),
                         ("elegy-ward", .3, 4, caster))
        self.assertIn(tuple(caster.pos), ward.cells)
        for time in (.3, .9, 3.5, 4.29):
            self.combat.update([caster], [], time)
            self.assertEqual(self.combat.impact_areas, [ward])
        self.combat.forget_character_skills(caster)
        self.assertEqual(self.combat.impact_areas, [])

    def test_elegy_intercepts_castle_fireball_without_stunning_its_source(self):
        caster = mage("30-elegy-mage")
        boss = enemy(3, profile="boss")
        self.assertTrue(self.combat.use_character_skill(caster, 2, [caster], [boss], 0))
        shot = CastleFireball.launch((3, 0), [(2, 0), (1, 0), (0, 0)], 1)
        shot.resolve(boss, [caster], 1.5, advance_hostile=self.combat.advance_hostile)
        self.assertAlmostEqual(shot.position(1.5)[0], 2.8)
        shot.resolve(boss, [caster], 4.31, advance_hostile=self.combat.advance_hostile)
        self.assertIsNone(shot.position(4.31))
        self.assertIsNone(shot.hit_cell)
        self.assertEqual(caster.hp, 100)
        self.assertFalse(boss.is_stunned(4.31))


if __name__ == "__main__":
    unittest.main()
