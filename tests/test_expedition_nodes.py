import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game/code"))

import map as dungeon
from expedition_fortune import MAX_LIGHT
from expedition_nodes import REGIONAL_EVENTS, apply_expedition_choice, choice_unavailable, expedition_node
from relics import RELICS
from user import SHOP_LEVEL_XP, User


class ExpeditionNodeTests(unittest.TestCase):
    def test_camp_bonuses_stack_with_relics_for_one_actual_start(self):
        reinforce, supplies = expedition_node("camp", "cave").choices
        for choice, defense, cost in ((reinforce, 6, 34), (supplies, 5, 39)):
            with self.subTest(choice=choice.title):
                player = User(hp=3, scene=1)
                player.award_relic(9)
                player.award_relic(24)
                player.begin_battle(2, 1)
                player.finish_battle(True)

                self.assertIsNotNone(apply_expedition_choice(player, choice))
                self.assertEqual((player.next_battle_defense, player.next_battle_starting_cost), (defense, cost))
                self.assertEqual(player.defense_capacity, 5)
                player.begin_battle(3, 2)
                self.assertEqual((player.hp, player.defense_capacity, player.cost), (defense, defense, cost))
                player.finish_battle(False)
                player.begin_battle(3, 3)
                self.assertEqual((player.hp, player.defense_capacity, player.cost), (5, 5, 34))

    def test_cave_cost_only_charged_after_successful_relic_award(self):
        player = User(hp=3, money=2, scene=1)
        unlock, scrap = REGIONAL_EVENTS["cave"][0].choices

        self.assertIsNotNone(choice_unavailable(player, unlock))
        self.assertIsNone(apply_expedition_choice(player, unlock))
        self.assertEqual((player.money, player.item), (2, []))
        self.assertEqual(apply_expedition_choice(player, scrap), "골드 +1")

        with patch("expedition_nodes.roll_relics", return_value=(5,)):
            with patch.object(player, "award_relic", return_value=False):
                self.assertIsNone(apply_expedition_choice(player, unlock))
                self.assertEqual(player.money, 3)
            self.assertIn(RELICS[5].name, apply_expedition_choice(player, unlock))
        self.assertEqual((player.money, player.item, player.defense_capacity), (0, [5], 6))

        player.money = 3
        player.item[:] = RELICS
        self.assertIsNotNone(choice_unavailable(player, unlock))
        self.assertIsNone(apply_expedition_choice(player, unlock))
        self.assertEqual(player.money, 3)

    def test_forest_trade_cannot_remove_last_defense_point(self):
        player = User(hp=1, scene=1)
        deep, edge = REGIONAL_EVENTS["forest"][0].choices
        self.assertIsNotNone(choice_unavailable(player, deep))
        self.assertIsNone(apply_expedition_choice(player, deep))
        self.assertEqual(player.money, 0)
        self.assertEqual(apply_expedition_choice(player, edge), "골드 +1")

        player.queue_next_battle_bonus(defense=1)
        self.assertEqual(apply_expedition_choice(player, deep), "골드 +4 · 다음 전투 방어 포인트 -1")
        player.begin_battle(2, 0)
        self.assertEqual((player.hp, player.defense_capacity, player.money), (1, 1, 5))

        player = User(hp=3, scene=1)
        self.assertIsNotNone(apply_expedition_choice(player, deep))
        player.begin_battle(2, 0)
        self.assertEqual(player.hp, 2)
        player.finish_battle(False)
        player.begin_battle(2, 1)
        self.assertEqual(player.hp, 3)

    def test_castle_xp_reports_actual_gain_and_free_choice_stays_available(self):
        player = User(hp=3, money=6, scene=1)
        player.xp = SHOP_LEVEL_XP[-1] - 1
        decode, coins = REGIONAL_EVENTS["castle"][0].choices
        self.assertEqual(apply_expedition_choice(player, decode), "골드 -3 · 경험치 +1")
        self.assertEqual((player.xp, player.money), (SHOP_LEVEL_XP[-1], 3))
        self.assertIsNone(apply_expedition_choice(player, decode))
        self.assertEqual(player.money, 3)
        self.assertEqual(apply_expedition_choice(player, coins), "골드 +2")

    def test_events_have_distinct_art_and_an_option_without_spendable_resources(self):
        assets = Path(__file__).resolve().parents[1] / "game/asset/etc/expedition"
        player = User(hp=1, scene=1)
        player.hope = player.expedition.light = 0
        player.xp = SHOP_LEVEL_XP[-1]
        player.item[:] = RELICS
        illustrations = set()
        for region in ("cave", "forest", "castle"):
            events = REGIONAL_EVENTS[region]
            self.assertEqual(len(events), 3)
            for index, node in enumerate(events):
                with self.subTest(region=region, encounter=node.title):
                    self.assertEqual(len(node.choices), 2 if index == 0 else 3)
                    self.assertTrue(any(choice_unavailable(player, choice) is None for choice in node.choices))
                    self.assertTrue((assets / f"{node.art_name}.png").is_file())
                    self.assertIn(node.art_panel, range(node.art_panels))
                    picture = (node.art_name, node.art_panel)
                    self.assertNotIn(picture, illustrations)
                    illustrations.add(picture)

    def test_route_selects_an_encounter_for_each_event_room_when_created(self):
        self.enterContext(patch.object(dungeon, "load_image", return_value=object()))
        for name in ("route_rooms", "route_links", "route_neighbors", "route_cover"):
            self.enterContext(patch.object(dungeon, name, getattr(dungeon, name)))
        for region, events in REGIONAL_EVENTS.items():
            for encounter in events:
                with self.subTest(region=region, encounter=encounter.title), patch(
                        "expedition_nodes.pick_event", return_value=encounter) as pick:
                    dungeon.load_route(region)
                    pick.assert_called_once_with(events)
                    room, = (r for r in dungeon.route_rooms if r.map_type == dungeon.MapType.EVENT)
                    self.assertIs(room.expedition_node, encounter)

    def test_miner_reward_claims_room_once_after_paying_travel_and_choice_fuel(self):
        share, _, safe = REGIONAL_EVENTS["cave"][1].choices
        player = User(hp=3, scene=1)
        route = player.expedition
        route.enter_region("cave", neighbors=({1}, {0, 2}, {1}))
        route.visit(0)
        initial_hope = player.hope

        self.assertIsNotNone(choice_unavailable(player, safe, room_number=2))
        self.assertIsNone(apply_expedition_choice(player, safe, room_number=2))
        self.assertEqual((route.current_room, route.light, route.opened_rooms, player.hope),
                         (0, MAX_LIGHT, {0}, initial_hope))

        route.light = 2
        self.assertIsNotNone(choice_unavailable(player, share, room_number=1))
        self.assertIsNone(apply_expedition_choice(player, share, room_number=1))
        self.assertEqual((route.current_room, route.light, route.opened_rooms, player.hope),
                         (0, 2, {0}, initial_hope))

        route.light = 3
        self.assertIsNone(choice_unavailable(player, share, room_number=1))
        self.assertIsNotNone(apply_expedition_choice(player, share, room_number=1))
        self.assertIsNone(apply_expedition_choice(player, safe, room_number=1))
        self.assertEqual((route.current_room, route.light, route.opened_rooms, player.hope),
                         (1, 0, {0, 1}, initial_hope + 3))

    def test_miner_oil_charges_only_success_and_caps_fuel_after_arrival(self):
        _, oil, _ = REGIONAL_EVENTS["cave"][1].choices
        player = User(hp=3, money=1, scene=1)
        route = player.expedition
        route.enter_region("cave", neighbors=({1}, {0}))
        route.visit(0)
        self.assertIsNone(apply_expedition_choice(player, oil, room_number=1))
        self.assertEqual((player.money, route.light, route.opened_rooms), (1, MAX_LIGHT, {0}))
        player.money = 2
        self.assertIsNone(apply_expedition_choice(player, oil))
        self.assertEqual(player.money, 2)
        self.assertIn("등불 +1", apply_expedition_choice(player, oil, room_number=1))
        self.assertEqual((player.money, route.light, route.opened_rooms), (0, MAX_LIGHT, {0, 1}))

    def test_deer_cannot_charge_hope_or_travel_for_a_failed_relic_trade(self):
        wish = REGIONAL_EVENTS["forest"][2].choices[0]
        player = User(hp=3, scene=1)
        route = player.expedition
        route.enter_region("forest", neighbors=({1}, {0}))
        route.visit(0)
        player.hope = 1
        self.assertIsNone(apply_expedition_choice(player, wish, room_number=1))
        self.assertEqual((player.hope, player.item, route.current_room), (1, [], 0))
        player.hope = 2
        with patch("expedition_nodes.roll_relics", return_value=()):
            self.assertIsNone(apply_expedition_choice(player, wish, room_number=1))
        self.assertEqual((player.hope, route.light, route.opened_rooms), (2, MAX_LIGHT, {0}))
        self.assertIsNotNone(apply_expedition_choice(player, wish, room_number=1))
        self.assertEqual((player.hope, len(player.item), route.opened_rooms), (0, 1, {0, 1}))


if __name__ == "__main__":
    unittest.main()
