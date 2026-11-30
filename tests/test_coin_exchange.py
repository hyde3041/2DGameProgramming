import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game/code"))

from expedition_fortune import DRAW_COUNT, MAX_LIGHT, PURSE_SIZE, ExpeditionFortune
from user import BATTLE_REWARD_SCENE, COIN_EXCHANGE_SCENE, User


class CoinExchangeTests(unittest.TestCase):
    def test_offers_stay_fixed_and_a_confirmation_replaces_one_slot(self):
        fortune = ExpeditionFortune()
        self.assertEqual(fortune.prepare_exchange(), ())
        self.assertFalse(fortune.exchange(0, 0))
        fortune.enter_region("cave")
        initial = fortune.coins
        purse = fortune.purse
        offers = fortune.prepare_exchange()
        self.assertEqual(len(offers), DRAW_COUNT)
        self.assertEqual(len(set(offers)), DRAW_COUNT)
        self.assertTrue(set(offers).issubset(set(purse) - set(initial)))
        self.assertFalse(fortune.enter_region("cave"))
        self.assertIs(fortune.prepare_exchange(), offers)

        for outgoing, incoming in ((None, 2), (-1, 1), (0, -1), (3, 1), (1, 3), (True, 0)):
            self.assertFalse(fortune.exchange(outgoing, incoming))
            self.assertIs(fortune.coins, initial)
            self.assertIs(fortune.offers, offers)

        self.assertTrue(fortune.exchange(1, 2))
        self.assertEqual(fortune.coins, (initial[0], offers[2], initial[2]))
        self.assertIs(fortune.purse, purse)
        self.assertFalse(fortune.offers)
        self.assertFalse(fortune.exchange(0, 0))
        self.assertEqual(len(set(purse) - set(fortune.coins)), PURSE_SIZE - DRAW_COUNT)

    def test_boss_exchange_carries_the_chosen_coin_into_the_next_toss(self):
        fortune = ExpeditionFortune()
        fortune.enter_region("cave")
        for region in ("forest", "castle"):
            fortune.visit(3)
            next_coin = fortune.prepare_exchange()[0]
            self.assertTrue(fortune.exchange(2, 0))
            self.assertTrue(fortune.enter_region(region, carry=next_coin))
            self.assertEqual(fortune.purse.count(next_coin), 1)
            self.assertEqual(fortune.coins.count(next_coin), 1)
            self.assertEqual(len(set(fortune.purse)), PURSE_SIZE)
            self.assertEqual(len(set(fortune.coins)), DRAW_COUNT)
            self.assertTrue(set(fortune.coins).issubset(fortune.purse))
            self.assertEqual(fortune.offers, ())
            self.assertEqual(fortune.light, MAX_LIGHT)

    def test_active_hand_stays_unique_across_repeated_battles(self):
        fortune = ExpeditionFortune()
        fortune.enter_region("cave")
        for i in range(18):
            fortune.begin_battle(0)
            previous = set(fortune.coins)
            offers = set(fortune.prepare_exchange())
            self.assertTrue(offers.isdisjoint(previous))
            self.assertTrue(fortune.exchange(i % DRAW_COUNT, i // DRAW_COUNT % DRAW_COUNT))
            self.assertEqual(len(set(fortune.coins) & previous), DRAW_COUNT - 1)
            self.assertTrue(set(fortune.coins).issubset(fortune.purse))

    def test_each_battle_requires_its_own_exchange_after_any_first_clear_rewards(self):
        user = User(hp=3, scene=1)
        user.expedition.enter_region("forest")
        for cleared, first_clear in ((False, False), (True, True), (True, False)):
            user.begin_battle(7, 0)
            self.assertEqual(user.battle_room, 7)
            self.assertIs(user.finish_battle(cleared), first_clear)
            offers = user.expedition.offers
            self.assertEqual(len(offers), DRAW_COUNT)
            if first_clear:
                self.assertEqual(user.scene, BATTLE_REWARD_SCENE)
                self.assertFalse(user.confirm_coin_exchange(1, 0))
                user.close_battle_rewards()
            self.assertEqual(user.scene, COIN_EXCHANGE_SCENE)
            user.begin_battle(8, 0)
            self.assertIsNone(user.battle_room)
            self.assertIs(user.expedition.offers, offers)
            self.assertEqual(user.scene, COIN_EXCHANGE_SCENE)
            self.assertFalse(user.confirm_coin_exchange(1, -1))
            self.assertTrue(user.confirm_coin_exchange(1, 0))
            self.assertEqual(user.expedition.coins[1], offers[0])
            self.assertEqual(user.scene, 1)
            self.assertFalse(user.confirm_coin_exchange(1, 0))
