"""Resolve active guard techniques on the shared battle clock."""

from __future__ import annotations

from dataclasses import dataclass, field
from math import dist, floor
from random import choice
from typing import TYPE_CHECKING

from character_skills import SWORD_RAIN_INTERVAL, SWORD_RAIN_SECONDS, SWORD_RAIN_WINDUP, character_skill
from skill_motion import (
    THUNDER_CAST_SECONDS,
    THUNDER_COMBO_RELEASES,
    THUNDER_FOLLOW_THROUGH,
    THUNDER_SINGLE_RELEASE,
)

if TYPE_CHECKING:
    from character import Player
    from character_skills import CharacterSkill
    from monster import Monster


FRONT_AREA = ((0, 0),) + tuple((x, y) for y in (-1, -2) for x in (-1, 0, 1))
WIDE_AREA = FRONT_AREA + ((-1, 0), (1, 0), (-1, -3), (0, -3), (1, -3))
GUARD_RANGES = {
    "sun-wheel": FRONT_AREA,
    "ash-judgment": FRONT_AREA,
    "flame-twilight": WIDE_AREA,
    "dawn-cleave": WIDE_AREA,
    "thunder-forms": ((0, 0), (0, -1), (0, -2)),
}
GUARD_EFFECTS = frozenset((*GUARD_RANGES, "white-storm", "sword-rain"))
SWORD_RAIN_TILES = tuple((x, y) for x in range(-2, 3) for y in range(-2, 3) if abs(x) + abs(y) <= 2)
SLASH_INTERVAL = .1
FORM_COUNT = 5
MAX_CHARGE = 6


@dataclass
class GuardStance:
    skill: CharacterSkill
    ends_at: float | None
    next_tick: float
    ground_cells: frozenset | None = None
    hits: int = 0
    charge: int = 0
    target: Monster | None = None
    marks: dict[int, Monster] = field(default_factory=dict)


@dataclass
class GuardProgress:
    caster: Player
    charging_since: float
    casts: int = 0
    stance: GuardStance | None = None

    def dawn_charge(self, now):
        return min(MAX_CHARGE, max(0, floor(now - self.charging_since)))

    @property
    def mastered_forms(self):
        return self.caster.profile == "23-thunder-fist" and self.casts >= FORM_COUNT


def _damage(power, scale):
    return floor(max(0, power) * scale + .5)


class GuardCombat:
    def __init__(self, hit, show_effect, show_combo_slash, show_impact_area):
        self._hit = hit
        self._show_effect = show_effect
        self._show_combo_slash = show_combo_slash
        self._show_impact_area = show_impact_area
        self._progress: dict[int, GuardProgress] = {}

    def _state(self, caster, now):
        identity = id(caster)
        if identity not in self._progress:
            self._progress[identity] = GuardProgress(caster, now)
        return self._progress[identity]

    def forget(self, caster):
        state = self._progress.pop(id(caster), None)
        if state is not None:
            self._reset_stance(state)

    def clear(self):
        for state in tuple(self._progress.values()):
            self.forget(state.caster)

    def _reset_stance(self, state):
        caster = state.caster
        if state.stance is not None and state.stance.skill.health_bonus:
            caster.maxHp -= state.stance.skill.health_bonus
            caster.hp = min(caster.hp, caster.maxHp)
        state.stance = None
        caster._guard_attack_range = None

    def aura(self, caster, now):
        state = self._progress.get(id(caster))
        if state is None:
            return None
        if stance := state.stance:
            if stance.skill.effect == "sword-rain":
                return None
            if stance.ends_at is None or now < stance.ends_at:
                return stance.skill.effect, stance.skill.radius, stance.charge or stance.hits
        if caster.profile == "22-dawnblade" and (charge := state.dawn_charge(now)):
            return "dawn-charge", 0, charge
        if caster.profile == "23-thunder-fist" and state.casts:
            return "thunder-forms", 0, min(state.casts, FORM_COUNT)
        return None

    def combo_active(self, caster):
        state = self._progress.get(id(caster))
        return state is not None and state.stance is not None and state.stance.skill.effect == "white-storm"

    def cast(self, caster, skill, monsters, now, ground_cells=None):
        effect = skill.effect
        state = self._state(caster, now)
        if state.stance is not None:
            if state.stance.ends_at is None or now < state.stance.ends_at:
                return False
            self._finish(state, monsters, now)

        if effect == "thunder-forms":
            return self._forms(state, skill, monsters, now)
        if effect == "white-storm" and not caster.targets_in_range(monsters):
            return False

        ends_at = now + skill.duration if skill.duration else None
        stance = GuardStance(skill, ends_at, now, frozenset(ground_cells) if ground_cells is not None else None)
        state.stance = stance
        caster._guard_attack_range = GUARD_RANGES.get(effect)
        if effect == "sun-wheel":
            speed = skill.speed_multiplier + .1 * min(3, state.casts)
            caster.apply_skill_buff(now, skill.duration, attack_speed_multiplier=speed)
        elif effect == "sword-rain":
            cx, cy = caster.pos
            stance.ground_cells = frozenset((cx + x, cy + y) for x, y in SWORD_RAIN_TILES)
            stance.ends_at = None
            stance.next_tick = now + SWORD_RAIN_WINDUP
            self._show_impact_area(caster, skill.id, now, cells=stance.ground_cells,
                                   duration=SWORD_RAIN_SECONDS, sustained=True)
        elif effect == "flame-twilight":
            caster.maxHp += skill.health_bonus
            caster.restore_hp(caster.maxHp, source=caster)
            stance.next_tick = now + 1
        elif effect == "white-storm":
            caster.apply_skill_buff(now, skill.hit_count * SLASH_INTERVAL, damage_reduction=1.0)
            self._slashes(state, stance, monsters, now)
        elif effect == "dawn-cleave":
            stance.charge = state.dawn_charge(now)
        state.casts += 1
        return True

    def update(self, allies, monsters, now, auto_cast):
        for identity, state in tuple(self._progress.items()):
            if identity not in allies:
                self.forget(state.caster)
        for caster in allies.values():
            if caster.profile == "22-dawnblade" and caster.is_skill_unlocked(2):
                self._state(caster, now)
            state = self._progress.get(id(caster))
            if state is None:
                continue
            if stance := state.stance:
                if stance.ends_at is not None and now >= stance.ends_at:
                    self._finish(state, monsters, now)
                elif stance.skill.effect == "white-storm":
                    self._slashes(state, stance, monsters, now)
                elif stance.skill.effect == "sword-rain":
                    self._rain(state, stance, monsters, now)
                elif stance.skill.effect == "flame-twilight":
                    self._drain_flame(state, stance, now)
            if state.mastered_forms:
                spec = character_skill(caster.profile, 2)
                if caster.mp >= spec.mp_cost and caster.targets_in_range(monsters):
                    auto_cast(caster, 2, allies.values(), monsters, now)

    def _forms(self, state, skill, monsters, now):
        caster = state.caster
        targets = caster.targets_in_range(monsters)
        if not targets:
            return False
        primary = min(targets, key=lambda target: dist(caster.pos, target.pos))
        damage = _damage(caster.attack_power * (100 + caster.skill_damage_bonus(now)) / 100, skill.damage_scale)
        if not damage:
            return False
        releases = THUNDER_COMBO_RELEASES if state.mastered_forms else (THUNDER_SINGLE_RELEASE,)
        for index, release in enumerate(releases):
            self._splash(caster, primary, monsters, damage, damage, skill, now,
                         visual_delay=release * THUNDER_CAST_SECONDS, follow_up=index > 0)
        state.casts += 1
        if state.mastered_forms:
            caster._guard_attack_range = GUARD_RANGES[skill.effect]
        return True

    def _slashes(self, state, stance, monsters, now):
        caster = state.caster
        skill = stance.skill
        while stance.hits < skill.hit_count and stance.next_tick <= now + 1e-9:
            targets = caster.targets_in_range(monsters)
            if not targets:
                self._finish(state, monsters, now)
                return
            if not any(target is stance.target for target in targets):
                stance.target = min(targets, key=lambda target: dist(caster.pos, target.pos))
            damage = _damage(caster.attack_power * (100 + caster.skill_damage_bonus(stance.next_tick)) / 100,
                             skill.damage_scale)
            self._strike(caster, stance.target, damage, stance.next_tick, skill.effect)
            self._show_combo_slash(caster, stance.next_tick, stance.hits)
            stance.hits += 1
            if stance.hits == skill.hit_count:
                stance.target.apply_stun(stance.next_tick, skill.duration)
                self._finish(state, monsters, now)
            stance.next_tick += SLASH_INTERVAL

    def _rain(self, state, stance, monsters, now):
        caster, skill = state.caster, stance.skill
        while stance.hits < skill.hit_count and stance.next_tick <= now + 1e-9:
            stamp = stance.next_tick
            power = caster.attack_power * (100 + caster.skill_damage_bonus(stamp)) / 100
            damage = _damage(power, skill.damage_scale)
            self._show_effect(caster, caster, "sword-rain-wave", stamp, skill_slot=2)
            for target in monsters:
                cell = tuple(floor(v + .5) for v in target.pos)
                if (target.hp > 0 and not target.reachedGoal and cell in stance.ground_cells
                        and not target.is_half_health_invulnerable(stamp)):
                    self._hit(target, damage, caster.profile, caster.direction, stamp, kind=skill.effect,
                              skill_slot=2, source_pos=caster.pos, source=caster, skill_damage=True)
                    if not target.is_half_health_invulnerable(stamp):
                        target.apply_stun(stamp, skill.duration)
            stance.hits += 1
            stance.next_tick += SWORD_RAIN_INTERVAL
        if stance.hits == skill.hit_count:
            self._reset_stance(state)

    def _drain_flame(self, state, stance, now):
        caster = state.caster
        while caster.hp > 0 and stance.next_tick <= now + 1e-9:
            percent = min(20, 4 + 3 * stance.hits)
            caster.hp = max(0, caster.hp - max(1, _damage(caster.maxHp, percent / 100)))
            if caster.hp > 0:
                self._show_effect(caster, caster, "flame-twilight", stance.next_tick)
            stance.hits += 1
            stance.next_tick += 1
        if caster.hp <= 0:
            self.forget(caster)

    def _finish(self, state, monsters, now):
        stance = state.stance
        caster = state.caster
        if stance.skill.effect == "ash-judgment":
            bonus = stance.skill.damage_bonus + stance.hits * 8
            current_power = caster.attack_power * (100 + caster.skill_damage_bonus(now)) / 100
            final_damage = _damage(current_power * (100 + bonus) / 100, stance.skill.damage_scale)
            for target in monsters:
                if id(target) in stance.marks and target.hp > 0 and not target.reachedGoal:
                    self._strike(caster, target, final_damage, now, "ash-judgment")
        if stance.skill.effect == "dawn-cleave":
            state.charging_since = now
        self._reset_stance(state)

    def _strike(self, caster, target, damage, now, kind, *, visual_delay=0.0, follow_up=False, skill_damage=True):
        if damage <= 0 or target.hp <= 0 or target.reachedGoal or not caster.can_target_altitude(target):
            return False
        self._hit(target, damage, caster.profile, caster.direction, now, kind=kind, skill_slot=2,
                  visual_delay=visual_delay, follow_up=follow_up, source_pos=caster.pos, source=caster,
                  skill_damage=skill_damage)
        return True

    def _splash(self, caster, primary, monsters, damage, splash, skill, now, *,
                visual_delay=0.0, follow_up=False):
        hit = self._strike(caster, primary, damage, now, skill.effect, visual_delay=visual_delay, follow_up=follow_up)
        for target in monsters:
            if target is not primary and dist(target.pos, primary.pos) <= skill.radius:
                hit = self._strike(caster, target, splash, now, skill.effect,
                                   visual_delay=visual_delay, follow_up=follow_up) or hit
        if hit:
            self._show_impact_area(caster, skill.id, now, center=tuple(primary.pos), radius=skill.radius,
                                   visual_delay=visual_delay)

    def hit(self, caster, targets, monsters, power, now):
        """Return whether a guard technique supplied the basic attack's damage."""
        state = self._progress.get(id(caster))
        if state is None:
            return False
        stance = state.stance
        if stance is None:
            if not state.mastered_forms:
                return False
            target = min(targets, key=lambda enemy: dist(caster.pos, enemy.pos))
            self._strike(caster, target, power, now, "hit", skill_damage=False)
            sample = .01
            cycles_per_second = (caster.attack_cycles(now + sample) - caster.attack_cycles(now)) / sample
            delay = (1 - caster.attack_hit_phase) * THUNDER_FOLLOW_THROUGH / max(.01, cycles_per_second)
            self._strike(caster, target, power, now, "thunder-forms", visual_delay=delay, follow_up=True,
                         skill_damage=False)
            return True

        skill = stance.skill
        effect = skill.effect
        if effect == "sword-rain":
            return False
        if effect == "white-storm":
            return True
        bonus = skill.damage_bonus + (8 * stance.hits if effect == "ash-judgment" else 0)
        power = _damage(power, (100 + bonus) / 100)
        if effect == "sun-wheel":
            self._splash(caster, choice(targets), monsters, power, _damage(power, skill.damage_scale), skill, now)
            return True

        targets.sort(key=lambda enemy: dist(caster.pos, enemy.pos))
        if effect == "flame-twilight":
            targets = targets[:skill.target_limit]
        elif effect == "dawn-cleave":
            power = _damage(power, 1 + .12 * stance.charge) + _damage(caster.attack_power, skill.damage_scale)
            self._show_effect(caster, caster, "dawn-sweep", now, duration=.36, skill_slot=2)

        hit = False
        for target in targets:
            hit = self._strike(caster, target, power, now, effect) or hit
        if hit and effect in ("ash-judgment", "dawn-cleave"):
            self._show_impact_area(caster, skill.id, now, cells=frozenset(caster.attack_cells()))
        if effect == "ash-judgment":
            stance.marks.update((id(target), target) for target in targets)
            restored = caster.restore_hp(min(len(targets), caster.canStop) * skill.heal, source=caster, direct=True)
            if restored:
                self._show_effect(caster, caster, "heal", now, skill_slot=2)
            stance.hits += 1
            if stance.hits == skill.hit_count:
                self._finish(state, monsters, now)
        elif effect == "dawn-cleave":
            stance.charge = max(0, stance.charge - sum(target.hp <= 0 for target in targets))
        return True
