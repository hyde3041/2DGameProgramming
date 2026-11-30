"""Shared drawing helpers for screen-space controls."""

from ctypes import byref, c_int

import pico2d


def rect_contains(rect, x, y):
    left, top, width, height = rect
    return left <= x < left + width and top <= y < top + height


def draw_room_art(image, rect, *, panel=0, panels=1):
    """Fill a screen-space frame with a centered crop of one illustrated panel."""
    left, top, width, height = rect
    start = image.w * panel // panels
    source_width = image.w * (panel + 1) // panels - start
    crop_w = min(source_width, round(image.h * width / height))
    crop_h = min(image.h, round(source_width * height / width))
    image.clip_draw(start + (source_width - crop_w) // 2, (image.h - crop_h) // 2, crop_w, crop_h,
                    left + width // 2, pico2d.get_canvas_height() - top - height // 2, width, height)


def draw_ui_rect(rect, color, *, filled=True):
    renderer = pico2d.open_canvas.__globals__["renderer"]
    pico2d.SDL_SetRenderDrawBlendMode(renderer, pico2d.SDL_BLENDMODE_BLEND)
    pico2d.SDL_SetRenderDrawColor(renderer, *color)
    area = pico2d.SDL_Rect(*(int(value) for value in rect))
    draw = pico2d.SDL_RenderFillRect if filled else pico2d.SDL_RenderDrawRect
    draw(renderer, area)


def draw_pixel_glyph(rows, left, top, color, *, scale=2):
    pixels = [pico2d.SDL_Rect(left + column * scale, top + row * scale, scale, scale)
              for row, line in enumerate(rows) for column, pixel in enumerate(line) if pixel == "#"]
    if pixels:
        renderer = pico2d.open_canvas.__globals__["renderer"]
        pico2d.SDL_SetRenderDrawColor(renderer, *color, 255)
        pico2d.SDL_RenderFillRects(renderer, (pico2d.SDL_Rect * len(pixels))(*pixels), len(pixels))


def text_width(font, text):
    width = c_int()
    pico2d.TTF_SizeUTF8(font.font, text.encode("utf-8"), byref(width), None)
    return width.value


def draw_centered_text(font, text, x, top, color):
    font.draw(x - text_width(font, text) // 2, pico2d.get_canvas_height() - 1 - top, text, color)
