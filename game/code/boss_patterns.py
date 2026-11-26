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
_FIRST_CAST_DELAY = 2.5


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


def _drill_event(monster, allies, now, damage_tiles, ground_tiles):
    dx, dy = _forward(monster)
    x, y = _tile(monster.pos)
    if monster.blockedBy is not None:
        x, y = _tile(monster.blockedBy.pos)
    elif dx:
        x = floor(monster.pos[0] + 1e-9) + 1 if dx > 0 else ceil(monster.pos[0] - 1e-9) - 1
    elif dy:
        y = floor(monster.pos[1] + 1e-9) + 1 if dy > 0 else ceil(monster.pos[1] - 1e-9) - 1

    if (x, y) not in damage_tiles:
        return None
    cells = tuple(cell for cell in ((x, y), (x + dx, y + dy)) if cell in damage_tiles)
    if not any(_tile(ally.pos) in cells for ally in allies):
        return None
    impact_at = now + 1.25
    return BossPatternEvent("drill", monster, cells, tuple(monster.pos), cells[-1], now, impact_at, impact_at + 4)


def _bat_event(monster, allies, now, damage_tiles, ground_tiles):
    # Stay on the same walking segment, including on maps whose routes use portals.
    for index in (monster.routeIndex, monster.routeIndex - 1):
        if not 0 <= index < len(monster.route) - 1:
            continue
        if index == monster.routeIndex and index in monster.teleports:
            continue
        target = tuple(monster.route[index])
        if target not in ground_tiles or dist(monster.pos, target) > 1.25:
            continue
        dx, dy = _forward(monster)
        x, y = target
        cells = tuple(cell for cell in (target, (x + dy, y + dx), (x - dy, y - dx)) if cell in damage_tiles)
        impact_at = now + 1.25
        return BossPatternEvent("bat", monster, cells, tuple(monster.pos), target, now, impact_at, impact_at + 5, index)
    return None


def _lamp_event(monster, allies, now, damage_tiles, ground_tiles):
    target = min((ally for ally in allies if _tile(ally.pos) in damage_tiles),
                 key=lambda ally: (dist(monster.pos, ally.pos), _tile(ally.pos)), default=None)
    if target is None:
        return None
    x, y = _tile(target.pos)
    cells = tuple((x + dx, y + dy) for dx, dy in _CROSS if (x + dx, y + dy) in damage_tiles)
    impact_at = now + 2
    return BossPatternEvent("lamp", monster, cells, tuple(monster.pos), (x, y), now, impact_at, impact_at + .75)


_CASTS = {
    _DRILL: (_drill_event, 4.0, 1.5),
    _BAT: (_bat_event, 3.5, 1.4),
    _LAMP: (_lamp_event, 5.0, 1.4),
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
        if event is not None and monster.hp > 0 and not monster.reachedGoal and event.started_at <= now < event.ends_at:
            return event
        return None

    def visuals(self, now):
        for state in self._states.values():
            event = self.active(state.monster, now)
            if event is not None:
                yield event
        yield from (event for event in self._guard_events.values() if event.started_at <= now < event.ends_at)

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
            if event is not None:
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

            if now < state.next_cast_at or monster.is_stunned(now):
                continue
            event = make_event(monster, allies, now, damage_tiles, ground_tiles)
            if event is None:
                continue
            state.event = event
            state.resolved = False
            resume_at = event.ends_at if event.kind in ("drill", "lamp") else event.impact_at + .35
            monster.apply_stun(now, resume_at - now)
            # The warned origin is already fixed, so discard movement elapsed before this cast tick.
            monster._movement_time = now

    @staticmethod
    def _resolve(event, allies, damage_scale, now):
        monster = event.monster
        if event.kind == "bat":
            monster.airborne = False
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
