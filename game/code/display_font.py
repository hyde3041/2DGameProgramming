"""Rasterize UI text at the display density while keeping the game's layout metrics."""

from collections import OrderedDict
from ctypes import byref, c_float, c_int

import pico2d


class DisplayFont:
    def __init__(self, path, size):
        self.path = str(path).encode("utf-8")
        self.size = size
        self.font = pico2d.TTF_OpenFont(self.path, size)
        if not self.font:
            raise OSError(f"Could not load font {path}")
        self._raster_font = self.font
        self._raster_size = size
        self._labels = OrderedDict()
        self._cached_pixels = 0

    def _clear_labels(self):
        for texture, _, _, _ in self._labels.values():
            pico2d.SDL_DestroyTexture(texture)
        self._labels.clear()
        self._cached_pixels = 0

    def _match_display(self, renderer):
        x_scale, y_scale = c_float(), c_float()
        pico2d.SDL_RenderGetScale(renderer, byref(x_scale), byref(y_scale))
        point_size = max(1, round(self.size * max(x_scale.value, y_scale.value)))
        if point_size == self._raster_size:
            return
        font = self.font if point_size == self.size else pico2d.TTF_OpenFont(self.path, point_size)
        if not font:
            return
        self._clear_labels()
        if self._raster_size != self.size:
            pico2d.TTF_CloseFont(self._raster_font)
        self._raster_font = font
        self._raster_size = point_size

    def _render_label(self, renderer, text):
        encoded = text.encode("utf-8")
        surface = pico2d.TTF_RenderUTF8_Blended(
            self._raster_font, encoded, pico2d.SDL_Color(255, 255, 255, 255),
        )
        if not surface:
            return None
        width, height = surface.contents.w, surface.contents.h
        texture = pico2d.SDL_CreateTextureFromSurface(renderer, surface)
        pico2d.SDL_FreeSurface(surface)
        if not texture:
            return None
        pico2d.SDL_SetTextureScaleMode(texture, pico2d.SDL_ScaleModeLinear)
        pixels = width * height
        if self._raster_size != self.size:
            logical_w, logical_h = c_int(), c_int()
            pico2d.TTF_SizeUTF8(self.font, encoded, byref(logical_w), byref(logical_h))
            width, height = logical_w.value, logical_h.value
        self._cached_pixels += pixels
        self._labels[text] = texture, width, height, pixels
        return self._labels[text]

    def draw_label(self, renderer, text, x, y, color, alpha=255, *, centered=False):
        """Draw at a top-origin vertical center, including translucent reward labels."""
        if not text or alpha <= 0:
            return
        self._match_display(renderer)
        label = self._labels.get(text)
        if label is None:
            label = self._render_label(renderer, text)
            if label is None:
                return
        else:
            self._labels.move_to_end(text)
        texture, width, height, _ = label
        left = x - width // 2 if centered else x
        destination = pico2d.SDL_Rect(int(left), int(y - height / 2), width, height)
        pico2d.SDL_SetTextureColorMod(texture, *color[:3])
        pico2d.SDL_SetTextureAlphaMod(texture, alpha)
        pico2d.SDL_RenderCopy(renderer, texture, None, destination)
        # Live HP/cost strings change continually. Bound GPU memory at every resolution.
        while len(self._labels) > 128 or self._cached_pixels > 2 * 1024 * 1024:
            _, (old_texture, _, _, pixels) = self._labels.popitem(last=False)
            pico2d.SDL_DestroyTexture(old_texture)
            self._cached_pixels -= pixels

    def draw(self, x, y, text, color=(0, 0, 0)):
        renderer = pico2d.open_canvas.__globals__["renderer"]
        self.draw_label(renderer, text, x, pico2d.get_canvas_height() - y, color)

    def close(self):
        self._clear_labels()
        if self._raster_font and self._raster_size != self.size:
            pico2d.TTF_CloseFont(self._raster_font)
        if self.font:
            pico2d.TTF_CloseFont(self.font)
        self._raster_font = self.font = None


def load_ui_font(path, size):
    return DisplayFont(path, size)
