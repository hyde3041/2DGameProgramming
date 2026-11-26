"""Shared drawing helpers for screen-space controls."""

from ctypes import byref, c_int

import pico2d


def rect_contains(rect, x, y):
    left, top, width, height = rect
    return left <= x < left + width and top <= y < top + height


def draw_ui_rect(rect, color, *, filled=True):
    renderer = pico2d.open_canvas.__globals__["renderer"]
    pico2d.SDL_SetRenderDrawBlendMode(renderer, pico2d.SDL_BLENDMODE_BLEND)
    pico2d.SDL_SetRenderDrawColor(renderer, *color)
    area = pico2d.SDL_Rect(*(int(value) for value in rect))
    draw = pico2d.SDL_RenderFillRect if filled else pico2d.SDL_RenderDrawRect
    draw(renderer, area)


def text_width(font, text):
    width = c_int()
    pico2d.TTF_SizeUTF8(font.font, text.encode("utf-8"), byref(width), None)
    return width.value


def draw_centered_text(font, text, x, top, color):
    font.draw(x - text_width(font, text) // 2, pico2d.get_canvas_height() - 1 - top, text, color)
