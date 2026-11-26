import sys
import unittest
from pathlib import Path
from unittest.mock import patch


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game/code"))

from character import DEPLOYMENT_COSTS, Player
from main import character_action_at
from user import (
    BATTLE_REWARD_SCENE,
    CHAMPION_CLEAR_GOLD,
    CHAMPION_SHOP_REFRESH_COST,
    CHAMPION_SHOP_SCENE,
    CLEAR_XP,
    SHOP_XP_AMOUNT,
    SHOP_XP_PRICE,
    User,
    champion_shop_price,
)


def player(profile, cost):
    return Player(profile=profile, cost=cost, attackSpeed=1, damage=10, hp=100)


class ChampionShopTests(unittest.TestCase):
    def setUp(self):
        self.user = User(hp=3, scene=1)
        self.user.character = [player(profile, cost) for profile, cost in DEPLOYMENT_COSTS.items()]
        tier_roll = patch("user.choices", side_effect=lambda tiers, *, weights: [tiers[0]])
        champion_roll = patch("user.choice", side_effect=lambda tier: tier[0])
        self.tier_roll = tier_roll.start()
        self.addCleanup(tier_roll.stop)
        self.champion_roll = champion_roll.start()
        self.addCleanup(champion_roll.stop)

    def clear(self, room, now=0.0):
        self.user.begin_battle(room, now)
        return self.user.finish_battle(cleared=True)

    def clear_and_open(self, room, now=0.0):
        self.assertTrue(self.clear(room, now))
        self.assertTrue(self.user.open_champion_shop())

    def test_first_clear_awards_gold_and_rolls_five_existing_champions_on_voucher(self):
        self.assertTrue(self.clear(3))
        self.assertEqual(self.user.scene, BATTLE_REWARD_SCENE)
        self.assertEqual((self.user.money, self.user.cost), (CHAMPION_CLEAR_GOLD, 30))
        self.assertEqual(self.user.xp, CLEAR_XP)
        self.assertFalse(self.user.champion_shop)
        self.assertFalse(self.user.buy_champion(0))
        self.assertFalse(self.user.refresh_champion_shop())
        self.assertFalse(self.user.buy_shop_xp())
        self.tier_roll.assert_not_called()
        self.champion_roll.assert_not_called()
        self.assertFalse(self.user.finish_battle(cleared=True))
        self.assertEqual(self.user.scene, BATTLE_REWARD_SCENE)

        self.assertTrue(self.user.open_champion_shop())
        self.assertEqual(self.user.scene, CHAMPION_SHOP_SCENE)
        self.assertEqual(len(self.user.champion_shop), 5)
        self.assertEqual(len({offer.profile for offer in self.user.champion_shop}), 5)
        self.assertTrue(all(
            any(offer is member for member in self.user.character) for offer in self.user.champion_shop
        ))
        self.assertEqual(self.tier_roll.call_count, 5)
        self.assertEqual(self.champion_roll.call_count, 5)
        offers = self.user.champion_shop.copy()
        self.assertFalse(self.user.open_champion_shop())
        self.assertEqual(self.user.champion_shop, offers)
        self.user.close_battle_rewards()
        self.assertEqual(self.user.scene, CHAMPION_SHOP_SCENE)
        self.assertEqual((self.user.money, self.user.xp), (CHAMPION_CLEAR_GOLD, CLEAR_XP))
        self.user.close_champion_shop()
        self.assertEqual(self.user.scene, 1)
        self.assertFalse(self.user.champion_shop)
        self.assertFalse(self.user.open_champion_shop())
        self.assertFalse(self.clear(3))
        self.assertEqual(self.user.money, CHAMPION_CLEAR_GOLD)
        self.assertEqual(self.user.xp, CLEAR_XP)
        self.assertEqual(self.user.scene, 1)
        self.assertEqual(self.tier_roll.call_count, 5)
        self.assertEqual(self.champion_roll.call_count, 5)

    def test_skipping_rewards_keeps_gold_and_xp_but_discards_the_voucher(self):
        self.assertFalse(self.user.open_champion_shop())
        self.assertTrue(self.clear(3))
        self.user.close_battle_rewards()
        self.assertEqual((self.user.scene, self.user.money, self.user.xp), (1, CHAMPION_CLEAR_GOLD, CLEAR_XP))
        self.assertEqual(self.user.pos, [3])
        self.assertFalse(self.user.champion_shop)
        self.assertFalse(self.user.open_champion_shop())

        self.assertFalse(self.clear(3))
        self.assertFalse(self.user.open_champion_shop())
        self.assertEqual((self.user.scene, self.user.money, self.user.xp), (1, CHAMPION_CLEAR_GOLD, CLEAR_XP))
        self.tier_roll.assert_not_called()
        self.champion_roll.assert_not_called()

        self.clear_and_open(4)
        self.assertEqual((self.user.money, self.user.xp), (2 * CHAMPION_CLEAR_GOLD, 2 * CLEAR_XP))
        self.assertEqual(self.tier_roll.call_count, 5)

    def test_retreat_never_awards_currency_or_opens_a_shop(self):
        self.user.begin_battle(4, 2.0)
        self.assertFalse(self.user.open_champion_shop())
        self.assertFalse(self.user.finish_battle(cleared=False))
        self.assertEqual((self.user.scene, self.user.money, self.user.pos), (1, 0, []))
        self.assertEqual(self.user.xp, 0)
        self.assertFalse(self.user.champion_shop)
        self.assertFalse(self.user.open_champion_shop())
        self.tier_roll.assert_not_called()

    def test_shop_price_overrides_and_deployment_costs_are_separate(self):
        self.assertEqual(len(self.user.character), 23)
        self.assertEqual(self.user.available_shop_odds, (54, 26, 14, 5, 1))
        overrides = {"6-frost-mage": 3, "9-whitehair": 4, "11-field-medic": 2,
                     "12-bastion": 3, "13-ember-bulwark": 3, "14-gravity-warden": 4,
                     "15-stone-shell": 4, "16-reprisal-guard": 5, "17-rune-bastion": 5,
                     "18-sun-hammer": 2, "19-chainbreaker": 3, "20-ash-reaper": 3,
                     "21-flameblade": 4, "22-dawnblade": 5, "23-thunder-fist": 5}
        for champion in self.user.character:
            with self.subTest(profile=champion.profile):
                self.assertEqual(champion_shop_price(champion), overrides.get(champion.profile, 1))
                self.assertEqual(champion.cost, DEPLOYMENT_COSTS[champion.profile])

        self.clear_and_open(1)
        swordsman = self.user.character[0]
        self.assertIs(self.user.champion_shop[0], swordsman)
        self.user.money = 0
        self.assertFalse(self.user.can_buy_champion(0))
        self.assertFalse(self.user.buy_champion(0))
        self.assertEqual(self.user.money, 0)
        self.user.money = 1
        self.assertTrue(self.user.buy_champion(0))
        self.assertEqual(self.user.money, 0)
        self.user.close_champion_shop()
        self.user.begin_battle(2, 1.0)
        before_deployment = self.user.cost
        self.assertTrue(self.user.deploy_character(swordsman, [1, 1], 1.0))
        self.assertEqual(self.user.cost, before_deployment - DEPLOYMENT_COSTS[swordsman.profile])

    def test_frost_mage_requires_and_charges_exactly_three_shop_gold(self):
        self.tier_roll.side_effect = lambda tiers, *, weights: [3 if 3 in tiers else tiers[0]]
        self.clear_and_open(1)
        frost = self.user.champion_shop[0]
        self.assertEqual((frost.profile, frost.cost), ("6-frost-mage", 8))
        self.user.money = 2
        self.assertFalse(self.user.buy_champion(0))
        self.assertEqual(self.user.money, 2)
        self.user.money = 3
        self.assertTrue(self.user.buy_champion(0))
        self.assertEqual(self.user.money, 0)
        self.assertEqual(frost.champion_copies, 2)

    def test_purchased_copies_and_gold_persist_and_two_stars_unlock_second_skill(self):
        champion = self.user.character[0]
        self.assertEqual((champion.champion_copies, champion.star_level), (1, 1))
        self.assertTrue(champion.is_skill_unlocked(1))
        self.assertFalse(champion.is_skill_unlocked(2))

        self.clear_and_open(1)
        self.assertEqual(champion_shop_price(champion), 1)
        self.assertTrue(self.user.can_buy_champion(0))
        self.assertTrue(self.user.buy_champion(0))
        self.assertIsNone(self.user.champion_shop[0])
        self.assertFalse(self.user.buy_champion(0))
        self.assertEqual((champion.champion_copies, champion.star_level), (2, 1))
        self.assertFalse(champion.is_skill_unlocked(2))

        self.user.close_champion_shop()
        self.user.begin_battle(2, 3.0)
        self.assertEqual(self.user.money, CHAMPION_CLEAR_GOLD - 1)
        self.assertIs(self.user.character[0], champion)
        self.assertEqual(champion.champion_copies, 2)
        self.assertEqual(len(self.user.character), len(DEPLOYMENT_COSTS))
        self.assertTrue(self.user.finish_battle(cleared=True))
        self.assertTrue(self.user.open_champion_shop())
        self.assertTrue(self.user.buy_champion(0))
        self.assertEqual((champion.champion_copies, champion.star_level), (3, 2))
        self.assertTrue(champion.is_skill_unlocked(1))
        self.assertTrue(champion.is_skill_unlocked(2))
        for invalid in (0, 3, -1, True, 1.0):
            self.assertFalse(champion.is_skill_unlocked(invalid))
        self.assertEqual((self.user.money, self.user.cost), (2 * CHAMPION_CLEAR_GOLD - 2, 30))

        self.assertTrue(self.user.refresh_champion_shop())
        self.assertIs(self.user.champion_shop[0], champion)
        balance = self.user.money
        self.assertFalse(self.user.can_buy_champion(0))
        self.assertFalse(self.user.buy_champion(0))
        self.assertEqual((self.user.money, champion.champion_copies), (balance, 3))

    def test_rejected_purchase_and_refresh_leave_shop_and_gold_intact(self):
        self.assertFalse(self.user.buy_champion(0))
        self.assertFalse(self.user.can_refresh_champion_shop())
        self.assertFalse(self.user.refresh_champion_shop())
        self.clear_and_open(1)
        before = self.user.champion_shop.copy()
        self.user.money = 0
        for invalid in (-1, 5, True, 0.0, "0", None, 0):
            self.assertFalse(self.user.can_buy_champion(invalid))
            self.assertFalse(self.user.buy_champion(invalid))
        self.user.money = CHAMPION_SHOP_REFRESH_COST - 1
        self.assertFalse(self.user.can_refresh_champion_shop())
        self.assertFalse(self.user.refresh_champion_shop())
        offered = self.user.character.pop(0)
        self.assertIs(before[0], offered)
        self.user.money = 2
        self.assertFalse(self.user.buy_champion(0))
        self.assertEqual(self.user.champion_shop, before)
        self.assertEqual(self.user.money, 2)

    def test_refresh_changes_offer_set_when_normal_draw_would_repeat_it(self):
        self.user.character = self.user.character[:5] + [player("future-tier-5", 9)]
        self.clear_and_open(1)
        old_offers = self.user.champion_shop.copy()
        before = self.user.money
        self.assertTrue(self.user.can_refresh_champion_shop())
        self.assertTrue(self.user.refresh_champion_shop())
        self.assertEqual(self.user.money, before - CHAMPION_SHOP_REFRESH_COST)
        self.assertEqual(self.user.champion_shop[:4], old_offers[:4])
        self.assertIs(self.user.champion_shop[4], self.user.character[-1])
        self.assertNotIn(self.user.champion_shop[4], old_offers)
        self.assertEqual(self.tier_roll.call_count, 10)
        self.assertEqual(self.tier_roll.call_args.args[0], (5,))
        self.assertEqual(self.tier_roll.call_args.kwargs["weights"], [1])

    def test_refresh_does_not_charge_unchanged_small_roster_but_refills_sold_slot(self):
        self.user.character = self.user.character[:2]
        self.clear_and_open(1)
        old_offers = self.user.champion_shop.copy()
        self.tier_roll.reset_mock()
        self.assertFalse(self.user.can_refresh_champion_shop())
        self.assertFalse(self.user.refresh_champion_shop())
        self.assertEqual(self.user.money, CHAMPION_CLEAR_GOLD)
        self.assertEqual(self.user.champion_shop, old_offers)
        self.tier_roll.assert_not_called()

        self.assertTrue(self.user.buy_champion(0))
        self.assertIsNone(self.user.champion_shop[0])
        self.assertTrue(self.user.can_refresh_champion_shop())
        self.assertTrue(self.user.refresh_champion_shop())
        self.assertEqual(self.user.champion_shop, old_offers)
        self.assertEqual(self.user.money, CHAMPION_CLEAR_GOLD - 1 - CHAMPION_SHOP_REFRESH_COST)
        self.assertEqual(self.tier_roll.call_count, 2)

    def test_small_roster_uses_each_profile_only_once(self):
        first, other = self.user.character[:2]
        self.user.character = [first, player(first.profile, first.cost), other]
        self.clear_and_open(1)
        self.assertEqual(len(self.user.champion_shop), 2)
        self.assertIs(self.user.champion_shop[0], first)
        self.assertIs(self.user.champion_shop[1], other)

    def test_new_clear_uses_updated_level_odds_and_next_battle_starts_with_more_cost(self):
        self.assertEqual((self.user.level, self.user.xp, self.user.xp_to_next_level), (1, 0, 4))
        self.clear_and_open(1)
        self.assertEqual((self.user.level, self.user.xp, self.user.xp_to_next_level), (1, 2, 2))
        first_draw = self.tier_roll.call_args_list[0]
        self.assertEqual(dict(zip(first_draw.args[0], first_draw.kwargs["weights"])), {
            1: 55, 2: 26, 3: 14, 4: 5, 5: 1,
        })
        self.assertEqual(self.user.available_shop_odds, (54, 26, 14, 5, 1))

        self.user.close_champion_shop()
        self.user.begin_battle(2, 4.0)
        self.assertEqual(self.user.cost, 30)
        self.tier_roll.reset_mock()
        self.assertTrue(self.user.finish_battle(cleared=True))
        self.assertEqual((self.user.level, self.user.xp, self.user.xp_to_next_level), (2, 4, 6))
        self.assertEqual(self.user.shop_odds, (38, 31, 20, 8, 3))
        self.assertEqual(self.user.available_shop_odds, self.user.shop_odds)
        self.tier_roll.assert_not_called()
        self.assertTrue(self.user.open_champion_shop())
        leveled_draw = self.tier_roll.call_args_list[0]
        self.assertEqual(dict(zip(leveled_draw.args[0], leveled_draw.kwargs["weights"])), {
            1: 39, 2: 32, 3: 21, 4: 8, 5: 3,
        })
        self.user.close_champion_shop()
        self.user.begin_battle(3, 7.0)
        self.assertEqual((self.user.cost, self.user.money, self.user.xp), (32, 2 * CHAMPION_CLEAR_GOLD, 4))

    def test_xp_purchase_preserves_current_offers_and_is_disabled_at_max_level(self):
        self.user.money = SHOP_XP_PRICE
        self.assertFalse(self.user.buy_shop_xp())
        self.assertEqual(self.user.money, SHOP_XP_PRICE)
        self.clear_and_open(1)
        offers = self.user.champion_shop
        self.user.money = CHAMPION_CLEAR_GOLD
        self.tier_roll.reset_mock()
        self.assertTrue(self.user.can_buy_shop_xp())
        self.assertTrue(self.user.buy_shop_xp())
        self.assertEqual(self.user.money, CHAMPION_CLEAR_GOLD - SHOP_XP_PRICE)
        self.assertEqual((self.user.level, self.user.xp, self.user.xp_to_next_level), (2, CLEAR_XP + SHOP_XP_AMOUNT, 4))
        self.assertIs(self.user.champion_shop, offers)
        self.tier_roll.assert_not_called()
        self.assertFalse(self.user.buy_shop_xp())

        self.user.xp = 26
        self.user.money = 2 * SHOP_XP_PRICE
        self.assertTrue(self.user.buy_shop_xp())
        self.assertEqual((self.user.level, self.user.xp, self.user.xp_to_next_level), (5, 28, 0))
        self.assertEqual(self.user.shop_odds, (7, 17, 25, 27, 24))
        self.assertEqual(self.user.available_shop_odds, self.user.shop_odds)
        self.assertFalse(self.user.can_buy_shop_xp())
        self.assertFalse(self.user.buy_shop_xp())
        self.assertEqual(self.user.money, SHOP_XP_PRICE)
        self.assertIs(self.user.champion_shop, offers)

    def test_sparse_tiers_skip_empty_tiers_and_bucket_high_legacy_price_in_tier_five(self):
        cheap = player("cheap", 2)
        expensive = player("expensive", 12)
        self.user.character = [cheap, expensive]
        self.clear_and_open(1)
        self.assertEqual(champion_shop_price(expensive), 8)
        self.assertEqual(self.user.available_shop_odds, (98, 0, 0, 0, 2))
        self.assertEqual(self.user.champion_shop, [cheap, expensive])
        self.assertEqual([call.args[0] for call in self.tier_roll.call_args_list], [(1, 5), (5,)])
        self.assertEqual([call.kwargs["weights"] for call in self.tier_roll.call_args_list], [[55, 1], [1]])

    def test_five_cost_candidate_can_be_offered_and_purchased_at_level_one(self):
        champion = player("future-tier-5", 9)
        self.user.character = [champion]
        self.assertEqual(self.user.available_shop_odds, (0, 0, 0, 0, 100))
        self.clear_and_open(1)
        self.assertEqual(self.user.level, 1)
        self.assertEqual(self.user.champion_shop, [champion])
        self.assertEqual(champion_shop_price(champion), 5)
        self.assertTrue(self.user.buy_champion(0))
        self.assertEqual(self.user.money, 0)

    def test_battle_skill_hit_test_rejects_second_slot_until_two_stars(self):
        champion = self.user.character[0]
        rects = {"skill1": (0, 0, 44, 44), "skill2": (51, 0, 44, 44)}
        with patch("main.character_action_rects", return_value=rects):
            self.assertEqual(character_action_at(champion, 10, 10), "skill1")
            self.assertIsNone(character_action_at(champion, 61, 10))
            champion.champion_copies = 3
            self.assertEqual(character_action_at(champion, 61, 10), "skill2")


if __name__ == "__main__":
    unittest.main()
