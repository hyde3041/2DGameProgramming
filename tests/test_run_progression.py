import sys
import unittest
from pathlib import Path
from unittest.mock import patch


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game/code"))

from character import DEPLOYMENT_COSTS, Player
from main import character_action_at
from recruitment import recruitment_price
from user import (
    BATTLE_REWARD_SCENE,
    CHAMPION_CLEAR_GOLD,
    CLEAR_XP,
    RELIC_SCENE,
    SHOP_LEVEL_XP,
    SHOP_XP_AMOUNT,
    SHOP_XP_PRICE,
    User,
    champion_tier,
)


def player(profile, cost):
    return Player(profile=profile, cost=cost, attackSpeed=1, damage=10, hp=100)


class RunProgressionTests(unittest.TestCase):
    def setUp(self):
        self.user = User(hp=3, scene=1)

    def clear(self, room, now=0.0):
        self.user.begin_battle(room, now)
        return self.user.finish_battle(cleared=True)

    def test_skipping_rewards_keeps_gold_and_xp_and_does_not_reopen_them(self):
        self.assertTrue(self.clear(3))
        self.user.close_battle_rewards()
        self.assertEqual((self.user.scene, self.user.money, self.user.xp), (1, CHAMPION_CLEAR_GOLD, CLEAR_XP))
        self.assertEqual(self.user.pos, [3])
        self.assertFalse(self.clear(3))
        self.assertEqual((self.user.scene, self.user.money, self.user.xp), (1, CHAMPION_CLEAR_GOLD, CLEAR_XP))
        self.assertTrue(self.clear(4))
        self.assertEqual((self.user.money, self.user.xp), (2 * CHAMPION_CLEAR_GOLD, 2 * CLEAR_XP))

    def test_levels_from_clears_increase_next_battle_cost(self):
        self.assertEqual((self.user.level, self.user.xp_to_next_level), (1, 4))
        self.assertTrue(self.clear(1))
        self.assertEqual((self.user.level, self.user.xp, self.user.xp_to_next_level), (1, 2, 2))
        self.user.close_battle_rewards()
        self.user.begin_battle(2, 4.0)
        self.assertEqual(self.user.cost, 30)
        self.assertTrue(self.user.finish_battle(cleared=True))
        self.assertEqual((self.user.level, self.user.xp, self.user.xp_to_next_level), (2, 4, 6))
        self.user.close_battle_rewards()
        self.user.begin_battle(3, 7.0)
        self.assertEqual(self.user.cost, 32)

    def test_hope_reward_scales_with_difficulty_and_requires_first_clear(self):
        self.assertEqual(self.user.hope, 2)
        for room, flags, expected_gain in ((1, {}, 2), (2, {"elite": True}, 3), (3, {"boss": True}, 4)):
            with self.subTest(room=room):
                previous = self.user.hope
                self.user.begin_battle(room, 0.0)
                self.assertFalse(self.user.finish_battle(cleared=False, **flags))
                self.assertEqual(self.user.hope, previous)
                self.user.begin_battle(room, 0.0)
                self.assertTrue(self.user.finish_battle(cleared=True, **flags))
                self.user.close_battle_rewards()
                self.user.begin_battle(room, 0.0)
                self.assertFalse(self.user.finish_battle(cleared=True, **flags))
                self.assertEqual(self.user.hope, previous + expected_gain)

    def test_xp_purchase_only_applies_in_relic_shop_and_respects_level_cap(self):
        self.user.money = SHOP_XP_PRICE
        for scene in (1, 2, BATTLE_REWARD_SCENE):
            with self.subTest(scene=scene):
                self.user.scene = scene
                self.assertFalse(self.user.can_buy_shop_xp())
                self.assertFalse(self.user.buy_shop_xp())
                self.assertEqual((self.user.money, self.user.xp), (SHOP_XP_PRICE, 0))

        self.user.scene = RELIC_SCENE
        self.assertTrue(self.user.can_buy_shop_xp())
        self.assertTrue(self.user.buy_shop_xp())
        self.assertEqual((self.user.money, self.user.xp), (0, SHOP_XP_AMOUNT))
        self.assertFalse(self.user.buy_shop_xp())
        self.user.xp = SHOP_LEVEL_XP[-1] - 2
        self.user.money = 2 * SHOP_XP_PRICE
        self.assertTrue(self.user.buy_shop_xp())
        self.assertEqual((self.user.level, self.user.xp, self.user.xp_to_next_level), (5, SHOP_LEVEL_XP[-1], 0))
        self.assertFalse(self.user.can_buy_shop_xp())
        self.assertFalse(self.user.buy_shop_xp())
        self.assertEqual(self.user.money, SHOP_XP_PRICE)

    def test_recruitment_costs_are_separate_from_deployment_costs(self):
        tiers = {"6-frost-mage": 3, "9-whitehair": 4, "11-field-medic": 2,
                 "12-bastion": 3, "13-ember-bulwark": 3, "14-gravity-warden": 4,
                 "15-stone-shell": 4, "16-reprisal-guard": 5, "17-rune-bastion": 5,
                 "18-sun-hammer": 2, "19-chainbreaker": 3, "20-ash-reaper": 3,
                 "21-flameblade": 4, "22-dawnblade": 5, "23-thunder-fist": 5,
                 "24-ripple-mage": 3, "25-dream-mage": 3, "26-oracle-mage": 2,
                 "27-cinder-mage": 4, "28-tempest-mage": 4, "29-beacon-mage": 5, "30-elegy-mage": 5,
                 "31-shamare": 2, "32-ascalon": 3, "33-gladiia": 3, "34-weedy": 4,
                 "35-angelina": 4, "36-dorothy": 5, "37-ling": 5,
                 "38-perfumer": 2, "39-ptilopsis": 3, "40-warfarin": 3, "41-shining": 4,
                 "42-lumen": 4, "43-nightingale": 5, "44-reed-flame": 5,
                 "45-pinecone": 2, "46-april": 3, "47-pozemka": 3, "48-fiammetta": 4,
                 "49-precis": 4, "50-rosmontis": 5, "51-typhon": 5}
        for profile, cost in DEPLOYMENT_COSTS.items():
            with self.subTest(profile=profile):
                champion = player(profile, cost)
                self.assertEqual(champion_tier(champion), tiers.get(profile, 1))
                self.assertEqual(recruitment_price(champion), tiers.get(profile, 1) - 1)
                self.assertEqual(recruitment_price(champion, owned=True), max(0, tiers.get(profile, 1) - 2))
                self.assertEqual(self.user.deployment_cost(champion), cost)

    def test_battle_skill_hit_test_rejects_second_slot_until_two_stars(self):
        champion = player("0-swordsman", DEPLOYMENT_COSTS["0-swordsman"])
        rects = {"skill1": (0, 0, 44, 44), "skill2": (51, 0, 44, 44)}
        with patch("main.character_action_rects", return_value=rects):
            self.assertEqual(character_action_at(champion, 10, 10), "skill1")
            self.assertIsNone(character_action_at(champion, 61, 10))
            champion.champion_copies = 3
            self.assertEqual(character_action_at(champion, 61, 10), "skill2")


if __name__ == "__main__":
    unittest.main()
