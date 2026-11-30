import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game/code"))

from battle_reward_ui import RewardPresentation
from boss_phases import FOREST_BOSS_FAST
from main import _battle_result, _deployment_drum, dungeon
from monster import Monster
from user import BATTLE_REWARD_SCENE, CHAMPION_CLEAR_GOLD, CLEAR_XP, SHOP_LEVEL_XP, User


def enemy(*, hp=100, reached_goal=False, profile="cave-scout"):
    return SimpleNamespace(hp=hp, reachedGoal=reached_goal, profile=profile)


class BattleRewardFlowTests(unittest.TestCase):
    def setUp(self):
        self.user = User(hp=3)
        self.user.begin_battle(3, 0.0)

    def test_finishing_with_defense_remaining_opens_rewards_once(self):
        monsters = [enemy(reached_goal=True), enemy(hp=0)]

        self.assertIs(_battle_result(self.user, monsters, []), True)
        self.assertEqual(self.user.hp, 2)
        self.assertEqual(monsters, [])
        self.assertTrue(self.user.finish_battle(cleared=True))
        self.assertEqual(self.user.scene, BATTLE_REWARD_SCENE)
        self.assertFalse(self.user.finish_battle(cleared=True))
        self.assertEqual((self.user.money, self.user.xp), (CHAMPION_CLEAR_GOLD, CLEAR_XP))

    def test_elite_and_boss_payouts_only_apply_to_first_clear(self):
        for tier, payout in (({"elite": True}, (7, 3)), ({"boss": True}, (8, 4))):
            with self.subTest(tier=tier):
                user = User(hp=3)
                user.begin_battle(3, 0.0)
                self.assertTrue(user.finish_battle(cleared=True, **tier))
                user.begin_battle(3, 0.0)
                self.assertFalse(user.finish_battle(cleared=True, **tier))
                self.assertEqual((user.money, user.xp), payout)

    def test_boss_payout_respects_level_cap(self):
        self.user.xp = SHOP_LEVEL_XP[-1] - 1
        self.assertTrue(self.user.finish_battle(cleared=True, boss=True))
        self.assertEqual(self.user.xp, SHOP_LEVEL_XP[-1])

    def test_reward_cards_ignore_early_and_repeat_clicks(self):
        view = RewardPresentation(20, has_relic=True)
        keys = ("gold", "voucher", "relic")
        rects = [view.card_rect(key) for key in keys]
        size = rects[0][2]
        self.assertGreater(size, 0)
        self.assertTrue(all(rect[1:] == (rects[0][1], size, size) for rect in rects))
        self.assertGreater(rects[1][0] - rects[0][0], size)
        self.assertEqual(rects[2][0] - rects[1][0], rects[1][0] - rects[0][0])

        gold, voucher, relic = [(x + size // 2, y + size // 2) for x, y, _, _ in rects]
        self.assertIsNone(view.action_at(*gold, 20.2))
        self.assertEqual(view.action_at(*gold, 20.4), "gold")
        self.assertIsNone(view.action_at(*voucher, 20.4))
        self.assertEqual(view.action_at(*voucher, 20.46), "voucher")
        self.assertEqual(view.action_at(*relic, 20.52), "relic")

        view.picked_at["gold"] = 20.55
        self.assertIsNone(view.action_at(*gold, 20.55))
        self.assertIsNone(view.action_at(*gold, 28))
        self.assertEqual(view.action_at(*voucher, 28), "voucher")

    def test_empty_relic_pool_has_no_relic_action(self):
        view = RewardPresentation(20, has_relic=False)
        x, y, width, height = view.card_rect("relic")
        self.assertIsNone(view.action_at(x + width // 2, y + height // 2, 21))
        left, top, _, _ = view.continue_rect
        self.assertEqual(view.action_at(left + 8, top + 8, 21), "route")

    def test_no_recruitable_role_keeps_only_gold_and_relic_actions(self):
        view = RewardPresentation(20, has_relic=True, recruitment_role=None)
        self.assertEqual(view.card_keys, ("gold", "relic"))
        self.assertFalse(view.card_ready("voucher", 21))
        x, y, width, height = view.card_rect("relic")
        self.assertEqual((width, height), (170, 170))
        self.assertEqual(view.action_at(x + width // 2, y + height // 2, 21), "relic")

    def test_escape_only_charges_once_while_more_enemies_remain(self):
        monsters = [enemy(reached_goal=True), enemy(hp=15)]
        pending = [(5.0, "next monster", 15)]

        self.assertIsNone(_battle_result(self.user, monsters, pending))
        self.assertEqual(self.user.hp, 2)
        self.assertEqual(len(monsters), 1)
        self.assertIsNone(_battle_result(self.user, monsters, []))
        self.assertEqual(self.user.hp, 2)
        self.assertIsNone(_battle_result(self.user, [], pending))

    def test_depleting_defense_fails_without_rewards_and_resets_on_retry(self):
        monsters = [enemy(reached_goal=True) for _ in range(4)]

        self.assertIs(_battle_result(self.user, monsters, [(5.0, "next monster", 15)]), False)
        self.assertEqual(self.user.hp, 0)
        self.assertFalse(self.user.finish_battle(cleared=False))
        self.assertEqual((self.user.scene, self.user.money, self.user.xp), (1, 0, 0))
        self.assertEqual(self.user.pos, [])
        self.user.begin_battle(3, 0.0)
        self.assertEqual(self.user.hp, 3)

    def test_boss_and_boss_fragment_leaks_require_a_retry(self):
        self.user.award_relic(17)
        for profile in (dungeon.CAVE_DRILL_BOSS, FOREST_BOSS_FAST, dungeon.CASTLE_OVERLORD):
            with self.subTest(profile=profile):
                self.user.begin_battle(3, 0.0)
                self.assertIs(_battle_result(self.user, [enemy(profile=profile, reached_goal=True)], []), False)
                self.assertEqual(self.user.hp, 0)
                self.assertTrue(self.user.ember_available)
                self.assertFalse(self.user.finish_battle(cleared=False))
                self.assertEqual(self.user.money, 0)

    def test_ember_saves_an_ordinary_leak_once(self):
        self.user.award_relic(17)
        reserve = [(5.0, "next monster", 15)]
        escaped = [enemy(reached_goal=True) for _ in range(3)]
        self.assertIsNone(_battle_result(self.user, escaped, reserve))
        self.assertEqual(self.user.hp, 1)
        self.assertFalse(self.user.ember_available)
        self.assertIs(_battle_result(self.user, [enemy(reached_goal=True)], reserve), False)

    def test_deployment_drum_stuns_living_ground_enemies_on_orthogonal_neighbors(self):
        player = SimpleNamespace(pos=(3, 3))
        close = Monster(attackSpeed=1, damage=1, hp=10, pos=[3, 4])
        adjacent = Monster(attackSpeed=1, damage=1, hp=10, pos=[2, 3])
        diagonal = Monster(attackSpeed=1, damage=1, hp=10, pos=[4, 4])
        airborne = Monster(attackSpeed=1, damage=1, hp=10, pos=[3, 2], airborne=True)
        self.assertTrue(_deployment_drum(player, [close, adjacent, diagonal, airborne], 10))
        for target in (close, adjacent):
            self.assertTrue(target.is_stunned(11.49))
            self.assertFalse(target.is_stunned(11.5))
        for target in (airborne, diagonal):
            self.assertFalse(target.is_stunned(10))


if __name__ == "__main__":
    unittest.main()
