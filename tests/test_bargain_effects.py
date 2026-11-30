import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game/code"))

from character import Player
from expedition_fortune import COIN_POOL
from user import STARTING_HOPE, User


class BargainEffectsTests(unittest.TestCase):
    def start(self, *ids, dark=False):
        hand = tuple(next(c for c in COIN_POOL if c.id == i) for i in ids)
        purse = (hand + tuple(c for c in COIN_POOL if c not in hand))[:10]
        self.user = User(hp=3, scene=1)
        with patch("expedition_fortune.random.sample", side_effect=[purse, hand]):
            self.user.expedition.enter_region("cave")
        self.party = [
            Player(attackSpeed=1, damage=10, hp=100, cost=7, mpRegen=1, profile=profile)
            for profile in ("0-swordsman", "2-archer", "1-guardian")
        ]
        self.user.character = self.party
        if dark:
            self.user.expedition.light = 0
        self.preview = self.user.expedition_resources(9)
        self.user.begin_battle(9, 0)
        self.assertEqual(self.preview, (self.user.hp, self.user.cost))

    def deploy(self, index, now=0):
        member = self.party[index]
        cost = self.user.cost
        price = self.user.deployment_cost(member)
        self.assertTrue(self.user.deploy_character(member, [index, 0], now))
        self.assertEqual(self.user.cost, cost - price)
        return member

    def test_laststand_overrides_armor_and_loan_slows_only_passive_income(self):
        self.start("laststand", "loan", "ballast", dark=True)
        self.assertEqual(self.preview, (1, 30 - 6 + 15 + 12))
        self.assertEqual(self.user.deployment_cost(self.party[0]), 10)
        self.user.update_battle(5)
        self.assertEqual(self.user.cost, self.preview[1] + 2)
        self.user.gain_deployment_cost(3)
        self.assertEqual(self.user.cost, self.preview[1] + 5)
        self.start("ballast", "gear", "seal", dark=True)
        self.assertEqual(self.user.hp, 5)

    def test_bloodbell_charges_only_the_first_deployment_and_never_kills(self):
        self.start("bloodbell", "crack", "gear")
        first = self.deploy(0)
        self.assertEqual((first.hp, first.mp), (40, 30))
        self.party[1].hp, self.party[1].mp = 2, 99
        second = self.deploy(1)
        self.assertEqual((second.hp, second.mp), (1, 100))
        self.assertTrue(self.user.withdraw_character(first, 0))
        first.mp = 0
        self.deploy(0, 10)
        self.assertEqual((first.hp, first.mp), (40, 0))

    def test_first_sacrifice_charges_only_allies_left_and_stacks_with_base_delay(self):
        self.start("hourglass", "martyr", "shackle")
        first, second = self.deploy(0), self.deploy(1)
        self.assertTrue(self.user.withdraw_character(first, 0))
        self.assertEqual((first.mp, second.mp, self.party[2].mp), (0, 24, 0))
        self.assertEqual(first.redeploy_remaining(0), 5 + 4 + 30)
        self.assertEqual(self.user.deployment_cost(first), 7 + 5)
        self.assertTrue(self.user.withdraw_character(second, 0))
        self.assertEqual(second.redeploy_remaining(0), 5 + 4)
        self.assertFalse(self.user.can_deploy(first, 38))
        self.assertTrue(self.user.can_deploy(first, 39))

    def test_alternating_prices_and_first_vanguard_haste_require_successful_deploy(self):
        self.start("glassfang", "twins", "crown")
        self.assertFalse(self.user.deploy_character(self.party[0], [0, 0], 0, direction="invalid"))
        self.assertEqual(self.user.deployment_cost(self.party[0]), 11)
        first = self.deploy(0)
        self.assertIn("haste", first.skill_buff_kinds(14.99))
        self.assertNotIn("haste", first.skill_buff_kinds(15))
        self.assertEqual(self.user.deployment_cost(self.party[1]), 1)
        self.assertFalse(self.user.deploy_character(self.party[1], [0, 0], 0))
        second = self.deploy(1)
        self.assertNotIn("haste", second.skill_buff_kinds(0))
        self.assertEqual(self.user.deployment_cost(self.party[2]), 7 + 4 + 3 - 2)

    def test_chalice_requires_mp_for_healing_and_pays_once_per_pulse(self):
        self.start("chalice", "gear", "seal")
        first, second = self.deploy(0), self.deploy(1)
        first.hp = second.hp = 5
        second.mpRegen = .5
        self.user.update_battle(12)
        self.user.update_battle(12)
        self.assertEqual((first.hp, first.mp, second.hp, second.mp), (45, 0, 5, 6))
        self.user.update_battle(36)
        self.assertEqual((first.hp, first.mp, second.hp, second.mp), (100, 0, 45, 6))
        self.user.update_battle(48)
        self.assertEqual((first.hp, first.mp), (100, 12))

    def test_smuggler_oath_and_wager_only_pay_once_on_winning_a_room(self):
        self.start("smuggler", "oath", "wager", dark=True)
        self.assertTrue(self.user.finish_battle(True, elite=True))
        self.assertEqual((self.user.money, self.user.xp, self.user.hope, self.user.expedition.light),
                         (7 - 4 + 8, 0, STARTING_HOPE + 3 + 3, 2))
        for title in ("밀수 등잔", "공허의 서약", "도박꾼의 금니"):
            self.assertIn(title, self.user.last_coin_reward_notice)
        self.assertFalse(self.user.finish_battle(True, elite=True))
        self.assertEqual(self.user.expedition.light, 2)

    def test_wager_counts_unblocked_breaches_even_if_defense_was_restored(self):
        self.start("wager", "seal", "tithe")
        self.user.take_defense_damage(1)
        self.assertTrue(self.user.finish_battle(True, boss=True))
        self.assertEqual(self.user.money, 8 + 8 - 2)
        self.start("wager", "seal", "tithe")
        self.user.take_defense_damage(2)
        self.user.hp = self.user.defense_capacity
        self.user.finish_battle(True, boss=True)
        self.assertEqual(self.user.money, 0)

    def test_no_win_bonuses_on_retreat(self):
        self.start("wager", "oath", "smuggler", dark=True)
        self.assertFalse(self.user.finish_battle(False))
        self.assertEqual((self.user.money, self.user.hope, self.user.xp, self.user.expedition.light),
                         (0, STARTING_HOPE, 0, 0))
