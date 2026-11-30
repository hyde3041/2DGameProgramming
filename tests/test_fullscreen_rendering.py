import sys
import unittest
from ctypes import c_ubyte, string_at
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game/code"))

import pico2d as sdl
from pixel_scale import PixelPresenter


class FullscreenRenderingTests(unittest.TestCase):
    def test_fractional_viewport_retains_detail_and_contiguous_pixel_strokes(self):
        # Scale a 32x24 game to 80x60, leaving ten physical pixels on each side.
        surface = sdl.SDL_CreateRGBSurfaceWithFormat(0, 100, 60, 32, sdl.SDL_PIXELFORMAT_RGBA32)
        self.addCleanup(sdl.SDL_FreeSurface, surface)
        renderer = sdl.SDL_CreateSoftwareRenderer(surface)
        self.addCleanup(sdl.SDL_DestroyRenderer, renderer)
        presenter = PixelPresenter(renderer, 32, 24)
        self.addCleanup(presenter.close)
        stripes = bytes((0, 0, 0, 255, 255, 255, 255, 255)) * 32
        texture = sdl.SDL_CreateTexture(renderer, sdl.SDL_PIXELFORMAT_RGBA32, sdl.SDL_TEXTUREACCESS_STATIC, 64, 1)
        self.addCleanup(sdl.SDL_DestroyTexture, texture)
        data = (c_ubyte * len(stripes)).from_buffer_copy(stripes)
        self.assertEqual(sdl.SDL_UpdateTexture(texture, None, data, len(data)), 0)

        presenter.begin_frame()
        sdl.SDL_RenderCopy(renderer, texture, None, sdl.SDL_Rect(0, 0, 32, 10))
        sdl.SDL_SetRenderDrawColor(renderer, 255, 255, 255, 255)
        for x in range(32):
            sdl.SDL_RenderFillRect(renderer, sdl.SDL_Rect(x, 12, 1, 4))
        presenter.present()

        screen = surface.contents
        image = string_at(screen.pixels, screen.pitch * screen.h)

        def red_channel(y):
            return image[y * screen.pitch:y * screen.pitch + screen.w * 4:4]

        detail = red_channel(10)[10:90]
        transitions = sum((a >= 128) != (b >= 128) for a, b in zip(detail, detail[1:]))
        self.assertGreater(transitions, 32)
        self.assertEqual(red_channel(35), bytes(10) + bytes([255]) * 80 + bytes(10))
