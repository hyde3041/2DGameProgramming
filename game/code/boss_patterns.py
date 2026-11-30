from dataclasses import dataclass
from math import ceil, dist, floor
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from monster import Monster


_DRILL = "cave-drill-boss"
_BAT = "cave-stalactite-bat-boss"
_CENTIPEDE = "cave-centipede-boss"
_LAMP = "cave-lamplighter-boss"

_CROSS = ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1))
_FACING = {"right": (1, 0), "left": (-1, 0), "up": (0, 1), "down": (0, -1)}
_FIRST_CAST_DELAY = 3.0


@dataclass(frozen=True)
class BossPatternEvent:
    """The exact cells and clock shared by the attack and its presentation."""

    kind: str
    monster: "Monster"
    cells: tuple[tuple[int, int], ...]
    origin: tuple[float, float]
    target: tuple[float, float]
    started_at: float
    impact_at: float
    ends_at: float
    landing_index: int | None = None


@dataclass
class _PatternState:
    monster: "Monster"
    next_cast_at: float
    event: BossPatternEvent | None = None
    resolved: bool = False
    phase_started: bool = False


def _tile(point):
    return tuple(floor(value + .5) for value in point)


def _targetable_allies(allies):
    return tuple(ally for ally in allies if ally.deployed and ally.hp > 0)


def _forward(monster):
    target = monster.blockedBy.pos if monster.blockedBy is not None else None
    if target is None and monster.routeIndex < len(monster.route) and monster.routeIndex not in monster.teleports:
        target = monster.route[monster.routeIndex]
    if target is not None:
        dx, dy = target[0] - monster.pos[0], target[1] - monster.pos[1]
        if abs(dx) > abs(dy):
            return (1 if dx > 0 else -1), 0
        if abs(dy) > 1e-9:
            return 0, (1 if dy > 0 else -1)
    return _FACING.get(monster.direction, (1, 0))


def _drill_event(monster, allies, now, damage_tiles, ground_tiles, *, phase):
    dx, dy = _forward(monster)
    x, y = _tile(monster.pos)
    if monster.blockedBy is not None:
        x, y = _tile(monster.blockedBy.pos)
    elif dx:
        x = floor(monster.pos[0] + 1e-9) + 1 if dx > 0 else ceil(monster.pos[0] - 1e-9) - 1
    elif dy:
        y = floor(monster.pos[1] + 1e-9) + 1 if dy > 0 else ceil(monster.pos[1] - 1e-9) - 1

    if phase:
        cells = tuple(cell for step in range(3) for side in (0, -1, 1)
                      if (cell := (x + step * dx + side * dy, y + step * dy - side * dx)) in damage_tiles)
        if not cells and (origin := _tile(monster.pos)) in damage_tiles:
            cells = (origin,)
        centerline = ((x + step * dx, y + step * dy) for step in range(2, -1, -1))
        target = next((cell for cell in centerline if cell in cells), cells[-1] if cells else (x, y))
    else:
        if (x, y) not in damage_tiles:
            return None
        cells = tuple(cell for cell in ((x, y), (x + dx, y + dy)) if cell in damage_tiles)
        if not any(_tile(ally.pos) in cells for ally in allies):
            return None
        target = cells[-1]
    impact_at = now + 1.55
    return BossPatternEvent("drill", monster, cells, tuple(monster.pos), target, now, impact_at, impact_at + 4)


def _bat_event(monster, allies, now, damage_tiles, ground_tiles, *, phase):
    # Stay on the same walking segment, including on maps whose routes use portals.
    for index in (monster.routeIndex, monster.routeIndex - 1):
        if not 0 <= index < len(monster.route) - 1:
            continue
        if index == monster.routeIndex and index in monster.teleports:
            continue
        target = tuple(monster.route[index])
        if target not in ground_tiles or dist(monster.pos, target) > 1.25:
            continue
        break
    else:
        if not phase:
            return None
        target, index = tuple(monster.pos), None
    x, y = _tile(target)
    dx, dy = _forward(monster)
    offsets = _CROSS if phase else ((0, 0), (dy, dx), (-dy, -dx))
    cells = tuple(cell for a, b in offsets if (cell := (x + a, y + b)) in damage_tiles)
    impact_at = now + 1.55
    return BossPatternEvent("bat", monster, cells, tuple(monster.pos), target, now, impact_at, impact_at + 5, index)


def _lamp_event(monster, allies, now, damage_tiles, ground_tiles, *, phase):
    target = min((ally for ally in allies if _tile(ally.pos) in damage_tiles),
                 key=lambda ally: (dist(monster.pos, ally.pos), _tile(ally.pos)), default=None)
    if target is None and not phase:
        return None
    x, y = _tile(target.pos if target is not None else monster.pos)
    offsets = _CROSS + tuple((2 * dx, 2 * dy) for dx, dy in _CROSS[1:]) if phase else _CROSS
    cells = tuple(cell for dx, dy in offsets if (cell := (x + dx, y + dy)) in damage_tiles)
    impact_at = now + (1.65 if phase else 2.15)
    return BossPatternEvent("lamp", monster, cells, tuple(monster.pos), (x, y), now, impact_at, impact_at + .75)


def _centipede_event(monster, allies, now, damage_tiles, ground_tiles, *, phase):
    if not phase:
        return None
    x, y = _tile(monster.pos)
    cells = tuple(cell for dx in (-1, 0, 1) for dy in (-1, 0, 1)
                  if (cell := (x + dx, y + dy)) in damage_tiles)
    impact_at = now + 1.45
    return BossPatternEvent("centipede-sweep", monster, cells, tuple(monster.pos), (x, y), now, impact_at, impact_at + .62)


_CASTS = {
    _DRILL: (_drill_event, 4.5, 1.5),
    _BAT: (_bat_event, 4.0, 1.4),
    _LAMP: (_lamp_event, 5.8, 1.4),
    _CENTIPEDE: (_centipede_event, 0, 1.5),
}


class CaveBossPatterns:
    """Track one encounter's warning, impact, and recovery for each cave boss."""

    def __init__(self):
        self._states: dict[int, _PatternState] = {}
        self._guard_events: dict[int, BossPatternEvent] = {}

    def clear(self):
        self._states.clear()
        self._guard_events.clear()

    def active(self, monster, now):
        state = self._states.get(id(monster))
        event = state.event if state is not None else None
        if state is not None and not state.phase_started and monster.half_health_started_at is not None:
            return None
        if event is not None and monster.hp > 0 and not monster.reachedGoal and event.started_at <= now < event.ends_at:
            return event
        return None

    def visuals(self, now):
        for state in self._states.values():
            event = self.active(state.monster, now)
            if event is not None:
                yield event
        yield from (event for event in self._guard_events.values() if event.started_at <= now < event.ends_at
                    and not event.monster.is_half_health_invulnerable(now))

    def note_guard(self, monster, source_pos, now):
        key = id(monster)
        previous = self._guard_events.get(key)
        if previous is not None and now - previous.started_at < .1:
            return
        self._guard_events[key] = BossPatternEvent(
            "centipede-guard", monster, (), tuple(monster.pos), tuple(source_pos), now, now, now + .3,
        )

    def damage_multiplier(self, monster, source_pos, now):
        event = self.active(monster, now)
        if event is not None and event.kind == "drill" and now >= event.impact_at:
            return 1.45
        if monster.profile == _CENTIPEDE and source_pos is not None:
            dx, dy = source_pos[0] - monster.pos[0], source_pos[1] - monster.pos[1]
            fx, fy = _FACING.get(monster.direction, (1, 0))
            if dx * fx + dy * fy > abs(dy * fx - dx * fy) + 1e-9:
                return .55
        return 1.0

    def update(self, monsters, allies, now, *, damage_tiles, ground_tiles):
        active_monsters = {id(monster): monster for monster in monsters
                           if monster.profile in _CASTS and monster.hp > 0 and not monster.reachedGoal}
        self._states = {key: state for key, state in self._states.items() if key in active_monsters}
        self._guard_events = {key: event for key, event in self._guard_events.items() if now < event.ends_at}
        allies = _targetable_allies(allies)
        for key, monster in active_monsters.items():
            if key not in self._states:
                self._states[key] = _PatternState(monster, now + _FIRST_CAST_DELAY)
            state = self._states[key]
            make_event, cooldown, damage_scale = _CASTS[monster.profile]
            event = state.event
            phase = monster.half_health_started_at is not None and not state.phase_started
            if event is not None and not phase:
                if not state.resolved and now >= event.impact_at:
                    self._resolve(event, allies, damage_scale, now)
                    state.resolved = True
                if now >= event.ends_at:
                    if event.kind == "bat":
                        monster.airborne = True
                        monster.release_block(event.ends_at)
                    state.event = None
                    state.next_cast_at = event.ends_at + cooldown
                continue

            if not phase and (now < state.next_cast_at or monster.is_stunned(now)):
                continue
            event = make_event(monster, allies, now, damage_tiles, ground_tiles, phase=phase)
            if event is None:
                continue
            if phase:
                state.phase_started = True
                monster.half_health_invulnerable_until = max(monster.half_health_invulnerable_until, event.impact_at)
                self._guard_events.pop(key, None)
                if event.kind == "bat" and not monster.airborne:
                    monster.airborne = True
                    monster.release_block(now)
            state.event = event
            state.resolved = False
            resume_at = event.impact_at + .35 if event.kind == "bat" else event.ends_at
            monster.apply_stun(now, resume_at - now)
            # The warned origin is already fixed, so discard movement elapsed before this cast tick.
            monster._movement_time = now

    @staticmethod
    def _resolve(event, allies, damage_scale, now):
        monster = event.monster
        if event.kind == "bat":
            monster.airborne = False
            if event.landing_index is not None:
                monster.pos[:] = event.target
                monster.routeIndex = event.landing_index + 1
        damage = round(monster.damage * damage_scale)
        for ally in allies:
            if _tile(ally.pos) not in event.cells:
                continue
            ward = max((source.ward_reduction_for(ally, event.impact_at) for source in allies), default=0.0)
            ally.receive_attack(damage, event.impact_at, attacker=monster,
                                minimum_hp=0 if monster.lethal_attacks else 1,
                                heavy=True, ward_reduction=ward)
            if ally.hp == 0:
                ally.deployed = False
                ally.reset_animation(now)
