import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game/code"))

from relic_ui import RELIC_SHOP_BUY_RECT, relic_shop_action_at, relic_shop_offer_rect
from relics import stock_relic_shop


class RelicShopTests(unittest.TestCase):
    def test_seeded_shelf_has_unique_available_items(self):
        shelf = stock_relic_shop((1, 2, 3), seeded=(15, 2, 2))
        self.assertEqual(shelf[0], 2)
        self.assertCountEqual(shelf, (1, 2, 3))

    def test_buying_map_relic_adds_one_slot_without_replacing_sold_slots(self):
        shelf = stock_relic_shop((1, 2, 3), existing=(15, 1, 2), capacity=4)
        self.assertEqual(shelf, (None, 1, 2, 3))
        reopened = stock_relic_shop((2, 3, 4), existing=shelf, capacity=4)
        self.assertEqual(reopened, (None, None, 2, 3))

    def test_empty_pool_keeps_a_sold_slot(self):
        self.assertEqual(stock_relic_shop((), existing=(1,), capacity=4), (None,))

    def test_four_slot_shelf_separates_selection_and_purchase_hitboxes(self):
        for slot in range(4):
            x, y, width, height = relic_shop_offer_rect(slot, 4)
            self.assertEqual(relic_shop_action_at(x + width // 2, y + height // 2, 4), slot)
        x, y, width, height = RELIC_SHOP_BUY_RECT
        self.assertEqual(relic_shop_action_at(x + width // 2, y + height // 2, 4), "buy")


if __name__ == "__main__":
    unittest.main()
