import sys
import unittest
from itertools import combinations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game/code"))

from character import Player
from expedition_fortune import COIN_POOL, DRAW_COUNT, MAX_LIGHT, PURSE_SIZE
from user import User


ORIGINAL_COINS = tuple(coin for coin in COIN_POOL if coin.id in {
    "gear", "fuse", "leaf", "dew", "crown", "seal", "toll", "shackle", "crack", "tithe",
})


class ExpeditionFortuneTests(unittest.TestCase):
    def setUp(self):
        self.user = User(hp=3, scene=1)
        self.party = [Player(attackSpeed=1, damage=5, hp=100, cost=6, profile=profile)
                      for profile in ("0-swordsman", "2-archer", "4-cleric", "1-guardian")]
        self.user.character = self.party
        self.fortune = self.user.expedition

    def enter(self, region, *symbols):
        ids = dict.fromkeys((*symbols, "tithe", "seal", "dew"))
        coins = tuple(next(coin for coin in COIN_POOL if coin.id == symbol) for symbol in list(ids)[:3])
        with patch("expedition_fortune.random.sample", side_effect=(ORIGINAL_COINS, coins)):
            self.assertTrue(self.fortune.enter_region(region))
            self.assertFalse(self.fortune.enter_region(region))
        self.assertEqual(self.fortune.coins, coins)

    def deploy(self, member, tile, now=0):
        self.assertTrue(self.user.deploy_character(self.party[member], tile, now))

    def confirm_exchange(self):
        self.user.close_battle_rewards()
        # Keep the first two coins for the rule under test and its expected deployment cost.
        incoming = next(i for i, coin in enumerate(self.fortune.offers) if coin.id not in {"toll", "crown"})
        self.assertTrue(self.user.confirm_coin_exchange(2, incoming))

    def test_shared_pool_draws_three_unique_coins_at_every_region(self):
        self.assertGreater(len(COIN_POOL), PURSE_SIZE)
        self.assertEqual(len({coin.id for coin in COIN_POOL}), len(COIN_POOL))
        for region in ("cave", "forest", "castle"):
            self.assertTrue(self.fortune.enter_region(region))
            hand = self.fortune.coins
            purse = self.fortune.purse
            self.assertIsInstance(hand, tuple)
            self.assertEqual(len(hand), 3)
            self.assertEqual(len(set(hand)), 3)
            self.assertEqual(len(purse), PURSE_SIZE)
            self.assertEqual(len(set(purse)), PURSE_SIZE)
            self.assertTrue(set(purse).issubset(COIN_POOL))
            self.assertTrue(set(hand).issubset(purse))
            self.assertFalse(self.fortune.enter_region(region))
            self.assertIs(self.fortune.purse, purse)
            self.assertIs(self.fortune.coins, hand)
            self.user.begin_battle(1, 0)
            self.user.finish_battle(False)
            self.assertIs(self.fortune.coins, hand)
            self.assertEqual(len(self.fortune.offers), 3)
            self.assertTrue(self.user.confirm_coin_exchange(0, 0))
            self.assertEqual(len(set(self.fortune.coins) & set(hand)), 2)

    def test_all_120_original_hands_combine_their_effects_and_report_each_trigger(self):
        self.assertEqual(len(ORIGINAL_COINS), 10)
        for hand in combinations(ORIGINAL_COINS, DRAW_COUNT):
            symbols = {coin.id for coin in hand}
            with self.subTest(symbols=symbols):
                user = User(hp=3, scene=1)
                user.character = self.party
                with patch("expedition_fortune.random.sample", side_effect=(ORIGINAL_COINS, hand)):
                    user.expedition.enter_region("cave")
                budget = 26 if "toll" in symbols else 30
                self.assertEqual(user.expedition_resources(1), (3, budget))
                self.assertFalse(user.expedition.pending_notices)
                user.begin_battle(1, 0)
                self.assertEqual(user.cost, budget)
                archer, healer, guard = self.party[1], self.party[2], self.party[0]
                self.assertTrue(user.deploy_character(archer, [0, 0], 0))
                self.assertEqual(archer.hp, 80 if "crack" in symbols else 100)
                archer.hp = 25
                self.assertTrue(user.deploy_character(healer, [3, 0], 0))
                self.assertTrue(user.deploy_character(guard, [1, 0], 0))
                self.assertEqual(user.cost, budget - 18 + (2 if "crown" in symbols else 0))
                self.assertEqual(guard.mp, 8 if "fuse" in symbols else 0)
                expected_hp = 50 if "leaf" in symbols else 25
                self.assertEqual(archer.hp, expected_hp)
                user.update_battle(12)
                self.assertEqual(archer.hp, expected_hp + (20 if "dew" in symbols else 0))
                before = user.cost
                user.take_defense_damage(1)
                self.assertEqual((user.hp, user.cost), (3, before - 5) if "seal" in symbols else (2, before))
                before = user.cost
                self.assertTrue(user.withdraw_character(archer, 12))
                self.assertEqual(user.cost, before + (4 if "gear" in symbols else 0))
                self.assertEqual(archer.redeploy_remaining(12), archer.redeployDelay + (4 if "shackle" in symbols else 0))
                notices = [symbol for symbol, text in user.expedition.pending_notices]
                self.assertCountEqual(notices, symbols - {"tithe"})
                self.assertTrue(user.finish_battle(True))
                self.assertEqual(user.money, 3 if "tithe" in symbols else 5)

    def test_toll_stacks_with_darkness_and_has_the_same_preview_as_entry(self):
        self.enter("forest", "toll", "crack", "shackle")
        self.fortune.light = 1
        self.user.queue_next_battle_bonus(starting_cost=5)
        self.assertEqual(self.user.expedition_resources(8), (2, 25))
        self.assertFalse(self.fortune.pending_notices)
        self.user.begin_battle(8, 0)
        self.assertEqual((self.user.hp, self.user.cost), (2, 25))
        self.assertEqual(self.fortune.pending_notices.popleft()[0], "toll")
        self.user.finish_battle(False)
        self.confirm_exchange()
        self.user.queue_next_battle_bonus(starting_cost=-40)
        self.user.begin_battle(8, 0)
        self.assertEqual(self.user.cost, 0)
        self.assertFalse(self.fortune.pending_notices)

    def test_cracked_armor_only_on_first_success_and_never_drops_an_ally_below_one(self):
        self.enter("castle", "crack")
        self.user.begin_battle(1, 0)
        self.assertFalse(self.user.deploy_character(self.party[0], [0, 0], 0, direction="invalid"))
        self.assertFalse(self.fortune.pending_notices)
        self.party[0].hp = 4
        self.deploy(0, [0, 0])
        self.assertEqual(self.party[0].hp, 1)
        self.assertIn("-3", self.fortune.pending_notices.popleft()[1])
        self.deploy(1, [1, 0])
        self.assertEqual(self.party[1].hp, self.party[1].maxHp)
        self.user.finish_battle(False)
        self.confirm_exchange()
        self.user.begin_battle(1, 0)
        self.deploy(1, [1, 0])
        self.assertEqual(self.party[1].hp, 80)

    def test_tithe_only_reduces_first_clear_even_on_elites_and_bosses(self):
        self.enter("cave", "tithe")
        for number, flags, gold in ((1, {}, 3), (2, {"elite": True}, 5), (3, {"boss": True}, 6)):
            balance = self.user.money
            self.user.begin_battle(number, 0)
            self.user.finish_battle(False)
            self.assertEqual(self.user.money, balance)
            self.confirm_exchange()
            self.user.begin_battle(number, 0)
            self.user.finish_battle(True, **flags)
            self.assertEqual(self.user.money, balance + gold)
            self.confirm_exchange()
            self.user.begin_battle(number, 0)
            self.user.finish_battle(True, **flags)
            self.assertEqual(self.user.money, balance + gold)
            self.confirm_exchange()

    def test_revisiting_the_current_room_is_free_and_a_new_region_refills_the_lantern(self):
        self.assertEqual(self.fortune.coins, ())
        self.fortune.visit(4)
        self.assertEqual(self.fortune.light, MAX_LIGHT)
        self.enter("cave", "gear")
        self.fortune.visit(0)
        low_fuel_room = MAX_LIGHT - 3
        for room in range(1, low_fuel_room + 1):
            self.fortune.visit(room)
        self.assertEqual(self.fortune.light, 3)
        self.assertEqual(self.user.expedition_resources(low_fuel_room), (3, 30))
        self.assertEqual(self.user.expedition_resources(low_fuel_room + 1), (3, 27))
        self.assertEqual(self.fortune.light, 3)
        self.user.begin_battle(low_fuel_room + 1, 0)
        self.assertEqual((self.fortune.light, self.user.hp, self.user.cost), (2, 3, 27))
        self.user.finish_battle(False)
        self.confirm_exchange()
        self.user.begin_battle(low_fuel_room + 1, 0)
        self.assertEqual(self.fortune.light, 2)
        self.user.finish_battle(False)
        self.confirm_exchange()
        self.fortune.visit(low_fuel_room + 2)
        self.assertEqual(self.fortune.light, 1)
        self.assertFalse(self.fortune.enter_region("cave"))
        self.assertEqual(self.user.expedition_resources(low_fuel_room + 2), (3, 27))
        self.assertEqual(self.user.expedition_resources(low_fuel_room + 3), (2, 24))
        self.user.begin_battle(low_fuel_room + 3, 0)
        self.assertEqual((self.fortune.light, self.user.hp, self.user.cost), (0, 2, 24))
        self.user.finish_battle(False)
        self.confirm_exchange()
        self.user.begin_battle(low_fuel_room + 3, 0)
        self.assertEqual((self.user.hp, self.user.cost), (2, 24))
        self.user.finish_battle(True, boss=True)
        self.confirm_exchange()
        self.enter("forest", "leaf")
        self.assertTrue(self.fortune.has("leaf"))
        self.assertFalse(self.fortune.has("gear"))
        self.assertEqual(self.fortune.light, MAX_LIGHT)
        self.assertEqual(self.fortune.projected_light(9), MAX_LIGHT - 1)
        self.user.begin_battle(9, 0)
        self.deploy(0, [0, 0])
        balance = self.user.cost
        self.assertTrue(self.user.withdraw_character(self.party[0], 0))
        self.assertEqual((self.user.hp, self.user.cost), (3, balance))

    def test_backtracking_costs_each_link_and_previews_do_not_consume_fuel(self):
        # 0 -- 1 -- 2 -- 3 -- 4. An unopened room 5 links 0 directly to 4 in two steps.
        graph = ({1, 5}, {0, 2}, {1, 3}, {2, 4}, {3, 5}, {0, 4})
        self.fortune.enter_region("forest", neighbors=graph)
        self.fortune.light = 8  # Exactly enough for the four-link round trip.
        self.fortune.visit(0)
        self.assertFalse(self.fortune.visit(3))
        for number in (1, 2, 3, 4):
            self.assertTrue(self.fortune.visit(number))
        for _ in range(3):
            self.assertEqual(self.fortune.travel_distance(0), 4)
            self.assertEqual(self.fortune.projected_light(0), 0)
        self.assertEqual((self.fortune.current_room, self.fortune.light), (4, 4))
        self.fortune.visit(0)
        self.assertEqual((self.fortune.current_room, self.fortune.light), (0, 0))
        self.fortune.visit(5)
        self.fortune.visit(0)
        self.assertEqual(self.fortune.travel_distance(4), 2)
        self.assertEqual(self.fortune.light, 0)

    def test_retreat_does_not_open_a_shortcut_but_a_cleared_battle_does(self):
        graph = ({1, 2}, {0, 2, 3}, {0, 1}, {1})
        self.fortune.enter_region("cave", neighbors=graph)
        self.fortune.visit(0)
        self.user.begin_battle(1, 0)
        self.user.finish_battle(False)
        self.assertEqual((self.fortune.current_room, self.fortune.light), (1, MAX_LIGHT - 1))
        self.assertEqual(self.fortune.travel_distance(1), 0)
        self.assertEqual(self.fortune.travel_distance(2), 2)
        self.assertIsNone(self.fortune.travel_distance(3))
        self.assertFalse(self.fortune.visit(3))
        self.user.confirm_coin_exchange(0, 0)
        self.user.begin_battle(1, 0)
        self.assertEqual(self.fortune.light, MAX_LIGHT - 1)
        self.user.finish_battle(True)
        self.assertEqual(self.fortune.travel_distance(2), 1)
        self.assertEqual(self.fortune.travel_distance(3), 1)

    def test_darkness_stacks_with_one_shot_camp_supplies_and_relics(self):
        self.enter("cave", "gear")
        self.fortune.light = 0
        self.user.award_relic(9)
        self.user.queue_next_battle_bonus(defense=-3, starting_cost=5)
        self.assertEqual(self.user.expedition_resources(9), (1, 33))
        self.user.begin_battle(9, 0)
        self.assertEqual((self.user.hp, self.user.defense_capacity, self.user.cost), (1, 1, 33))
        self.user.finish_battle(False)
        self.assertEqual(self.user.expedition_resources(9), (2, 28))

    def test_gear_consumed_by_successful_retreat_and_refreshed_on_retry(self):
        self.enter("cave", "gear")
        for attempt in range(2):
            self.user.begin_battle(1, 0)
            self.assertFalse(self.user.withdraw_character(self.party[0], 0))
            self.deploy(0, [0, 0])
            self.deploy(1, [1, 0])
            self.assertTrue(self.user.withdraw_character(self.party[0], 0))
            self.assertTrue(self.user.withdraw_character(self.party[1], 0))
            self.assertEqual(self.user.cost, 22)
            self.user.finish_battle(False)
            self.confirm_exchange()

    def test_fuse_counts_distinct_deployments_and_excludes_reserves(self):
        self.enter("cave", "fuse")
        self.user.begin_battle(1, 0)
        self.deploy(0, [0, 0])
        self.assertTrue(self.user.withdraw_character(self.party[0], 0))
        self.deploy(0, [0, 0], 10)
        self.deploy(1, [1, 0], 10)
        self.assertEqual(self.party[1].mp, 0)
        self.party[1].mp = 98
        self.deploy(2, [2, 0], 10)
        self.assertEqual([c.mp for c in self.party], [8, 100, 8, 0])
        self.deploy(3, [3, 0], 10)
        self.assertEqual([c.mp for c in self.party], [8, 100, 8, 0])

    def test_graft_checks_orthogonal_neighbors_and_only_first_deploy(self):
        self.enter("forest", "leaf")
        self.user.begin_battle(1, 0)
        self.deploy(0, [1, 0])
        self.deploy(1, [1, 1])
        self.assertFalse(self.fortune.pending_notices)
        self.party[0].hp = self.party[1].hp = 40
        self.deploy(2, [0, 0])
        self.assertEqual((self.party[0].hp, self.party[1].hp), (65, 40))
        self.assertIn("+25", self.fortune.pending_notices.popleft()[1])
        self.assertTrue(self.user.withdraw_character(self.party[2], 0))
        self.deploy(2, [0, 0], 10)
        self.assertEqual(self.party[0].hp, 65)
        self.assertFalse(self.fortune.pending_notices)

    def test_dew_uses_battle_clock_and_lowest_health_fraction(self):
        self.enter("forest", "dew")
        self.user.begin_battle(1, 3)
        self.deploy(0, [0, 0], 3)
        self.deploy(1, [1, 0], 3)
        self.party[0].hp = 25
        self.party[1].maxHp = 200
        self.party[1].hp = 40
        self.party[2].hp = 1
        for now in (14.99, 14.99):
            self.user.update_battle(now)
        self.assertEqual(self.party[1].hp, 40)
        for now in (15, 15, 27):
            self.user.update_battle(now)
        self.assertEqual([c.hp for c in self.party], [45, 80, 1, 100])

    def test_crown_price_matches_actual_charge_and_relic_discount(self):
        self.enter("castle", "crown")
        self.user.award_relic(12)
        self.user.begin_battle(1, 0)
        self.assertEqual(self.user.deployment_cost(self.party[0]), 4)
        self.deploy(0, [0, 0])
        self.assertFalse(self.user.deploy_character(self.party[1], [0, 0], 0))
        self.assertEqual(self.user.deployment_cost(self.party[1]), 4)
        self.assertFalse(self.fortune.pending_notices)
        self.deploy(1, [1, 0])
        self.assertIn("-2", self.fortune.pending_notices.popleft()[1])
        self.assertEqual(self.user.deployment_cost(self.party[2]), 6)
        self.party[3].cost = 3
        self.assertEqual(self.user.deployment_cost(self.party[3]), 1)
        self.deploy(3, [3, 0])
        self.assertEqual(self.user.cost, 21)
        self.assertFalse(self.fortune.pending_notices)

    def test_seal_saves_one_point_and_only_charges_on_a_real_breach(self):
        self.enter("castle", "seal")
        self.user.begin_battle(1, 0)
        self.user.take_defense_damage(0)
        self.assertEqual(self.user.cost, 30)
        self.user.cost = 4
        self.user.take_defense_damage(1)
        self.assertEqual((self.user.hp, self.user.cost), (2, 4))
        self.user.gain_deployment_cost(2)
        self.user.take_defense_damage(2)
        self.assertEqual((self.user.hp, self.user.cost), (1, 1))
        self.user.gain_deployment_cost(5)
        self.user.take_defense_damage(1)
        self.assertEqual((self.user.hp, self.user.cost), (0, 6))

    def test_seal_blocks_normal_escape_but_boss_escape_is_still_a_loss(self):
        from main import BOSS_ESCAPE_PROFILES, _battle_result

        self.enter("castle", "seal")
        self.user.begin_battle(1, 0)
        ordinary = SimpleNamespace(profile="castle-imp", reachedGoal=True, hp=3)
        self.assertIsNone(_battle_result(self.user, [ordinary], [object()]))
        self.assertEqual((self.user.hp, self.user.cost), (3, 25))
        self.user.finish_battle(False)
        self.confirm_exchange()
        self.user.begin_battle(1, 0)
        boss = SimpleNamespace(profile=next(iter(BOSS_ESCAPE_PROFILES)), reachedGoal=True, hp=3)
        self.assertFalse(_battle_result(self.user, [boss], []))
        self.assertEqual((self.user.hp, self.user.cost), (0, 30))
