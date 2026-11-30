import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game/code"))

from character import campaign_player
from monster import Monster, update_monsters
from player_combat import PlayerCombat
from sniper_combat import barrage_center


def enemy(x, y, hp=500, *, flying=False):
    return Monster(profile="dummy", hp=hp, damage=10, attackSpeed=1, pos=[x, y], airborne=flying)


class SniperCombatTests(unittest.TestCase):
    def setUp(self):
        self.combat = PlayerCombat()

    def unit(self, profile):
        player = campaign_player(profile)
        player.deployed = True
        player.champion_copies = 2
        player.reset_animation(0)
        player.mp = player.maxMp
        # Isolate the authored skill from ordinary automatic attacks.
        player.attackSpeed = 0
        return player

    def test_stored_pinecone_shots_only_damage_enemies_inside_drawn_fan(self):
        unit = self.unit("45-pinecone")
        inside, outside = enemy(-1, -2), enemy(1, 1)
        for shot in range(3):
            self.assertTrue(self.combat.use_character_skill(unit, 1, [unit], [inside, outside], shot / 10))
        self.assertFalse(self.combat.use_character_skill(unit, 1, [unit], [inside, outside], .4))
        self.assertEqual(unit.mp, 0)
        self.assertEqual(outside.hp, 500)
        self.assertLess(inside.hp, 450)
        self.assertEqual(self.combat.impact_areas[0].cells, unit.attack_cells())

    def test_april_camouflage_and_quick_redeployment(self):
        april = self.unit("46-april")
        foe = enemy(0, 0)
        self.assertFalse(foe.try_attack([april], now=1))
        self.assertTrue(foe.try_attack([april], now=5.1))
        self.assertTrue(self.combat.use_character_skill(april, 2, [april], [foe], 5.2))
        foe.update(6.1)
        self.assertEqual(april.hp, april.maxHp)
        april.deployed = False
        april.reset_animation(7)
        april.deployed = True
        april.reset_animation(12)
        self.assertTrue(april.camouflaged(16.9))
        self.assertFalse(april.camouflaged(17.1))
        self.assertLess(april.redeployDelay, 6)

    def test_typewriter_covers_separate_lane_and_combines_three_shots(self):
        unit = self.unit("47-pozemka")
        targets = [enemy(0, -2), enemy(4, -2)]
        valid = {(4, 0)}
        self.assertFalse(self.combat.use_character_skill(unit, 1, [unit], targets, 0,
                                                         ground_cells=valid, target_cell=(3, 0)))
        self.assertTrue(self.combat.use_character_skill(unit, 1, [unit], targets, 0,
                                                        ground_cells=valid, target_cell=(4, 0)))
        self.combat.update([unit], targets, .4)
        bolts = self.combat.projectiles
        self.assertEqual((bolts[0].source_pos, bolts[0].target), ((4, 0), targets[1]))
        self.assertTrue(self.combat.use_character_skill(unit, 2, [unit], targets, .41))
        for i in range(1, 21):
            self.combat.update([unit], targets, .41 + .04 * i)
        self.assertLess(targets[0].hp, 500)
        self.assertLess(targets[1].hp, targets[0].hp)
        self.assertEqual(500 - targets[0].hp, 3 * round(unit.damage * .92))
        self.combat.forget_character_skills(unit)
        self.assertFalse(self.combat.devices.items)

    def test_barrage_arrives_at_aimed_tile_and_can_stop_for_free(self):
        unit = self.unit("48-fiammetta")
        unit.direction = "left"
        center = barrage_center(unit.pos, unit.direction)
        direct, edge, miss = enemy(*center), enemy(-3, 1), enemy(-3, 2)
        group = [direct, edge, miss]
        self.assertFalse(self.combat.use_character_skill(unit, 2, [unit], group, 0, ground_cells={(0, 0)}))
        self.assertTrue(self.combat.use_character_skill(unit, 2, [unit], group, 0, ground_cells={center}))
        self.combat.update([unit], group, .2)
        self.assertEqual(self.combat.snipers.salvos[0].aim, center)
        self.combat.update([unit], group, .59)
        self.assertEqual(direct.hp, 500)
        self.combat.update([unit], group, .61)
        self.assertLess(direct.hp, edge.hp)
        self.assertLess(edge.hp, miss.hp)
        self.assertEqual(miss.hp, 500)
        unit.mp = 0
        self.assertTrue(self.combat.use_character_skill(unit, 2, [unit], group, .62))
        self.assertFalse(self.combat.snipers.barraging(unit))
        self.combat.update([unit], group, 9)
        self.assertFalse(self.combat.snipers.salvos)

    def test_crescents_hit_at_actual_blade_positions_and_return(self):
        unit = self.unit("49-precis")
        self.assertTrue(self.combat.use_character_skill(unit, 2, [unit], [], 0))
        at = 1.2
        tip = self.combat.snipers.blades(unit, at)[0]
        on_tip, between, outside = enemy(*tip), enemy(0, 0), enemy(3.4, 0)
        self.combat.update([unit], [on_tip, between, outside], 0)
        self.assertEqual(on_tip.hp, 500)
        self.combat.update([unit], [on_tip, between, outside], at)
        self.assertLess(on_tip.hp, 500)
        self.assertEqual([between.hp, outside.hp], [500, 500])
        self.assertAlmostEqual(sum(v * v for v in self.combat.snipers.blades(unit, 2.4)[0]), .96 ** 2)

    def test_walls_block_and_only_fire_on_blocked_ground_enemies(self):
        unit = self.unit("50-rosmontis")
        ground = {(0, -2), (-1, -1)}
        ground_foe, flyer, loose = enemy(0, -2), enemy(0, -2, flying=True), enemy(1, -1)
        group = [ground_foe, flyer, loose]
        ground_foe.assign_route((0, -2), (0, -1), [(0, -2), (0, -1)], now=0)
        self.assertTrue(self.combat.use_character_skill(unit, 2, [unit], group, 0, ground_cells=ground))
        walls = self.combat.devices.blockers()
        self.assertEqual(len(walls), 2)
        self.assertTrue(all(wall.canStop == 2 for wall in walls))
        update_monsters(group, [unit, *walls], .5, blockers=walls)
        self.assertIn(ground_foe.blockedBy, walls)
        self.combat.update([unit], group, .55)
        self.combat.update([unit], group, .9)
        self.assertLess(ground_foe.hp, 500)
        self.assertEqual([flyer.hp, loose.hp], [500, 500])
        self.combat.update([unit], group, 10)
        self.assertFalse(self.combat.devices.blockers())

    def test_mark_tracks_after_range_exit_and_splits_only_on_landing(self):
        unit = self.unit("51-typhon")
        marked, near, distant = enemy(0, -2, 1000), enemy(0, -2), enemy(2, 0)
        group = [marked, near, distant]
        self.assertTrue(self.combat.use_character_skill(unit, 2, [unit], group, 0))
        marked.pos[:] = [5, 5]
        near.pos[:] = [5.1, 5]
        self.combat.update([unit], group, .2)
        self.assertIs(self.combat.snipers.marked(unit), marked)
        self.assertEqual(len(self.combat.snipers.salvos), 3)
        marked.pos[:] = [6, 5]
        self.assertEqual(self.combat.snipers.salvos[0].aim, (6, 5))
        self.combat.update([unit], group, .60)
        self.assertEqual([marked.hp, near.hp, distant.hp], [1000, 500, 500])
        self.combat.update([unit], group, .80)
        self.assertLess(marked.hp, 1000)
        self.assertLess(near.hp, 500)
        self.assertEqual(distant.hp, 500)

    def test_withdraw_cancels_future_volley_but_airborne_arrow_still_lands(self):
        unit = self.unit("51-typhon")
        monster = enemy(0, -2)
        self.assertTrue(self.combat.use_character_skill(unit, 2, [unit], [monster], 0))
        self.combat.update([unit], [monster], .18)
        unit.deployed = False
        unit.reset_animation(.18)
        self.combat.forget_character_skills(unit)
        self.assertIsNone(self.combat.snipers.marked(unit))
        self.assertEqual(len(self.combat.snipers.salvos), 1)
        self.combat.update([unit], [monster], 2)
        self.assertEqual(500 - monster.hp, round(unit.damage * .80))
        self.assertFalse(self.combat.snipers.salvos)


if __name__ == "__main__":
    unittest.main()
