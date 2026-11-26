from ctypes import byref, c_float
from math import ceil

import pico2d as sdl


class PixelPresenter:
    """Keep the logical canvas and resample the composed frame at fractional scales."""

    def __init__(self, renderer, width, height):
        self.renderer = renderer
        self.viewport = sdl.SDL_Rect(0, 0, width, height)
        self.window_scale = c_float()
        self.frame = None
        self.enlarged = None
        self.multiplier = 0
        self.resampling = False
        self.target_supported = bool(sdl.SDL_RenderTargetSupported(renderer))
        if sdl.SDL_RenderSetLogicalSize(renderer, width, height) != 0:
            raise RuntimeError(f"Could not set logical canvas size: {sdl.SDL_GetError()!r}")
        sdl.SDL_SetHint(sdl.SDL_HINT_RENDER_SCALE_QUALITY, b"nearest")

    def _new_target(self, width, height):
        return sdl.SDL_CreateTexture(
            self.renderer, sdl.SDL_PIXELFORMAT_RGBA8888, sdl.SDL_TEXTUREACCESS_TARGET,
            width, height,
        )

    def _prepare_targets(self, multiplier):
        if self.multiplier == multiplier:
            return True
        width, height = self.viewport.w, self.viewport.h
        if not self.frame:
            self.frame = self._new_target(width, height)
        if self.enlarged:
            sdl.SDL_DestroyTexture(self.enlarged)
            self.enlarged = None
        if multiplier > 1:
            self.enlarged = self._new_target(width * multiplier, height * multiplier)
        if not self.frame or (multiplier > 1 and not self.enlarged):
            self.close()
            self.target_supported = False
            return False

        mode = sdl.SDL_ScaleModeNearest if self.enlarged else sdl.SDL_ScaleModeLinear
        sdl.SDL_SetTextureScaleMode(self.frame, mode)
        if self.enlarged:
            sdl.SDL_SetTextureScaleMode(self.enlarged, sdl.SDL_ScaleModeLinear)
        self.multiplier = multiplier
        return True

    def _clear(self):
        sdl.SDL_SetRenderDrawColor(self.renderer, 0, 0, 0, 255)
        sdl.SDL_RenderClear(self.renderer)

    def begin_frame(self):
        sdl.SDL_RenderGetScale(self.renderer, byref(self.window_scale), None)
        scale = self.window_scale.value
        self.resampling = (
            self.target_supported
            and scale > 0
            and not scale.is_integer()
            and self._prepare_targets(ceil(scale))
            and sdl.SDL_SetRenderTarget(self.renderer, self.frame) == 0
        )
        self._clear()

    def present(self):
        if self.resampling:
            displayed = self.frame
            # Nearest integer enlargement limits the final linear filter to pixel edges.
            if self.enlarged and sdl.SDL_SetRenderTarget(self.renderer, self.enlarged) == 0:
                sdl.SDL_RenderCopy(self.renderer, self.frame, None, None)
                displayed = self.enlarged
            # Restore SDL's window viewport and mouse mapping before polling events.
            sdl.SDL_SetRenderTarget(self.renderer, None)
            self._clear()
            sdl.SDL_RenderCopy(self.renderer, displayed, None, self.viewport)
        sdl.SDL_RenderPresent(self.renderer)

    def close(self):
        if self.resampling:
            sdl.SDL_SetRenderTarget(self.renderer, None)
            self.resampling = False
        if self.enlarged:
            sdl.SDL_DestroyTexture(self.enlarged)
            self.enlarged = None
        if self.frame:
            sdl.SDL_DestroyTexture(self.frame)
            self.frame = None
        self.multiplier = 0
