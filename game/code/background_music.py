"""Loop and fade scene music on SDL_mixer's channel separate from combat effects."""

from pathlib import Path

import pico2d


_MUSIC_DIRECTORY = Path(__file__).resolve().parents[1] / "asset/audio/music"
_VOLUMES = {"route": 42, "battle": 29, "boss": 32}
_PRACTICE_VOLUME = 19
_FADE_OUT_MS = 200
_FADE_IN_MS = 330


class BackgroundMusic:
    def __init__(self):
        self._tracks = {}
        self._current = None
        self._volume = None
        self._fading_out = False
        if pico2d.Mix_QuerySpec(None, None, None):
            for track in _VOLUMES:
                path = _MUSIC_DIRECTORY / f"{track}.wav"
                handle = pico2d.Mix_LoadMUS(str(path).encode("utf-8"))
                if handle:
                    self._tracks[track] = handle

    def update(self, track, *, practice=False):
        if not self._tracks:
            return
        requested = track if track in self._tracks else "route" if "route" in self._tracks else None

        if self._fading_out:
            if pico2d.Mix_PlayingMusic():
                return
            self._fading_out = False
            self._current = None

        if self._current is not None and not pico2d.Mix_PlayingMusic():
            self._current = None
        if self._current is not None and self._current != requested:
            if pico2d.Mix_FadeOutMusic(_FADE_OUT_MS):
                self._fading_out = True
                return
            self._current = None
        if requested is None:
            return

        volume = _PRACTICE_VOLUME if practice else _VOLUMES[requested]
        if volume != self._volume:
            pico2d.Mix_VolumeMusic(volume)
            self._volume = volume
        if self._current is None and pico2d.Mix_FadeInMusic(self._tracks[requested], -1, _FADE_IN_MS) == 0:
            self._current = requested

    def close(self):
        if self._tracks:
            pico2d.Mix_HaltMusic()
        for track in self._tracks.values():
            pico2d.Mix_FreeMusic(track)
        self._tracks.clear()
        self._current = None
        self._volume = None
        self._fading_out = False
