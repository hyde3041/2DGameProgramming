import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game/code"))

import fortune_ui
from expedition_fortune import COIN_POOL


class FortuneTossTests(unittest.TestCase):
    def render_frame(self, coins, elapsed):
        tokens = []
        cards = []

        def token(symbol, cx, cy, scale=1, **kwargs):
            tokens.append((symbol, cx, cy, scale))

        def card(coin, cx, *args, **kwargs):
            cards.append((coin, cx))

        with patch.multiple(fortune_ui, _horizon=Mock(), draw_ui_rect=Mock(),
                            draw_centered_text=Mock(), text_width=lambda font, text: len(text) * 8,
                            draw_fortune_coin=token, _draw_revealed_card=card):
            fortune_ui.draw_coin_draw("cave", coins, (Mock(), Mock(), Mock()), (0, 0), elapsed)
        return tokens, cards

    def test_ten_backs_land_as_the_drawn_hand_and_seven_tails(self):
        for hand in (COIN_POOL[:3], (COIN_POOL[-1], COIN_POOL[1], COIN_POOL[5])):
            with self.subTest(symbols=[coin.symbol for coin in hand]):
                initial, cards = self.render_frame(hand, None)
                self.assertEqual([symbol for symbol, *_ in initial], ["back"] * 10)
                self.assertEqual(len({(cx, cy) for _, cx, cy, _ in initial}), 10)
                self.assertFalse(cards)

                settled_at = (fortune_ui.LAND_SECONDS + fortune_ui.FOCUS_START) / 2
                settled, cards = self.render_frame(hand, settled_at)
                self.assertCountEqual([symbol for symbol, *_ in settled],
                                      ["back"] * 7 + [coin.symbol for coin in hand])
                self.assertEqual(len({(cx, cy) for _, cx, cy, _ in settled}), 10)
                self.assertFalse(cards)
                self.assertEqual(self.render_frame(hand, settled_at)[0], settled)

    def test_every_coin_leaves_its_resting_position_during_the_toss(self):
        hand = COIN_POOL[:3]
        initial, _ = self.render_frame(hand, None)
        stationary = {(cx, cy) for _, cx, cy, _ in initial}
        for step in range(1, 8):
            airborne, cards = self.render_frame(hand, fortune_ui.LAND_SECONDS * step / 8)
            self.assertEqual(len(airborne), 10)
            self.assertFalse(cards)
            stationary.intersection_update((cx, cy) for _, cx, cy, _ in airborne)
        self.assertFalse(stationary)

    def test_three_heads_grow_and_match_their_own_effect_cards(self):
        hand = (COIN_POOL[7], COIN_POOL[0], COIN_POOL[4])
        settled_at = (fortune_ui.LAND_SECONDS + fortune_ui.FOCUS_START) / 2
        landed, _ = self.render_frame(hand, settled_at)
        initial_scales = {symbol: size for symbol, _, _, size in landed}
        mid_zoom, mid_cards = self.render_frame(hand, (fortune_ui.FOCUS_START + fortune_ui.FLIP_SECONDS) / 2)
        mid_scales = {symbol: size for symbol, _, _, size in mid_zoom}
        self.assertFalse(mid_cards)

        focused, cards = self.render_frame(hand, fortune_ui.FLIP_SECONDS + 1)
        heads = [token for token in focused if token[0] != "back"]
        self.assertCountEqual([symbol for symbol, *_ in heads], [coin.symbol for coin in hand])
        centers = {symbol: cx for symbol, cx, _, _ in heads}
        self.assertCountEqual(cards, [(coin, centers[coin.symbol]) for coin in hand])
        for symbol, _, _, size in heads:
            self.assertLess(initial_scales[symbol], mid_scales[symbol])
            self.assertLess(mid_scales[symbol], size)

    def test_buttons_wait_until_zoom_finishes(self):
        button_x, button_y = 400, 523
        self.assertEqual(fortune_ui.coin_action(None), "draw")
        self.assertEqual(fortune_ui.coin_action_at(button_x, button_y, None), "draw")
        for when in (0, fortune_ui.LAND_SECONDS, fortune_ui.FOCUS_START, fortune_ui.FLIP_SECONDS - .001):
            with self.subTest(when=when):
                self.assertIsNone(fortune_ui.coin_action(when))
                self.assertIsNone(fortune_ui.coin_action_at(button_x, button_y, when))
        self.assertEqual(fortune_ui.coin_action(fortune_ui.FLIP_SECONDS), "continue")
        self.assertEqual(fortune_ui.coin_action_at(button_x, button_y, fortune_ui.FLIP_SECONDS), "continue")
        self.assertIsNone(fortune_ui.coin_action_at(0, 0, fortune_ui.FLIP_SECONDS))
