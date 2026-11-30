import sys
import unittest
from collections import defaultdict
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game/code"))

import operation_preview_ui as preview
import enemy_route_ui as routes


class OperationPreviewProjectionTests(unittest.TestCase):
    def test_lanes_use_the_same_half_scale_as_the_map_art(self):
        first, second = (0, 0), (1, 0)
        cells = {first: {"canvas_center": (96, 160)}, second: {"canvas_center": (164, 162)}}
        schedule = ((0, "goblin-scout", 30, [first, second]),)

        with (patch.object(preview, "get_canvas_width", return_value=800),
              patch.object(preview, "get_canvas_height", return_value=600),
              patch.object(preview.dungeon, "battle_cells", cells),
              patch.object(preview, "prepare_enemy_lanes") as draw_lanes):
            preview.prepare_operation_lanes(schedule)

        left, top, width, height = preview._MAP_RECT
        self.assertEqual((width, height), (400, 300))
        paths, projected = draw_lanes.call_args.args
        self.assertEqual(paths, ((first, second),))
        self.assertEqual(projected[first]["canvas_center"], (left + 48, top + 80))
        self.assertEqual(projected[second]["canvas_center"], (left + 82, top + 81))

    def test_short_cave_edges_keep_dashes_on_both_sides_of_the_arrow(self):
        for distance in (23.5, 24.5, 25.6):
            for dx, dy in ((0, 1), (0, -1), (1, 0), (-1, 0)):
                with self.subTest(distance=distance, direction=(dx, dy)):
                    batches = defaultdict(set)
                    color = routes._LANE_COLORS[0]
                    routes._edge(batches, (40, 40), (40 + dx * distance, 40 + dy * distance),
                                 color, opposite=False)
                    for along in (5, 18):
                        self.assertIn((40 + dx * along, 40 + dy * along), batches[color])


if __name__ == "__main__":
    unittest.main()
