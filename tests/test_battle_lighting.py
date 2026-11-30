import sys
import unittest
from ctypes import c_ubyte
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game/code"))

import pico2d as sdl
from battle_lighting import BattleLighting
from expedition_fortune import MAX_LIGHT


class BattleLightingTests(unittest.TestCase):
    def setUp(self):
        # A real software render target also exercises SDL blending without opening a window.
        self.surface = sdl.SDL_CreateRGBSurfaceWithFormat(0, 640, 400, 32, sdl.SDL_PIXELFORMAT_RGBA32)
        self.addCleanup(sdl.SDL_FreeSurface, self.surface)
        self.renderer = sdl.SDL_CreateSoftwareRenderer(self.surface)
        self.addCleanup(sdl.SDL_DestroyRenderer, self.renderer)
        self.lights = BattleLighting(self.renderer, 640, 400)
        self.addCleanup(self.lights.close)

    def frame(self, fuel, feet=()):
        sdl.SDL_SetRenderDrawColor(self.renderer, 200, 190, 180, 255)
        sdl.SDL_RenderClear(self.renderer)
        self.lights.draw(fuel, feet)

    def rgb(self, x, y):
        pixel = (c_ubyte * 4)()
        result = sdl.SDL_RenderReadPixels(self.renderer, sdl.SDL_Rect(x, y, 1, 1),
                                          sdl.SDL_PIXELFORMAT_RGBA32, pixel, 4)
        self.assertEqual(result, 0)
        return tuple(pixel[:3])

    def test_unlit_world_dims_at_each_fuel_level(self):
        values = []
        for fuel in range(MAX_LIGHT, -1, -1):
            self.frame(fuel)
            values.append(self.rgb(30, 40))
        self.assertEqual(values[0], (200, 190, 180))
        self.assertTrue(all(a[0] > b[0] for a, b in zip(values, values[1:])))
        self.assertLess(max(values[-1]), 18)

    def test_light_follows_feet_reveals_face_and_merges_with_a_neighbor(self):
        ally, neighbor = (240, 210), (400, 210)
        self.frame(0, [ally])
        self.assertGreater(self.rgb(240, 190)[0], 190)  # Feet in SDL coordinates
        self.assertGreater(self.rgb(240, 140)[0], 190)  # Face
        self.assertLess(self.rgb(240, 340)[0], 18)
        between = self.rgb(320, 167)[0]
        self.assertTrue(20 < between < 190)
        self.frame(0, [ally, neighbor])
        self.assertGreater(self.rgb(320, 167)[0], between)
        self.frame(0, [neighbor])
        self.assertLess(self.rgb(240, 190)[0], 18)

    def test_only_placement_changes_upload_the_light_map(self):
        allies = [(240, 210), (400, 210)]
        with patch.object(sdl, "SDL_UpdateTexture", wraps=sdl.SDL_UpdateTexture) as upload:
            self.frame(MAX_LIGHT, allies)
            self.assertEqual(upload.call_count, 0)
            self.frame(4, allies)
            self.frame(0, reversed(allies))
            self.assertEqual(upload.call_count, 1)
            self.frame(0, allies[:1])
            self.assertEqual(upload.call_count, 2)
