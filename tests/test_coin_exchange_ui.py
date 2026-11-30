import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game/code"))

import coin_exchange_ui as exchange
import fortune_ui
from expedition_fortune import COIN_POOL, PURSE_SIZE


class CoinExchangeUiTests(unittest.TestCase):
    def test_all_six_cards_and_confirm_have_separate_hit_targets(self):
        for index, y in enumerate((180, 305, 427)):
            self.assertEqual(exchange.exchange_action_at(52, y), ("out", index))
            self.assertEqual(exchange.exchange_action_at(685, y), ("in", index))
            self.assertEqual(exchange.exchange_action_at(400, y), (None, None))
        self.assertEqual(exchange.exchange_action_at(665, 548), ("confirm", None))
        self.assertEqual(exchange.exchange_action_at(220, 245), (None, None))

    def test_new_faces_use_ten_purse_slots_and_have_separate_glyphs(self):
        purse = tuple(reversed(COIN_POOL[-PURSE_SIZE:]))
        hand = (purse[-1], purse[3], purse[4])
        slots = fortune_ui._toss_slots(hand, purse)
        self.assertEqual(len(slots), PURSE_SIZE)
        for slot, candidate in zip(slots, purse):
            self.assertEqual(slot[2] is not None, candidate in hand)
        self.assertEqual([face for _, _, face in slots if face], [coin for coin in purse if coin in hand])
        glyphs = [fortune_ui._minted_face(coin.symbol) for coin in COIN_POOL]
        self.assertEqual(len(set(glyphs)), len(COIN_POOL))

    def test_bargains_show_their_reward_and_cost_as_distinct_lines(self):
        with patch.object(fortune_ui, "text_width", side_effect=lambda font, line: len(line) * 12):
            for coin in (coin for coin in COIN_POOL if coin.bargain):
                plus, minus = coin.description.split(" / ")
                with self.subTest(coin=coin.id):
                    self.assertEqual(fortune_ui.coin_polarity(coin)[:2], ("±", "양날"))
                    lines = fortune_ui.coin_effect_lines(coin, None, 1500)
                    self.assertEqual([text for text, _ in lines], [f"이득 {plus}", f"대가 {minus}"])
                    self.assertNotEqual(lines[0][1], lines[1][1])
