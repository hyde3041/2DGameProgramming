import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game/code"))

from character import Player
from recruitment import RecruitmentTicket
from relics import RELICS
from user import User


def make_player(profile, *, cost=5, copies=1):
    return Player(profile=profile, cost=cost, hp=100, attackSpeed=1, damage=10, champion_copies=copies)


class RelicRunTests(unittest.TestCase):
    def setUp(self):
        self.user = User(hp=3, scene=1)

    def test_paid_relic_is_validated_and_granted_once(self):
        price = RELICS[5].price
        self.assertFalse(self.user.buy_relic(5))
        self.assertFalse(self.user.award_relic(1000))
        self.assertFalse(self.user.award_relic(True))
        self.user.money = price * 2
        self.assertTrue(self.user.buy_relic(5))
        self.assertFalse(self.user.buy_relic(5))
        self.assertEqual((self.user.item, self.user.money), ([5], price))
        self.assertNotIn(5, self.user.available_relics())
        self.assertEqual((self.user.hp, self.user.defense_capacity), (6, 6))

    def test_dice_charges_are_limited_to_this_run_and_do_not_refill(self):
        self.assertFalse(self.user.spend_relic_reroll())
        self.user.award_relic(20)
        self.assertEqual(self.user.relic_rerolls, 2)
        self.assertTrue(self.user.spend_relic_reroll())
        self.assertFalse(self.user.award_relic(20))
        self.assertEqual(self.user.relic_rerolls, 1)
        self.assertTrue(self.user.spend_relic_reroll())
        self.assertFalse(self.user.spend_relic_reroll())

    def test_canteen_bonus_survives_retry_and_ember_revives_only_once(self):
        for number in (5, 17, 24):
            self.user.award_relic(number)
        self.user.begin_battle(2, 0)
        self.assertEqual(self.user.hp, 6)
        self.user.finish_battle(True)
        self.user.begin_battle(3, 20)
        self.assertEqual(self.user.hp, 8)
        self.assertFalse(self.user.revive_defense())
        self.user.hp = 0
        self.assertTrue(self.user.revive_defense())
        self.assertEqual(self.user.hp, 2)
        self.assertFalse(self.user.ember_available)
        self.user.finish_battle(False)
        self.user.begin_battle(3, 40)
        self.assertEqual(self.user.hp, 8)
        self.user.hp = 0
        self.assertFalse(self.user.revive_defense())
        self.user.hp = 1
        self.user.finish_battle(True, boss=True)
        self.user.begin_battle(4, 60)
        self.assertEqual(self.user.hp, 6)

    def test_starting_cost_income_and_melee_discount_stack(self):
        swordsman = make_player("0-swordsman", cost=2)
        archer = make_player("2-archer", cost=3)
        self.user.character = [swordsman, archer]
        for number in (3, 9, 12):
            self.user.award_relic(number)
        self.user.begin_battle(1, 10)
        self.assertEqual(self.user.cost, 34)
        self.user.update_cost(15.01)
        self.assertEqual(self.user.cost, 40)
        self.assertEqual(self.user.deployment_cost(archer), 3)
        self.assertEqual(self.user.deployment_cost(swordsman), 1)
        self.user.cost = 1
        self.assertFalse(self.user.can_deploy(archer, 16))
        self.assertTrue(self.user.deploy_character(swordsman, [2, 2], 16))
        self.assertEqual(self.user.cost, 0)

    def test_whetstone_only_marks_star_upgrades_after_acquisition(self):
        before = make_player("0-swordsman")
        after = make_player("1-guardian")
        self.user.character = [before, after]
        self.assertIs(RecruitmentTicket("가드", (before,)).recruit(self.user, 0), before)
        self.user.award_relic(16)
        self.assertIs(RecruitmentTicket("디펜더", (after,)).recruit(self.user, 0), after)
        with patch.object(Player, "apply_relics", autospec=True) as applied:
            self.user.begin_battle(2, 10)
        self.assertEqual(
            [(call.args[0].profile, call.kwargs["upgraded"]) for call in applied.call_args_list],
            [(before.profile, False), (after.profile, True)],
        )
