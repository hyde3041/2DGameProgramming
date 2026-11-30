"""Specialist attacks and control effects on the battle clock."""

from dataclasses import dataclass, field
from math import dist, floor

from character import Player
from character_skills import CharacterSkill
from monster import Monster, TravelMeter


SPECIALIST_EFFECTS = {"shadow-corrosion", "tidal-vortex", "nitrogen-cannon", "antigravity-field"}
DEVICE_HITS = {"resonance-hit", "dragon-pulse", "dragon-bite"}
SPECIALIST_HITS = SPECIALIST_EFFECTS | DEVICE_HITS | {"nitrogen-trail"}
FORWARD = {"down": (0, -1), "up": (0, 1), "right": (1, 0), "left": (-1, 0)}
RELEASE = .25


@dataclass(eq=False)
class Cast:
    owner: Player
    skill: CharacterSkill
    power: float
    cells: frozenset
    ground: frozenset | None
    next_pulse: float
    pulses_left: int
    ends_at: float
    anchor: Monster | None = None
    center: tuple | None = None
    lightened: dict = field(default_factory=dict)


@dataclass
class Corrosion:
    cast: Cast
    target: Monster
    stacks: int
    next_tick: float
    expires: float


@dataclass(eq=False)
class CannonMark:
    cast: Cast
    target: Monster
    meter: TravelMeter
    paid: int = 0


def _live(monsters):
    return (enemy for enemy in monsters if enemy.hp > 0 and not enemy.reachedGoal)


def _tile(enemy):
    return tuple(floor(v + .5) for v in enemy.pos)


def _cells(caster, skill, ground):
    cells = caster.attack_cells()
    dx, dy = FORWARD[caster.direction]
    if skill.id == "nitrogen-cannon":
        x, y = caster.pos
        cells = {(x + dx * i, y + dy * i) for i in range(5)}
        if ground is not None:
            cells &= ground
    elif skill.id == "antigravity-field":
        cells |= {(x + dx, y + dy) for x, y in cells}
    return frozenset(cells)


class SpecialistCombat:
    def __init__(self, hit, show_area, show_effect, pulse_motion, bosses):
        self.hit = hit
        self.area = show_area
        self.show_effect = show_effect
        self.pulse_motion = pulse_motion
        self.bosses = bosses
        self.casts = {}
        self.corrosion = {}
        self.cannon_marks = []

    def _end(self, cast):
        if cast.skill.id == "antigravity-field":
            cast.owner._guard_attack_range = None
        for enemy in cast.lightened.values():
            enemy.gravity_fields.pop(id(cast.owner), None)
        self.casts.pop(id(cast.owner), None)

    def forget(self, owner):
        cast = self.casts.get(id(owner))
        if cast is not None:
            self._end(cast)
        self.corrosion = {key: mark for key, mark in self.corrosion.items() if mark.cast.owner is not owner}
        for mark in tuple(self.cannon_marks):
            if mark.cast.owner is owner:
                self._unmark(mark)

    def clear(self):
        for cast in tuple(self.casts.values()):
            self._end(cast)
        self.corrosion.clear()
        for mark in tuple(self.cannon_marks):
            self._unmark(mark)

    def channeling(self, owner):
        return id(owner) in self.casts

    def cast(self, owner, skill, monsters, now, ground_cells):
        if self.channeling(owner):
            return False
        ground = None if ground_cells is None else frozenset(ground_cells)
        cells = _cells(owner, skill, ground)
        candidates = [enemy for enemy in _live(monsters) if _tile(enemy) in cells
                      and owner.can_target_altitude(enemy) and not enemy.is_half_health_invulnerable(now)]
        if not candidates and skill.id != "antigravity-field":
            return False
        release = now + RELEASE
        duration = 0 if skill.id == "nitrogen-cannon" else skill.duration
        power = owner.attack_power * (1 + owner.skill_damage_bonus(now) / 100)
        cast = Cast(owner, skill, power, cells, ground, release, skill.hit_count or 1, release + duration)
        if skill.id == "tidal-vortex":
            cast.anchor = max(candidates, key=lambda enemy: dist(enemy.pos, owner.pos))
            cast.center = tuple(cast.anchor.pos)
        elif skill.id == "antigravity-field":
            offsets = owner.attack_cells(pos=(0, 0), direction="down", base=True)
            owner._guard_attack_range = offsets | {(x, y - 1) for x, y in offsets}
        self.casts[id(owner)] = cast
        return True

    def _damage(self, cast, enemy, now, scale, *, origin=None, kind=None, amount=None):
        self.hit(enemy, max(1, round(cast.power * scale)) if amount is None else amount,
                 cast.owner.profile, cast.owner.direction, now, kind=kind or cast.skill.id, skill_slot=2,
                 source_pos=tuple(cast.owner.pos) if origin is None else tuple(origin),
                 source=cast.owner, skill_damage=True)

    def _apply_corrosion(self, cast, enemy, now):
        if enemy.airborne or enemy.is_half_health_invulnerable(now):
            return
        key = (id(cast.owner), id(enemy))
        mark = self.corrosion.get(key)
        if mark is None or now > mark.expires:
            mark = self.corrosion[key] = Corrosion(cast, enemy, 0, now + 1, now)
        mark.stacks = min(3, mark.stacks + 1)
        mark.expires = now + cast.skill.duration
        if enemy.profile not in self.bosses:
            enemy.apply_slow(now, cast.skill.duration, 1 - .15 * mark.stacks)

    def spread_deaths(self, monsters, now):
        for key, mark in tuple(self.corrosion.items()):
            if mark.target.hp > 0:
                continue
            del self.corrosion[key]
            if now > mark.expires:
                continue
            center, radius = tuple(mark.target.pos), mark.cast.skill.radius
            self.area(mark.cast.owner, "shadow-spread", now, center=center, radius=radius)
            for enemy in _live(monsters):
                if dist(enemy.pos, center) <= radius:
                    self._apply_corrosion(mark.cast, enemy, now)

    def _vortex(self, cast, monsters, now):
        skill = cast.skill
        if cast.pulses_left == skill.hit_count:
            if cast.anchor.hp > 0 and not cast.anchor.reachedGoal and any(enemy is cast.anchor for enemy in monsters):
                cast.center = tuple(cast.anchor.pos)
                self.show_effect(cast.owner, cast.anchor, "tidal-anchor", now, skill_slot=2, link_source=True)
                if cast.anchor.profile not in self.bosses and not cast.anchor.is_half_health_invulnerable(now):
                    cast.anchor.apply_slow(now, skill.duration, 0)
            self.area(cast.owner, skill.id, now, center=cast.center, radius=skill.radius,
                      duration=skill.duration, sustained=True)
        for enemy in _live(monsters):
            if not cast.owner.can_target_altitude(enemy) or dist(enemy.pos, cast.center) > skill.radius:
                continue
            self._damage(cast, enemy, now, skill.damage_scale, origin=cast.center)
            if enemy is not cast.anchor and enemy.profile not in self.bosses:
                enemy.pull_toward(cast.center, now, distance=.4, ground_cells=cast.ground)

    def _finish_vortex(self, cast, monsters, now):
        for enemy in _live(monsters):
            if enemy.profile not in self.bosses and dist(enemy.pos, cast.center) <= cast.skill.radius:
                enemy.pull_toward(cast.owner.pos, now, distance=cast.skill.displacement, ground_cells=cast.ground)

    def _cannon(self, cast, enemy, now):
        self._damage(cast, enemy, now, cast.skill.damage_scale)
        if enemy.hp <= 0 or enemy.is_half_health_invulnerable(now):
            return
        meter = TravelMeter(now, now + cast.skill.duration)
        enemy.travel_meters.append(meter)
        self.cannon_marks.append(CannonMark(cast, enemy, meter))
        if enemy.profile not in self.bosses:
            dx, dy = FORWARD[cast.owner.direction]
            destination = (enemy.pos[0] + 4 * dx, enemy.pos[1] + 4 * dy)
            enemy.pull_toward(destination, now, distance=cast.skill.displacement, ground_cells=cast.ground,
                              along=(dx, dy))

    def _unmark(self, mark):
        mark.target.travel_meters[:] = [meter for meter in mark.target.travel_meters if meter is not mark.meter]
        self.cannon_marks.remove(mark)

    def _pulse(self, cast, monsters, now):
        skill = cast.skill
        if cast.pulses_left < skill.hit_count:
            self.pulse_motion(cast.owner, now, skill.hit_count - cast.pulses_left)
        if skill.id == "tidal-vortex":
            self._vortex(cast, monsters, now)
            return
        local = [enemy for enemy in _live(monsters)
                 if cast.owner.can_target_altitude(enemy) and _tile(enemy) in cast.cells]
        self.area(cast.owner, skill.id, now, cells=cast.cells)
        if skill.id == "shadow-corrosion":
            for enemy in local:
                if enemy.is_half_health_invulnerable(now):
                    continue
                self.show_effect(cast.owner, enemy, "shadow-mark", now, skill_slot=2, link_source=True)
                self._apply_corrosion(cast, enemy, now)
        elif skill.id == "nitrogen-cannon":
            for enemy in local:
                if not enemy.airborne:
                    self._cannon(cast, enemy, now)
        else:
            local.sort(key=lambda enemy: dist(cast.owner.pos, enemy.pos))
            for enemy in local[:skill.target_limit]:
                self._damage(cast, enemy, now, skill.damage_scale)

    def _lighten(self, cast, monsters):
        start = cast.ends_at - cast.skill.duration
        for enemy in _live(monsters):
            if enemy.profile not in self.bosses:
                cast.lightened[id(enemy)] = enemy
                enemy.gravity_fields[id(cast.owner)] = (cast.owner, start, cast.ends_at)

    def update(self, allies, monsters, now):
        owners = {id(c.owner): c.owner for c in self.casts.values()}
        owners.update((id(m.cast.owner), m.cast.owner) for m in self.corrosion.values())
        owners.update((id(m.cast.owner), m.cast.owner) for m in self.cannon_marks)
        for identity, owner in owners.items():
            if identity not in allies:
                self.forget(owner)
        if not (self.casts or self.corrosion or self.cannon_marks):
            return
        for cast in self.casts.values():
            if cast.skill.id == "antigravity-field":
                self._lighten(cast, monsters)
        self.spread_deaths(monsters, now)
        active_ids = {id(enemy) for enemy in _live(monsters)}
        self.corrosion = {key: mark for key, mark in self.corrosion.items() if id(mark.target) in active_ids}
        # Interleave applications and ticks at their scheduled timestamps on slow frames.
        while True:
            deadlines = [c.next_pulse for c in self.casts.values() if c.pulses_left]
            deadlines.extend(m.next_tick for m in self.corrosion.values() if m.next_tick <= m.expires)
            when = min(deadlines, default=float("inf"))
            if when > now + 1e-9:
                break
            for cast in self.casts.values():
                if cast.pulses_left and cast.next_pulse <= when + 1e-9:
                    self._pulse(cast, monsters, when)
                    cast.pulses_left -= 1
                    cast.next_pulse += cast.skill.duration / (cast.skill.hit_count or 1)
            for mark in tuple(self.corrosion.values()):
                if mark.next_tick <= when + 1e-9 and when <= mark.expires and mark.target.hp > 0:
                    self._damage(mark.cast, mark.target, when, mark.stacks * mark.cast.skill.damage_scale,
                                 origin=mark.target.pos)
                    mark.next_tick += 1
            self.spread_deaths(monsters, when)
        self.corrosion = {key: mark for key, mark in self.corrosion.items() if now < mark.expires}
        for cast in tuple(self.casts.values()):
            if now >= cast.ends_at:
                if cast.skill.id == "tidal-vortex":
                    self._finish_vortex(cast, monsters, cast.ends_at)
                self._end(cast)
        for mark in tuple(self.cannon_marks):
            paid_distance = (mark.meter.distance if now >= mark.meter.ends_at else
                             floor(mark.meter.distance * 2 + 1e-9) / 2)
            due = floor(paid_distance * mark.cast.power * .55 + .5)
            if due > mark.paid and id(mark.target) in active_ids and mark.target.hp > 0:
                self._damage(mark.cast, mark.target, now, 0, amount=due - mark.paid,
                             kind="nitrogen-trail", origin=mark.target.pos)
                mark.paid = due
            if now >= mark.meter.ends_at or id(mark.target) not in active_ids:
                self._unmark(mark)
