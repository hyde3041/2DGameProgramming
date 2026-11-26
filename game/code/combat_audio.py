"""Play short combat cues from the same events and clock as the battle animation."""

from pathlib import Path
from time import monotonic

import pico2d

from character_skills import CHARACTER_SKILLS, character_skill
from player_combat import PROJECTILE_SPEEDS
from skill_motion import DAWN_CAST_RELEASE, skill_cast_duration


_SOUND_DIRECTORY = Path(__file__).resolve().parents[1] / "asset/audio/combat"

_THUNDER_FOLLOW_UP = "23-thunder-fist-skill2-follow-up"


def _sound_bank():
    # Volume (SDL's 0–128 scale), minimum repeat interval, then mix priority.
    sounds = {f"{profile}-hit": (62, .095, 3) for profile in CHARACTER_SKILLS}
    sounds.update({f"{profile}-launch": (52, .115, 4) for profile in PROJECTILE_SPEEDS})
    for profile, skills in CHARACTER_SKILLS.items():
        for slot, skill in enumerate(skills, start=1):
            priority = 1 if slot == 2 else 2
            volume = 68 if slot == 2 else 66
            repeat = .075 if skill.effect == "white-storm" else .105
            sounds[f"{profile}-skill{slot}"] = (volume, repeat, priority)
    sounds[_THUNDER_FOLLOW_UP] = (79, .09, 0)
    return sounds


_VOICES = _sound_bank()


def _effect_cue(effect):
    slot = effect.skill_slot
    if slot is None:
        return (f"{effect.profile}-hit", effect.started_at) if effect.kind == "hit" else None
    skill = character_skill(effect.profile, slot)
    if skill is None:
        return None
    sound = f"{effect.profile}-skill{slot}"
    if skill.effect == "thunder-forms" and effect.follow_up:
        sound = _THUNDER_FOLLOW_UP
    when = effect.started_at + effect.visual_delay
    if effect.kind == "cast":
        if skill.effect == "dawn-cleave":
            when += DAWN_CAST_RELEASE * skill_cast_duration("dawn-cleave")
        elif skill.effect in ("sun-wheel", "chain-surge", "ash-judgment", "flame-twilight"):
            when += .10  # Opening stance, before the first enhanced hit.
        else:
            return None  # Healing, impact and defense events already carry the skill's sound.
    elif effect.kind == "dawn-cleave":
        return None  # The caster's sweep emits one sound for all targets.
    return sound, when


class CombatAudio:
    """Observe combat events once, even when several targets share the same hit."""

    def __init__(self):
        self._chunks = {}
        self._channels = set()
        self._session = None
        self._now = None
        self._observed = {}
        self._pending = set()
        self._last_played = {}
        if pico2d.Mix_QuerySpec(None, None, None):
            self._load_sounds()

    def _load_sounds(self):
        for sound, (volume, _, _) in _VOICES.items():
            path = _SOUND_DIRECTORY / f"{sound}.wav"
            chunk = pico2d.Mix_LoadWAV(str(path).encode("utf-8"))
            if chunk:
                pico2d.Mix_VolumeChunk(chunk, volume)
                self._chunks[sound] = chunk

    def _play(self, sound):
        chunk = self._chunks.get(sound)
        if not chunk:
            return False
        self._channels = {channel for channel in self._channels if pico2d.Mix_Playing(channel)}
        if len(self._channels) >= 6:
            return False
        channel = pico2d.Mix_PlayChannel(-1, chunk, 0)
        if channel < 0:
            return False
        self._channels.add(channel)
        return True

    def leave_combat(self):
        """Forget pending cues while allowing a short already-playing hit to finish."""
        self._session = None
        self._now = None
        self._observed.clear()
        self._pending.clear()
        self._last_played.clear()

    def finish_combat(self):
        if self._now is not None:
            # A delayed impact can finish the fight before its animation is displayed.
            last_hit = min((cue for cue in self._pending
                            if cue[0] in ("1-guardian-skill2", "23-thunder-fist-skill2", _THUNDER_FOLLOW_UP)
                            and 0 < cue[1] - self._now <= .35),
                           key=lambda cue: cue[1], default=None)
            if last_hit is not None:
                self._play(last_hit[0])
        self.leave_combat()

    def close(self):
        self.leave_combat()
        for channel in self._channels:
            pico2d.Mix_HaltChannel(channel)
        self._channels.clear()
        for chunk in self._chunks.values():
            pico2d.Mix_FreeChunk(chunk)
        self._chunks.clear()

    def update(self, combat, now, *, session=None):
        if not self._chunks:
            return
        session = combat if session is None else session
        if session is not self._session or (self._now is not None and now < self._now):
            self.leave_combat()
            self._session = session
        self._now = now

        for effect in combat.effects:
            if id(effect) not in self._observed and (cue := _effect_cue(effect)) is not None:
                if cue[0] in self._chunks:
                    self._pending.add(cue)
        for shot in combat.projectiles:
            if id(shot) not in self._observed:
                sound = f"{shot.profile}-launch"
                if sound in self._chunks:
                    self._pending.add((sound, now if shot.launched_at is None else shot.launched_at))
        # Keep object references while active so Python cannot reuse a player's previous event ID.
        self._observed = {id(event): event for event in (*combat.effects, *combat.projectiles)}

        due = [cue for cue in self._pending if cue[1] <= now + 1e-9]
        if not due:
            return
        wall_time = monotonic()
        budget = 3
        for sound, when in sorted(due, key=lambda cue: (_VOICES[cue[0]][2], cue[1], cue[0])):
            _, gap, _ = _VOICES[sound]
            expired = now - when > .18
            duplicate = wall_time - self._last_played.get(sound, float("-inf")) < gap
            if expired or duplicate:
                self._pending.remove((sound, when))
            elif budget and self._play(sound):
                self._pending.remove((sound, when))
                self._last_played[sound] = wall_time
                budget -= 1
