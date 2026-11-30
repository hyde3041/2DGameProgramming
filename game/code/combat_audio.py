"""Play short combat cues from the same events and clock as the battle animation."""

from pathlib import Path
from time import monotonic

import pico2d

from character import HEALER_PROFILES, PURE_MEDICS
from character_skills import CHARACTER_SKILLS, MEDIC_SIGNATURES, character_skill
from player_combat import PROJECTILE_SPEEDS
from skill_motion import DAWN_CAST_RELEASE, skill_cast_duration


_SOUND_DIRECTORY = Path(__file__).resolve().parents[1] / "asset/audio/combat"

_THUNDER_FOLLOW_UP = "23-thunder-fist-skill2-follow-up"
_DREAM_SEED_SOUND = "25-dream-mage-skill2-seed"
_DRONE_LAUNCH = "29-beacon-mage-skill2-launch"
_QUILL_DISPEL = "30-elegy-mage-dispel"
_TRAP_ARM = "36-dorothy-skill2-arm"
_DRAGON_SUMMON = "37-ling-skill2-summon"
_DRAGON_BITE = "37-ling-skill2-bite"
_LANTERN_CLEANSE = "42-lumen-skill2-cleanse"
_LIFE_BURN = "44-reed-flame-skill2-burn"
_LIFE_BURST = "44-reed-flame-skill2-burst"
_SNIPER_SALVOS = {"48-fiammetta", "51-typhon"}
_COMBAT_CHANNEL_LIMIT = 6
_ACTION_VOLUMES = {"deploy": 76, "retreat": 66, "defense-lost": 70, "ui-click": 52, "reward-pickup": 74}


def _sound_bank():
    # Volume (SDL's 0–128 scale), minimum repeat interval, then mix priority.
    sounds = {f"{profile}-hit": (58, .095, 3) for profile in CHARACTER_SKILLS if profile not in PURE_MEDICS}
    sounds.update({f"{profile}-launch": (44, .115, 4) for profile in PROJECTILE_SPEEDS})
    sounds.update({f"{profile}-basic-heal": (52, .13, 3) for profile in HEALER_PROFILES})
    for profile, skills in CHARACTER_SKILLS.items():
        for slot, skill in enumerate(skills, start=1):
            priority = 1 if slot == 2 else 2
            volume = 64 if slot == 2 else 60
            repeat = .075 if skill.effect == "white-storm" else .105
            sounds[f"{profile}-skill{slot}"] = (volume, repeat, priority)
            if skill.effect == "shot":
                sounds[f"{profile}-skill{slot}-launch"] = (50, .115, 4)
    sounds[_THUNDER_FOLLOW_UP] = (68, .09, 0)
    sounds[_DREAM_SEED_SOUND] = (53, .105, 1)
    sounds[_DRONE_LAUNCH] = (49, .115, 3)
    sounds[_QUILL_DISPEL] = (55, .115, 2)
    sounds[_TRAP_ARM] = (49, .15, 2)
    sounds[_DRAGON_SUMMON] = (61, .15, 1)
    sounds[_DRAGON_BITE] = (50, .12, 3)
    sounds[_LANTERN_CLEANSE] = (58, .15, 1)
    sounds[_LIFE_BURN] = (49, .12, 3)
    sounds[_LIFE_BURST] = (63, .14, 1)
    for profile in (*_SNIPER_SALVOS, "47-pozemka"):
        sounds[f"{profile}-skill2-launch"] = (48, .105, 3)
    sounds["49-precis-skill2-launch"] = (49, .16, 2)
    return sounds


_VOICES = _sound_bank()


def _effect_cue(effect):
    slot = effect.skill_slot
    if slot is None:
        if effect.kind in ("heal", "ember-heal") and effect.profile in HEALER_PROFILES:
            return f"{effect.profile}-basic-heal", effect.started_at
        return ((f"{effect.profile}-hit", effect.started_at)
                if effect.kind in ("hit", "heal", "orbit-blade", "scatter-hit") else None)
    skill = character_skill(effect.profile, slot)
    if skill is None:
        return None
    sound = f"{effect.profile}-skill{slot}"
    if effect.kind == "medic-cleanse":
        sound = _LANTERN_CLEANSE
    elif effect.kind == "life-burn":
        sound = _LIFE_BURN
    elif effect.kind == "life-burst":
        sound = _LIFE_BURST
    elif effect.kind == "ember-heal":
        sound = f"{effect.profile}-basic-heal"
    if effect.kind == "device-placement":
        return None  # The cast plays the cue once when the chosen tile accepts the device.
    if effect.kind in ("echo-hit", "dream-hit", "sword-rain"):
        return None  # The shared pulse/burst speaks once for all its targets.
    if effect.kind == "dream-mark":
        sound = _DREAM_SEED_SOUND
    if effect.kind == "elegy-dispel":
        sound = _QUILL_DISPEL
    if effect.kind == "dragon-bite":
        sound = _DRAGON_BITE
    if skill.effect == "thunder-forms" and effect.follow_up:
        sound = _THUNDER_FOLLOW_UP
    when = effect.started_at + effect.visual_delay
    if effect.kind == "cast":
        if skill.id == "crescent-orbit":
            return "49-precis-skill2-launch", when
        if skill.id in ("typewriter", "flexible-camouflage", "tactical-walls"):
            return sound, when
        if slot == 2 and effect.profile in MEDIC_SIGNATURES:
            return sound, when
        if skill.effect == "resonance-trap":
            sound = _TRAP_ARM
        elif skill.effect == "dragon-confluence":
            sound = _DRAGON_SUMMON
        elif skill.effect == "curse-doll":
            return sound, when
        elif skill.effect == "dawn-cleave":
            when += DAWN_CAST_RELEASE * skill_cast_duration("dawn-cleave")
        elif skill.effect in ("sun-wheel", "ash-judgment", "flame-twilight"):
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
        self._action_channels = {}
        self._session = None
        self._now = None
        self._observed = {}
        self._pending = set()
        self._last_played = {}
        if pico2d.Mix_QuerySpec(None, None, None):
            required = _COMBAT_CHANNEL_LIMIT + len(_ACTION_VOLUMES)
            if pico2d.Mix_AllocateChannels(-1) < required:
                pico2d.Mix_AllocateChannels(required)
            reserved = pico2d.Mix_ReserveChannels(len(_ACTION_VOLUMES))
            self._action_channels = dict(zip(_ACTION_VOLUMES, range(reserved)))
            self._load_sounds()

    def _load_sounds(self):
        volumes = {sound: settings[0] for sound, settings in _VOICES.items()}
        volumes.update({f"action-{action}": volume for action, volume in _ACTION_VOLUMES.items()})
        for sound, volume in volumes.items():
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
        if len(self._channels) >= _COMBAT_CHANNEL_LIMIT:
            return False
        channel = pico2d.Mix_PlayChannel(-1, chunk, 0)
        if channel < 0:
            return False
        self._channels.add(channel)
        return True

    def play_action(self, action):
        """Play immediate game feedback on its reserved channel."""
        chunk = self._chunks.get(f"action-{action}")
        channel = self._action_channels.get(action)
        if chunk and channel is not None:
            return pico2d.Mix_PlayChannel(channel, chunk, 0) >= 0
        return False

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
        for channel in self._channels.union(self._action_channels.values()):
            pico2d.Mix_HaltChannel(channel)
        self._channels.clear()
        if self._action_channels:
            pico2d.Mix_ReserveChannels(0)
            self._action_channels.clear()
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
                skill_sound = f"{shot.profile}-skill{shot.skill_slot}-launch"
                sound = skill_sound if skill_sound in self._chunks else f"{shot.profile}-launch"
                if sound in self._chunks:
                    self._pending.add((sound, now if shot.launched_at is None else shot.launched_at))
        # A neighboring trap can detonate an empty mine. Its blast still makes contact with the ground.
        blasts = [area for area in getattr(combat, "impact_areas", ())
                  if area.skill_id in ("resonance-trap", "fixed-barrage", "overpressure-burst", "nail-burst")]
        for area in blasts:
            if id(area) not in self._observed:
                sound = {"resonance-trap":"36-dorothy-skill2", "fixed-barrage":"48-fiammetta-skill2",
                         "overpressure-burst":"45-pinecone-skill2", "nail-burst":"45-pinecone-skill1"}[area.skill_id]
                self._pending.add((sound, area.started_at))
        salvos = getattr(getattr(combat, "snipers", None), "salvos", ())
        for salvo in salvos:
            if id(salvo) not in self._observed:
                self._pending.add((f"{salvo.owner.profile}-skill2-launch", salvo.started))
        # Keep object references while active so Python cannot reuse a player's previous event ID.
        self._observed = {id(event): event for event in (*combat.effects, *combat.projectiles, *blasts, *salvos)}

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
