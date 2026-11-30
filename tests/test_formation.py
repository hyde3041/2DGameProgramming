import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game/code"))

from character import DEPLOYMENT_COSTS, Player
from recruitment import RecruitmentTicket
from user import BATTLE_REWARD_SCENE, FORMATION_SCENE, FORMATION_SIZE, OPERATION_PREVIEW_SCENE, RELIC_SCENE, User


def player(profile, cost):
    return Player(profile=profile, cost=cost, hp=100, damage=10, attackSpeed=1)


class FormationTests(unittest.TestCase):
    def setUp(self):
        self.user = User(scene=1)
        self.roster = [player(profile, cost) for profile, cost in DEPLOYMENT_COSTS.items()]

    def test_default_party_uses_first_eight_owned_after_loading_roster(self):
        self.assertEqual(self.user.formation_slots, (None,) * FORMATION_SIZE)
        self.assertEqual(self.user.battle_party, ())
        self.user.character = self.roster
        self.assertEqual(self.user.formation_slots, tuple(self.roster[:8]))
        self.assertEqual(self.user.battle_party, tuple(self.roster[:8]))
        self.assertEqual(len(self.user.character), len(self.roster))

    def test_editor_validates_scene_slot_and_owned_identity(self):
        self.user.character = self.roster
        first = self.roster[0]
        for scene in (0, 2, RELIC_SCENE, BATTLE_REWARD_SCENE):
            self.user.scene = scene
            self.assertFalse(self.user.open_formation())
        self.user.scene = 1
        self.assertFalse(self.user.close_formation(save=True))
        self.assertFalse(self.user.set_formation_slot(0, first))
        self.assertFalse(self.user.quick_fill_formation())
        self.assertFalse(self.user.clear_formation())
        self.assertTrue(self.user.open_formation())
        self.assertEqual(self.user.scene, FORMATION_SCENE)
        self.assertFalse(self.user.open_formation())
        for invalid in (-1, True, 0.0, FORMATION_SIZE):
            self.assertFalse(self.user.set_formation_slot(invalid, first))
        self.assertFalse(self.user.set_formation_slot(0, player(first.profile, first.cost)))
        self.assertEqual(self.user.formation_slots, tuple(self.roster[:8]))

    def test_editor_swaps_orders_clears_and_cancels_without_changing_party(self):
        self.user.character = self.roster
        committed = self.user.battle_party
        self.assertTrue(self.user.open_formation())
        self.assertTrue(self.user.set_formation_slot(0, self.roster[1]))
        self.assertEqual(self.user.formation_slots[:2], (self.roster[1], self.roster[0]))
        self.assertTrue(self.user.set_formation_slot(1, None))
        self.assertTrue(self.user.set_formation_slot(1, self.roster[1]))
        self.assertEqual(self.user.formation_slots[:2], (None, self.roster[1]))
        self.assertTrue(self.user.set_formation_slot(0, self.roster[-1]))
        self.assertEqual(self.user.formation_slots[:2], (self.roster[-1], self.roster[1]))
        self.assertEqual(self.user.battle_party, committed)
        self.assertTrue(self.user.close_formation())
        self.assertEqual(self.user.scene, 1)
        self.assertEqual(self.user.formation_slots, committed)

    def test_empty_save_stays_in_editor_and_committed_slots_keep_their_holes(self):
        self.user.character = self.roster
        self.assertTrue(self.user.open_formation())
        self.assertTrue(self.user.clear_formation())
        self.assertFalse(self.user.close_formation(save=True))
        self.assertEqual((self.user.scene, self.user.formation_slots), (FORMATION_SCENE, (None,) * 8))
        self.assertEqual(self.user.battle_party, tuple(self.roster[:8]))
        self.assertTrue(self.user.set_formation_slot(6, self.roster[2]))
        self.assertTrue(self.user.set_formation_slot(1, self.roster[8]))
        self.assertTrue(self.user.close_formation(save=True))
        self.assertEqual(self.user.battle_party, (self.roster[8], self.roster[2]))
        self.assertTrue(self.user.open_formation())
        self.assertEqual(self.user.formation_slots, (None, self.roster[8], None, None, None, None, self.roster[2], None))

    def test_quick_fill_preserves_choices_and_uses_remaining_roster_order(self):
        self.user.character = self.roster
        self.assertTrue(self.user.open_formation())
        self.assertTrue(self.user.clear_formation())
        self.assertTrue(self.user.set_formation_slot(2, self.roster[8]))
        self.assertTrue(self.user.set_formation_slot(6, self.roster[0]))
        self.assertTrue(self.user.quick_fill_formation())
        self.assertEqual(self.user.formation_slots, tuple(self.roster[i] for i in (1, 2, 8, 3, 4, 5, 0, 6)))
        self.assertEqual(self.user.battle_party, tuple(self.roster[:8]))

    def test_operation_formation_returns_to_preview_on_save_or_cancel(self):
        self.user.scene = OPERATION_PREVIEW_SCENE
        self.user.character = self.roster
        self.assertTrue(self.user.open_formation())
        self.assertTrue(self.user.set_formation_slot(0, self.roster[-1]))
        self.assertTrue(self.user.close_formation(save=True))
        self.assertEqual(self.user.scene, OPERATION_PREVIEW_SCENE)
        self.assertIs(self.user.battle_party[0], self.roster[-1])

        self.assertTrue(self.user.open_formation())
        self.assertTrue(self.user.set_formation_slot(0, self.roster[0]))
        self.assertTrue(self.user.close_formation())
        self.assertEqual(self.user.scene, OPERATION_PREVIEW_SCENE)
        self.assertIs(self.user.battle_party[0], self.roster[-1])

    def test_stale_owned_members_are_ignored_and_small_roster_refills_once(self):
        first, other, replacement = self.roster[:3]
        self.user.character = [first, other, other]
        self.assertEqual(self.user.formation_slots, (first, other) + (None,) * 6)
        self.assertTrue(self.user.open_formation())
        self.assertTrue(self.user.close_formation(save=True))
        self.user.character = [other, replacement]
        self.assertEqual(self.user.battle_party, (other,))
        self.assertTrue(self.user.open_formation())
        self.assertEqual(self.user.formation_slots, (None, other) + (None,) * 6)
        self.assertFalse(self.user.set_formation_slot(0, first))
        self.assertTrue(self.user.quick_fill_formation())
        self.assertEqual(self.user.formation_slots, (replacement, other) + (None,) * 6)

    def test_party_controls_deployment_while_recruiting_can_upgrade_a_reserve(self):
        self.user.character = self.roster
        reserve, selected = self.roster[0], self.roster[-1]
        self.user.open_formation()
        self.user.clear_formation()
        self.user.set_formation_slot(7, selected)
        self.assertTrue(self.user.close_formation(save=True))
        self.user.begin_battle(3, 0.0)
        self.assertFalse(self.user.can_deploy(reserve, 0.0))
        self.assertFalse(self.user.deploy_character(reserve, [1, 1], 0.0))
        self.assertTrue(self.user.deploy_character(selected, [1, 1], 0.0))
        self.assertTrue(self.user.finish_battle(cleared=True))
        ticket = RecruitmentTicket("가드", (reserve,))
        self.assertIs(ticket.recruit(self.user, 0), reserve)
        self.assertEqual(reserve.champion_copies, 2)
        self.user.close_battle_rewards()
        self.user.begin_battle(4, 1.0)
        self.assertEqual(self.user.battle_party, (selected,))
        self.assertFalse(self.user.can_deploy(reserve, 1.0))
        self.assertTrue(self.user.can_deploy(selected, 1.0))
        self.assertEqual(len(self.user.character), len(self.roster))


if __name__ == "__main__":
    unittest.main()
