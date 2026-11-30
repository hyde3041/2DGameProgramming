"""Timed caster attacks and the shared clock for hostile projectiles."""

from dataclasses import dataclass
from math import dist, floor

from character import Player
from character_skills import CASTER_PULSE_INTERVALS, CASTER_RELEASE, CharacterSkill, ECHO_INTERVAL, ECHO_WINDUP
from monster import Monster


CASTER_EFFECTS = CASTER_PULSE_INTERVALS.keys() | {"echo-wave", "dream-seed"}
_FORWARD = {"down": (0, -1), "up": (0, 1), "left": (-1, 0), "right": (1, 0)}


@dataclass
class _EchoCast:
    caster: Player
    skill: CharacterSkill
    cells: frozenset[tuple[int, int]]
    ground_cells: frozenset[tuple[int, int]] | None
    damage: int
    next_pulse: float
    pulses_left: int


@dataclass(frozen=True)
class _DreamSeed:
    caster: Player
    skill: CharacterSkill
    target: Monster
    damage: int
    bursts_at: float


@dataclass
class _Channel:
    caster: Player
    skill: CharacterSkill
    damage: int
    cells: frozenset[tuple[int, int]]
    starts_at: float
    ends_at: float
    next_pulse: float
    pulses_left: int
    storm_center: tuple[float, float] | None = None


def _echo_cells(caster, ground_cells):
    cells = caster.attack_cells()
    dx, dy = _FORWARD[caster.direction]
    if cells:
        front = max(x * dx + y * dy for x, y in cells)
        cells |= {(x + dx, y + dy) for x, y in cells if x * dx + y * dy == front}
    return frozenset(cells if ground_cells is None else cells & ground_cells)


def _living_targets(caster, monsters):
    return (target for target in monsters if target.hp > 0 and not target.reachedGoal
            and caster.can_target_altitude(target))


def _targets_in_cells(caster, monsters, cells):
    return (target for target in _living_targets(caster, monsters)
            if tuple(floor(value + .5) for value in target.pos) in cells)


def _distance_to_exit(target):
    points = target.route[target.routeIndex:]
    if not points:
        return float("inf")
    return sum(dist(a, b) for index, (a, b) in enumerate(zip((target.pos, *points), points), target.routeIndex)
               if index not in target.teleports)


class CasterCombat:
    def __init__(self, hit, show_effect, show_area, boss_profiles, launch, show_dispel):
        self._hit = hit
        self._show_effect = show_effect
        self._show_area = show_area
        self._boss_profiles = boss_profiles
        self._launch = launch
        self._show_dispel = show_dispel
        self._waves: dict[int, _EchoCast] = {}
        self._seeds: dict[int, _DreamSeed] = {}
        self._channels: dict[int, _Channel] = {}

    def clear(self):
        self._waves.clear()
        self._seeds.clear()
        self._channels.clear()

    def forget(self, caster):
        self._waves.pop(id(caster), None)
        self._channels.pop(id(caster), None)
        self._seeds = {identity: seed for identity, seed in self._seeds.items() if seed.caster is not caster}

    def cast(self, caster, skill, monsters, now, ground_cells):
        attack_power = caster.attack_power * (1 + caster.skill_damage_bonus(now) / 100)
        damage = floor(attack_power * skill.damage_scale + .5)
        if damage <= 0:
            return False
        if skill.effect in CASTER_PULSE_INTERVALS:
            return self._start_channel(caster, skill, monsters, now, ground_cells, damage)
        if skill.effect == "echo-wave":
            terrain = None if ground_cells is None else frozenset(ground_cells)
            cells = _echo_cells(caster, terrain)
            if id(caster) in self._waves or not any(_targets_in_cells(caster, monsters, cells)):
                return False
            self._waves[id(caster)] = _EchoCast(caster, skill, cells, terrain, damage,
                                                now + ECHO_WINDUP, skill.hit_count)
            return True

        targets = {id(target): target for target in caster.targets_in_range(monsters)
                   if target.profile not in self._boss_profiles and id(target) not in self._seeds
                   and not target.is_half_health_invulnerable(now)}
        seeds = sorted(targets.values(), key=lambda target: dist(caster.pos, target.pos))[:skill.target_limit]
        for target in seeds:
            target.apply_stun(now, skill.duration)
            self._seeds[id(target)] = _DreamSeed(caster, skill, target, damage, now + skill.duration)
            self._show_effect(caster, target, "dream-mark", now, duration=skill.duration,
                              skill_slot=2, link_source=True)
        return bool(seeds)

    def _start_channel(self, caster, skill, monsters, now, ground_cells, damage):
        key = skill.effect
        if id(caster) in self._channels:
            return False
        if key in ("oracle-field", "elegy-chorus"):
            cells = _echo_cells(caster, None)
        else:
            cells = frozenset(caster.attack_cells())
        if key == "cinder-lane" and ground_cells is not None:
            cells = cells.intersection(ground_cells)
        center = None
        local = list(_targets_in_cells(caster, monsters, cells))
        if key == "beacon-swarm":
            if not any(_living_targets(caster, monsters)):
                return False
        elif key == "cinder-lane":
            if not any(not target.airborne for target in local):
                return False
        elif key == "tempest-chain":
            anchor = max(local, key=lambda target: target.hp, default=None)
            if anchor is None:
                return False
            center = tuple(anchor.pos)
        elif key != "elegy-chorus" and not local:
            return False
        release = now + CASTER_RELEASE
        end = (release + skill.duration if key == "elegy-chorus"
               else release + (skill.hit_count - 1) * CASTER_PULSE_INTERVALS[key] + .20)
        self._channels[id(caster)] = _Channel(caster, skill, damage, cells, release, end, release,
                                             skill.hit_count, center)
        if key == "elegy-chorus":
            self._show_area(caster, "elegy-ward", release, cells=cells, duration=skill.duration, sustained=True)
        return True

    def channeling(self, caster):
        return id(caster) in self._channels

    def _channel_pulse(self, channel, monsters, now):
        caster, skill = channel.caster, channel.skill
        key = skill.effect
        if key == "beacon-swarm":
            targets = sorted(_living_targets(caster, monsters), key=_distance_to_exit)
            for target in targets[:skill.target_limit]:
                self._launch(caster, target, 12.0, channel.damage, kind="beacon-hit", launched_at=now, skill_slot=2)
            return
        if key == "tempest-chain":
            self._storm_pulse(channel, monsters, now)
            return

        if key != "elegy-chorus":
            self._show_area(caster, key, now, cells=channel.cells)
        targets = list(_targets_in_cells(caster, monsters, channel.cells))
        if key == "cinder-lane":
            targets = [target for target in targets if not target.airborne]
        elif key == "elegy-chorus":
            targets = sorted(targets, key=_distance_to_exit)[:skill.target_limit]
        for target in targets:
            self._channel_hit(channel, target, now, key.split("-")[0] + "-hit", tuple(caster.pos))

    def _channel_hit(self, channel, target, now, kind, source_pos, source_monster=None):
        caster = channel.caster
        self._hit(target, channel.damage, caster.profile, caster.direction, now, kind=kind, skill_slot=2,
                  source_pos=source_pos, source=caster, skill_damage=True, source_monster=source_monster)

    def _storm_pulse(self, channel, monsters, now):
        caster, skill, center = channel.caster, channel.skill, channel.storm_center
        self._show_area(caster, skill.id, now, center=center, radius=skill.radius)
        available = list(_living_targets(caster, monsters))
        previous = tuple(caster.pos)
        previous_monster = None
        origin = center
        for hop in range(skill.target_limit):
            target = min((unit for unit in available if dist(unit.pos, origin) <= skill.radius),
                         key=lambda unit: dist(unit.pos, origin), default=None)
            if target is None:
                break
            self._channel_hit(channel, target, now, "tempest-bounce" if hop else "tempest-hit", previous,
                              source_monster=previous_monster)
            available = [unit for unit in available if unit is not target]
            previous = origin = tuple(target.pos)
            previous_monster = target

    def advance_hostile(self, start, end, position_at, move):
        """Advance a missile on battle time, splitting only while an elegy overlaps its flight.

        move(travel_seconds, wall_time) returns True at impact or at the end of the route.
        Both normal shots and castle fireballs use their actual position for field membership.
        """
        if end <= start:
            return False
        fields = [channel for channel in self._channels.values() if channel.skill.effect == "elegy-chorus"
                  and channel.caster.deployed and channel.caster.hp > 0
                  and channel.starts_at <= end and start < channel.ends_at]
        if not fields:
            return move(end - start, end)
        boundaries = {end}
        for field in fields:
            boundaries.update(t for t in (field.starts_at, field.ends_at) if start < t <= end)
        for boundary in sorted(boundaries):
            active = [field for field in fields if field.starts_at <= start < field.ends_at]
            while start < boundary:
                point = position_at(start)
                if point is None:
                    return True
                cell = tuple(floor(value + .5) for value in point)
                scale = min((field.skill.speed_multiplier for field in active if cell in field.cells), default=1.0)
                stop = min(boundary, start + 1 / 60) if active else boundary
                if move((stop - start) * scale, stop):
                    return True
                start = stop
            point = position_at(boundary)
            if point is None:
                return True
            cell = tuple(floor(value + .5) for value in point)
            for field in fields:
                if boundary == field.ends_at and cell in field.cells:
                    self._show_dispel(field.caster, point, boundary)
                    return True
        return False

    def update(self, allies, monsters, now):
        if not (self._waves or self._seeds or self._channels):
            return
        targets = {id(target): target for target in monsters}
        for identity, channel in tuple(self._channels.items()):
            if identity in allies:
                while channel.pulses_left and channel.next_pulse <= now + 1e-9:
                    self._channel_pulse(channel, targets.values(), channel.next_pulse)
                    channel.next_pulse += CASTER_PULSE_INTERVALS[channel.skill.effect]
                    channel.pulses_left -= 1
            if identity not in allies or now >= channel.ends_at:
                del self._channels[identity]
        for identity, wave in tuple(self._waves.items()):
            if identity not in allies:
                del self._waves[identity]
                continue
            while wave.pulses_left and wave.next_pulse <= now + 1e-9:
                self._pulse(wave, targets.values(), now)
                wave.next_pulse += ECHO_INTERVAL
                wave.pulses_left -= 1
            if not wave.pulses_left:
                del self._waves[identity]

        bursting = []
        for identity, seed in tuple(self._seeds.items()):
            if (id(seed.caster) not in allies or targets.get(identity) is not seed.target
                    or seed.target.hp <= 0 or seed.target.reachedGoal):
                del self._seeds[identity]
            elif seed.bursts_at <= now + 1e-9:
                del self._seeds[identity]
                bursting.append(seed)
        for seed in bursting:
            self._burst(seed, targets.values(), now)

    def _pulse(self, wave, monsters, now):
        caster, skill = wave.caster, wave.skill
        self._show_effect(caster, caster, "echo-pulse", now, duration=.44, skill_slot=2)
        self._show_area(caster, skill.id, now, cells=wave.cells)
        for target in _targets_in_cells(caster, monsters, wave.cells):
            self._hit(target, wave.damage, caster.profile, caster.direction, now, kind="echo-hit", skill_slot=2,
                      source_pos=caster.pos, source=caster, skill_damage=True)
            if target.profile not in self._boss_profiles and not target.is_half_health_invulnerable(now):
                target.apply_slow(now, skill.duration, skill.speed_multiplier)
                target.retreat_along_route(now, distance=skill.displacement, ground_cells=wave.ground_cells)

    def _burst(self, seed, monsters, now):
        caster, skill = seed.caster, seed.skill
        center = tuple(seed.target.pos)
        self._show_effect(caster, seed.target, "dream-burst", now, duration=.52, skill_slot=2)
        self._show_area(caster, skill.id, now, center=center, radius=skill.radius)
        for target in _living_targets(caster, monsters):
            if dist(center, target.pos) <= skill.radius:
                self._hit(target, seed.damage, caster.profile, caster.direction, now, kind="dream-hit", skill_slot=2,
                          source_pos=caster.pos, source=caster, skill_damage=True)
