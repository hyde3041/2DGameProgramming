from ctypes import byref, c_float
from math import ceil, isclose

import pico2d as sdl


class PixelPresenter:
    """Draw into the physical viewport using the game's logical layout and input coordinates."""

    def __init__(self, renderer, width, height):
        self.renderer = renderer
        self.width, self.height = width, height
        self.frame = None
        self.frame_scale = 0
        self.composing = False
        self.supports_targets = bool(sdl.SDL_RenderTargetSupported(renderer))
        sdl.SDL_SetHint(sdl.SDL_HINT_RENDER_SCALE_QUALITY, b"nearest")
        if sdl.SDL_RenderSetLogicalSize(renderer, width, height) != 0:
            raise RuntimeError(f"Could not set logical canvas size: {sdl.SDL_GetError()!r}")

    def _clear(self):
        sdl.SDL_SetRenderDrawColor(self.renderer, 0, 0, 0, 255)
        sdl.SDL_RenderClear(self.renderer)

    def begin_frame(self):
        scale = c_float()
        sdl.SDL_RenderGetScale(self.renderer, byref(scale), None)
        # Contiguous one-pixel strokes must share an edge even at e.g. 2.4x.
        # Draw them on the next whole-pixel grid, then sample that grid once.
        factor = 0
        if self.supports_targets and scale.value > 0 and not isclose(scale.value, round(scale.value), abs_tol=1e-5):
            factor = ceil(scale.value)
        if factor != self.frame_scale:
            self.close()
            self.frame_scale = factor
            if factor:
                self.frame = sdl.SDL_CreateTexture(
                    self.renderer, sdl.SDL_PIXELFORMAT_RGBA8888, sdl.SDL_TEXTUREACCESS_TARGET,
                    self.width * factor, self.height * factor,
                )
                if self.frame:
                    sdl.SDL_SetTextureScaleMode(self.frame, sdl.SDL_ScaleModeLinear)
        if self.frame and sdl.SDL_SetRenderTarget(self.renderer, self.frame) == 0:
            # SDL resets a texture target's viewport to its full pixel dimensions.
            sdl.SDL_RenderSetScale(self.renderer, factor, factor)
            self.composing = True
        self._clear()

    def present(self):
        if self.composing:
            sdl.SDL_SetRenderTarget(self.renderer, None)
            self.composing = False
            self._clear()
            dest = sdl.SDL_Rect(0, 0, self.width, self.height)
            sdl.SDL_RenderCopy(self.renderer, self.frame, None, dest)
        sdl.SDL_RenderPresent(self.renderer)

    def close(self):
        if self.composing:
            sdl.SDL_SetRenderTarget(self.renderer, None)
            self.composing = False
        if self.frame:
            sdl.SDL_DestroyTexture(self.frame)
            self.frame = None
        self.frame_scale = 0
