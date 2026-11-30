import sys
import unittest
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game/code"))

from character import Player
from recruitment import RecruitmentTicket
from user import CHAMPION_CLEAR_GOLD, STARTER_SELECTION_SCENE, User


def player(profile):
    return Player(profile=profile, cost=5, hp=100, damage=10, attackSpeed=1)


class StarterSelectionTests(unittest.TestCase):
    def setUp(self):
        self.user = User(hp=3, scene=0)
        self.sword, self.shield, self.archer, self.cleric, self.warden = (
            player(profile) for profile in (
                "0-swordsman", "1-guardian", "2-archer", "4-cleric", "14-gravity-warden"
            )
        )
        self.catalog = [self.sword, self.shield, self.archer, self.cleric, self.warden]

    def select_three(self):
        self.assertTrue(self.user.begin_starter_selection(self.catalog))
        for member in (self.archer, self.shield, self.sword):
            self.assertTrue(self.user.toggle_starter(member))
        self.assertTrue(self.user.confirm_starters())

    def test_only_three_candidates_enter_the_inventory_and_formation(self):
        duplicate = player(self.sword.profile)
        self.assertTrue(self.user.begin_starter_selection([*self.catalog, duplicate]))
        self.assertEqual(self.user.scene, STARTER_SELECTION_SCENE)
        self.assertEqual(self.user.starter_candidates, tuple(self.catalog[:-1]))
        self.assertFalse(self.user.toggle_starter(duplicate))
        self.assertFalse(self.user.toggle_starter(self.warden))
        self.assertTrue(self.user.toggle_starter(self.sword))
        self.assertTrue(self.user.toggle_starter(self.shield))
        self.assertTrue(self.user.toggle_starter(self.sword))
        self.assertFalse(self.user.confirm_starters())
        self.assertTrue(self.user.toggle_starter(self.archer))
        self.assertTrue(self.user.toggle_starter(self.cleric))
        self.assertFalse(self.user.toggle_starter(self.sword))
        expected = (self.shield, self.archer, self.cleric)
        self.assertEqual(self.user.starter_selection, expected)
        self.assertEqual(self.user.battle_party, ())
        self.assertTrue(self.user.confirm_starters())
        self.assertEqual(self.user.scene, 1)
        self.assertEqual(tuple(self.user.character), expected)
        self.assertEqual(self.user.battle_party, expected)
        self.assertEqual(self.user.money, 0)
        self.assertFalse(self.user.confirm_starters())
        self.assertFalse(self.user.begin_starter_selection(self.catalog))

    def test_cancel_returns_to_title_without_granting_members(self):
        self.assertFalse(self.user.begin_starter_selection([self.sword, self.shield]))
        self.assertTrue(self.user.begin_starter_selection(self.catalog))
        self.assertTrue(self.user.toggle_starter(self.sword))
        self.assertTrue(self.user.cancel_starter_selection())
        self.assertEqual(self.user.scene, 0)
        self.assertEqual(self.user.starter_selection, ())
        self.assertEqual(self.user.character, [])
        self.assertTrue(self.user.begin_starter_selection(self.catalog))
        self.assertEqual(self.user.starter_selection, ())

    def test_reward_recruitment_adds_new_members_and_owned_copies(self):
        self.select_three()
        self.user.begin_battle(room=7, now=0)
        self.assertTrue(self.user.finish_battle(cleared=True))
        self.assertFalse(self.user.owns_champion(self.cleric))
        ticket = RecruitmentTicket("힐러", (self.cleric,))
        self.assertIs(ticket.recruit(self.user, 0), self.cleric)
        self.assertTrue(self.user.owns_champion(self.cleric))
        self.assertEqual(self.cleric.champion_copies, 1)
        self.assertIn(self.cleric, self.user.battle_party)

        self.user.close_battle_rewards()
        self.user.begin_battle(room=8, now=10)
        self.assertTrue(self.user.finish_battle(cleared=True))
        ticket = RecruitmentTicket("가드", (self.sword,))
        self.assertIs(ticket.recruit(self.user, 0), self.sword)
        self.assertEqual(self.sword.champion_copies, 2)
        self.assertEqual(self.user.character, [self.archer, self.shield, self.sword, self.cleric])
        self.assertEqual(self.user.money, 2 * CHAMPION_CLEAR_GOLD)

    def test_ally_defeat_only_prevents_redeployment_in_this_battle(self):
        self.select_three()
        self.user.award_relic(1)
        self.user.begin_battle(room=7, now=0)
        self.assertEqual(self.shield.maxHp, 118)
        self.shield.hp = 0
        self.assertFalse(self.user.can_deploy(self.shield))
        self.assertFalse(self.user.finish_battle(cleared=False))
        self.user.begin_battle(room=7, now=0)
        self.assertEqual((self.shield.hp, self.shield.maxHp), (118, 118))
        self.assertTrue(self.user.can_deploy(self.shield))


if __name__ == "__main__":
    unittest.main()
