import sys
import unittest
from collections import deque
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game/code"))

from battle_flow_ui import ThreatCue, battle_flow_action_at, next_threat
from boss_phases import CASTLE_OVERLORD
from map import CASTLE_KNIGHT, CAVE_BAT, CAVE_MOTH, GOBLIN


class BattleFlowUITests(unittest.TestCase):
    def test_warning_groups_close_air_arrivals_at_same_gate(self):
        west, north = ((0, -2), (1, -2)), ((4, 0), (4, -1))
        pending = deque(((8, GOBLIN, 20, west), (9, CAVE_MOTH, 60, west),
                         (9.3, CAVE_BAT, 30, north), (9.8, CAVE_BAT, 30, west),
                         (10.5, CAVE_BAT, 30, west)))

        self.assertIsNone(next_threat(pending, 5.4))
        self.assertEqual(next_threat(pending, 5.5), ThreatCue(9, "air", (0, -2), 2))
        self.assertEqual(next_threat(pending, 7), ThreatCue(9, "air", (0, -2), 2))
        self.assertEqual(next_threat(pending, 9.2), ThreatCue(9.3, "air", (4, 0), 1))
        self.assertEqual(len(pending), 5)

    def test_armor_and_boss_warning_uses_scheduled_gate(self):
        north, east = ((4, 0), (4, -1)), ((9, -3), (8, -3))
        knight = (13, CASTLE_KNIGHT, 140, north)
        boss = (13, CASTLE_OVERLORD, 800, east)

        self.assertEqual(next_threat((knight,), 10), ThreatCue(13, "armor", (4, 0), 1))
        self.assertEqual(next_threat((knight, boss), 10), ThreatCue(13, "boss", (9, -3), 1))

    def test_ordinary_enemy_warning_is_limited_to_elite_opening(self):
        pending = ((8, GOBLIN, 100, ((2, -1), (3, -1))),)
        self.assertIsNone(next_threat(pending, 6))
        self.assertEqual(next_threat(pending, 6, elite=True), ThreatCue(8, "elite", (2, -1), 1))

    def test_time_control_hitboxes_do_not_intercept_route_button(self):
        self.assertEqual(battle_flow_action_at(684, 68), "pause")
        self.assertEqual(battle_flow_action_at(756, 68), "speed")
        self.assertIsNone(battle_flow_action_at(720, 33))
        self.assertIsNone(battle_flow_action_at(729, 68))


if __name__ == "__main__":
    unittest.main()
