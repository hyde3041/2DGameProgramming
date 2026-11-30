from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game/code"))

import attack_effects
import painted_effects
from player_combat import HitEffect


class PaintedEffectTests(unittest.TestCase):
    def test_basic_and_signature_have_separate_peaks_and_aftermaths(self):
        with patch.object(painted_effects, "draw_cel") as paint:
            for awakened, cells in ((False, [2, 3]), (True, [4, 5])):
                paint.reset_mock()
                for progress in (-.1, .14, .73, 1):
                    painted_effects.draw_contact("51-typhon", 150, 80, 1, progress, awakened=awakened)
                self.assertEqual([c.args[1] for c in paint.call_args_list], cells)
                self.assertEqual(paint.call_args_list[0].args[2:4], (150, 80))

    def paint_event(self, profile, kind, time, *, on_player=False, delay=0):
        effect = HitEffect(profile, (3, 2), 1., .6, "right", kind, 2,
                           on_player=on_player, visual_delay=delay)

        def project(pos, *, elevated=False):
            return pos[0]*40, pos[1]*40 + (12 if elevated else 0), 1

        with (patch.dict(attack_effects.pico2d.open_canvas.__globals__, renderer=None),
              patch.object(attack_effects.pico2d, "SDL_SetRenderDrawBlendMode"),
              patch.object(painted_effects, "draw_cel") as draw):
            attack_effects.draw_attack_effects([], [effect], time, position_on_map=project,
                                              monster_position=lambda target: self.fail("unexpected target"))
            return draw.call_args_list

    def test_camouflage_and_wards_appear_on_caster_without_a_victim(self):
        for profile in ("46-april", "41-shining", "43-nightingale"):
            with self.subTest(profile=profile):
                calls = self.paint_event(profile, "cast", 1.07, on_player=True)
                self.assertEqual([c.args[1] for c in calls], [4])
                self.assertAlmostEqual(calls[0].args[2], 120)
                self.assertGreater(calls[0].args[3], 92)

    def test_marking_or_waiting_for_damage_does_not_draw_a_hit(self):
        for profile, kind in (("32-ascalon", "shadow-mark"), ("33-gladiia", "tidal-anchor"),
                              ("25-dream-mage", "dream-mark")):
            self.assertFalse(self.paint_event(profile, kind, 1.10))
        self.assertFalse(self.paint_event("32-ascalon", "shadow-corrosion", 1.10, delay=.20))
        self.assertTrue(self.paint_event("32-ascalon", "shadow-corrosion", 1.22, delay=.20))
