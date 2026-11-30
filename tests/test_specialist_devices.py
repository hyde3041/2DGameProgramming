import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game/code"))

from character import campaign_player
from character_skills import character_skill
from combat_lab import CombatLab
from combat_lab_ui import CombatLabScreen, lab_cell_at, lab_cell_center
from monster import Monster, update_monsters
from player_combat import PlayerCombat


GROUND = {(x, y) for x in range(8) for y in range(5)}


def operator(profile):
    ally = campaign_player(profile)
    ally.champion_copies = 2
    ally.pos = [0, 0]
    ally.deployed = True
    ally.mp = 100
    ally.attackSpeed = 0
    return ally


def target(pos, *, airborne=False):
    return Monster(profile="dummy", pos=list(pos), damage=20, hp=500, attackSpeed=1, airborne=airborne)


class DeviceTests(unittest.TestCase):
    def setUp(self):
        self.combat = PlayerCombat()

    def cast(self, owner, cell, at, targets=(), allies=None):
        return self.combat.use_character_skill(owner, 2, allies or [owner], targets, at,
                                               ground_cells=GROUND, target_cell=cell)

    def test_curse_is_remote_and_expires_or_moves_with_immediate_damage_recalculation(self):
        shaman = operator("31-shamare")
        enemy = target((5, 4))
        self.assertFalse(self.cast(shaman, None, 0, [enemy]))
        self.assertFalse(self.cast(shaman, (0, 0), 0, [enemy]))
        self.assertFalse(self.cast(shaman, (9, 8), 0, [enemy]))
        self.assertEqual(shaman.mp, 100)
        self.assertTrue(self.cast(shaman, (6, 4), 0, [enemy]))
        enemy.hit_player(shaman, [], 1)
        self.assertEqual(shaman.hp, shaman.maxHp - 13)
        self.combat._hit(enemy, 20, shaman.profile, "right", 1)
        self.assertEqual(enemy.hp, 474)
        self.assertTrue(self.cast(shaman, (2, 1), 2, [enemy]))
        self.assertEqual(len(self.combat.devices.items), 1)
        enemy.hit_player(shaman, [], 3)
        self.assertEqual(shaman.hp, shaman.maxHp - 33)
        enemy.pos = [2, 1]
        self.combat.update([shaman], [enemy], 14)
        self.assertFalse(self.combat.devices.items)
        self.combat._hit(enemy, 20, shaman.profile, "right", 14)
        self.assertEqual(enemy.hp, 454)

    def test_ground_trigger_uses_delayed_cross_and_can_chain_into_an_empty_trap(self):
        tech = operator("36-dorothy")
        flyer = target((1, 1), airborne=True)
        walker, far, diagonal = target((1, 1)), target((5, 1)), target((2, 2))
        actors = [walker, far, diagonal, flyer]
        self.assertTrue(self.cast(tech, (1, 1), 0))
        self.assertTrue(self.cast(tech, (3, 1), 0))
        self.assertTrue(self.cast(tech, (7, 4), 0))
        self.assertFalse(self.cast(tech, (6, 4), 0))
        self.combat.update([tech], [flyer], 1)
        self.combat.update([tech], actors, 2)
        self.combat.update([tech], actors, 2.37)
        self.assertTrue(all(monster.hp == 500 for monster in actors))
        self.combat.update([tech], actors, 2.39)
        self.assertLess(walker.hp, 500)
        self.assertTrue(walker._slows)
        self.assertEqual(far.hp, 500)
        self.combat.update([tech], actors, 2.8)
        self.assertLess(far.hp, 500)
        self.assertEqual(diagonal.hp, 500)
        self.assertEqual(flyer.hp, 500)
        self.assertEqual([device.pos for device in self.combat.devices.items], [(7, 4)])
        self.combat.forget_character_skills(tech)
        self.assertFalse(self.combat.devices.items)

    def test_dragon_merges_in_place_retains_contact_and_releases_on_retreat(self):
        ling = operator("37-ling")
        walker, second = target((2, 1)), target((2, 1))
        for enemy in (walker, second):
            enemy.assign_route((2, 1), (4, 1), [(2, 1), (3, 1), (4, 1)], 0)
        self.assertTrue(self.cast(ling, (2, 1), 0))
        self.assertTrue(self.cast(ling, (7, 3), 0))
        dragons = self.combat.devices.blockers()
        self.assertEqual(len(dragons), 2)
        update_monsters([walker, second], dragons, .1)
        self.assertIs(walker.blockedBy, dragons[0])
        self.assertIsNone(second.blockedBy)
        self.assertTrue(self.cast(ling, (2, 2), .1))
        beam = [effect for effect in self.combat.effects if effect.kind == "device-placement"][-1]
        self.assertEqual((beam.pos, beam.source_pos), ((2, 1), (0, 0)))
        self.assertIsNone(beam.target)
        self.assertEqual(self.combat.devices.blockers()[0].canStop, 2)
        update_monsters([walker, second], dragons, .2)
        self.assertIs(walker.blockedBy, dragons[0])
        self.assertIs(second.blockedBy, dragons[0])
        self.combat.update([ling], [walker, second], .5)
        self.assertLess(second.hp, second.maxHp)
        self.assertTrue(any(event.kind == "dragon-bite" for event in self.combat.effects))
        self.assertTrue(any(event.kind == "dragon-pulse" for event in self.combat.effects))
        self.combat.forget_character_skills(ling)
        update_monsters([walker, second], self.combat.devices.blockers(), .6)
        self.assertIsNone(walker.blockedBy)
        self.assertIsNone(second.blockedBy)

    def test_lab_click_commits_and_cancel_does_not_consume_mp(self):
        lab = CombatLab([campaign_player("36-dorothy")])
        screen = CombatLabScreen()
        lab.set_stars(2)
        original_mp = lab.player.mp
        lab.cast_skill(2)
        self.assertEqual(lab.device_slot, 2)
        self.assertTrue(lab.cancel_device())
        self.assertEqual(lab.player.mp, original_mp)
        screen.click(lab, 446, 522)
        screen.click(lab, *lab_cell_center((3, 3)))
        self.assertEqual(lab.device_slot, 2)
        for cell in lab.ground_cells:
            self.assertEqual(lab_cell_at(*lab_cell_center(cell)), cell)
        screen.click(lab, *lab_cell_center((5, 2)))
        self.assertIsNone(lab.device_slot)
        self.assertEqual(lab.combat.devices.items[0].pos, (5, 2))
        self.assertEqual(lab.combat.devices.items[0].skill, character_skill(lab.player.profile, 2))
        lab.reset()
        self.assertFalse(lab.combat.devices.items)
