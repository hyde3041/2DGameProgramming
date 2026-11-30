"""Cached lantern light over the battle world, in the native game viewport."""

from ctypes import c_ubyte
from math import ceil, hypot

import pico2d as sdl

from expedition_fortune import MAX_LIGHT


_STEP = 4  # The light changes slowly over space; SDL interpolates between samples.
_RX, _RY = 32, 28  # About two battlefield tiles in each direction.


def _lamp_sample(x, y):
    t = max(0., min(1., (hypot(x / _RX, y / _RY) - .38) / .62))
    return round(255 * t * t * (3 - 2 * t))


_LAMP = tuple(bytes(_lamp_sample(x, y) for x in range(-_RX, _RX + 1))
              for y in range(-_RY, _RY + 1))


def _overlay_pixel(shade):
    # Crossfade a faint amber wash in the pool into an opaque blue-black shadow.
    warm = 14 * (1 - shade / 255)
    alpha = shade + warm
    rgb = tuple(round((lit * warm + dark * shade) / alpha)
                for lit, dark in zip((247, 181, 106), (3, 6, 11)))
    return (*rgb, round(alpha))


_CHANNELS = tuple(bytes(channel) for channel in zip(*map(_overlay_pixel, range(256))))


def _light_map(width, height, centers):
    shade = bytearray([255]) * (width * height)
    for cx, cy in centers:
        left, top = cx - _RX, cy - _RY
        first, last = max(0, -left), min(2 * _RX + 1, width - left)
        for y in range(max(0, top), min(height, cy + _RY + 1)):
            row_start = y * width + left
            row = _LAMP[y - top]
            for dx in range(first, last):
                i = row_start + dx
                shade[i] = (shade[i] * row[dx] + 127) // 255
    rgba = bytearray(4 * len(shade))
    for offset, channel in enumerate(_CHANNELS):
        rgba[offset::4] = shade.translate(channel)
    return rgba


class BattleLighting:
    def __init__(self, renderer, width, height):
        self.renderer = renderer
        self.viewport = sdl.SDL_Rect(0, 0, width, height)
        self.width, self.height = ceil(width / _STEP), ceil(height / _STEP)
        self.texture = None
        self.centers = None

    def draw(self, light, feet):
        """Draw over the world before the HUD. Feet are (x, y), origin bottom left."""
        if light >= MAX_LIGHT:
            return
        if self.texture is None:
            self.texture = sdl.SDL_CreateTexture(
                self.renderer, sdl.SDL_PIXELFORMAT_RGBA32, sdl.SDL_TEXTUREACCESS_STREAMING,
                self.width, self.height)
            if not self.texture:
                raise RuntimeError(f"Cannot create lantern texture: {sdl.SDL_GetError()!r}")
            sdl.SDL_SetTextureBlendMode(self.texture, sdl.SDL_BLENDMODE_BLEND)
            sdl.SDL_SetTextureScaleMode(self.texture, sdl.SDL_ScaleModeLinear)

        # Raise the light from the tile to the body so heads and weapons stay readable.
        centers = tuple(sorted({(round(x / _STEP), round((self.viewport.h - 1 - y - 24) / _STEP))
                                for x, y in feet}))
        if centers != self.centers:
            rgba = _light_map(self.width, self.height, centers)
            pixels = (c_ubyte * len(rgba)).from_buffer(rgba)
            if sdl.SDL_UpdateTexture(self.texture, None, pixels, self.width * 4) != 0:
                raise RuntimeError(f"Cannot upload lantern texture: {sdl.SDL_GetError()!r}")
            self.centers = centers
        opacity = round(252 * (1 - max(0, light) / MAX_LIGHT))
        sdl.SDL_SetTextureAlphaMod(self.texture, opacity)
        sdl.SDL_RenderCopy(self.renderer, self.texture, None, self.viewport)

    def close(self):
        if self.texture:
            sdl.SDL_DestroyTexture(self.texture)
            self.texture = None
            self.centers = None
