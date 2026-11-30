"""Castle boss casts with shared warning, collision, and motion clocks."""

from dataclasses import dataclass, field
from math import dist, floor
from typing import TYPE_CHECKING

from boss_phases import CASTLE_OVERLORD, CASTLE_VULNERABILITY_MULTIPLIER, CASTLE_VULNERABILITY_SECONDS

if TYPE_CHECKING:
    from character import Player
    from monster import Monster


POISON = "castle-poison"
FIREBALL = "castle-fireball"
SEAL = "castle-seal"
SEAL_BREAK = "castle-seal-break"
SEAL_HITS = 6
SEAL_WINDUP = 3.8

_FIRST_CAST_DELAY = 3.4
_CAST_COOLDOWN = 3.15
_POISON_TICK = .95
_POISON_TICKS = 4
_FIREBALL_SPEED = 5.0
_FIREBALL_SECOND_WAVE_DELAY = .8
_SEAL_STAGGER = .9
_RECOVERY = .61
# Seal preparation is renewed each tick so an interruption can end it early.
_SEAL_HOLD = .06
_EPSILON = 1e-9

Tile = tuple[int, int]
Point = tuple[float, float]


def _tile(point) -> Tile:
    return tuple(floor(value + .5) for value in point)


def _active_allies(allies):
    return tuple(ally for ally in allies if ally.deployed and ally.hp > 0)


def _strike(monster, ally, allies, damage, at, now, *, heavy=False):
    ward = max((source.ward_reduction_for(ally, at, damage_type="arts") for source in _active_allies(allies)),
               default=0.0)
    ally.receive_attack(max(1, round(monster.damage * damage)), at, attacker=monster,
                        minimum_hp=0 if monster.lethal_attacks else 1, heavy=heavy, ward_reduction=ward,
                        damage_type="arts")
    if ally.hp == 0:
        ally.deployed = False
        ally.reset_animation(now)


@dataclass
class CastleFireball:
    """Each crossed tile has a scheduled arrival shared by damage and VFX."""

    path: tuple[Point, ...]
    starts_at: float
    arrivals: tuple[float, ...]
    hit_at: float | None = None
    hit_cell: Tile | None = None
    _next_cell: int = 1
    _last_resolved: float | None = None

    @classmethod
    def launch(cls, origin, cells, starts_at):
        path = (origin, *cells)
        times = [starts_at]
        for start, end in zip(path, path[1:]):
            times.append(times[-1] + dist(start, end) / _FIREBALL_SPEED)
        return cls(path, starts_at, tuple(times))

    @property
    def ends_at(self):
        return self.arrivals[-1]

    def position(self, now: float) -> Point | None:
        """Point on the same polyline whose tile arrivals drive collision."""
        if now < self.starts_at or now >= self.ends_at or (self.hit_at is not None and now >= self.hit_at):
            return None
        for index in range(1, len(self.arrivals)):
            start, end = self.arrivals[index - 1:index + 1]
            if now < end:
                amount = (now - start) / (end - start)
                return tuple(a + (b - a) * amount for a, b in zip(self.path[index - 1], self.path[index], strict=True))
        return None

    def resolve(self, monster, allies, now, *, advance_hostile=None):
        if now < self.starts_at or self.hit_at is not None or self._next_cell >= len(self.path):
            return
        start = self.starts_at if self._last_resolved is None else self._last_resolved
        self._last_resolved = now
        if advance_hostile is None or now <= start:
            self._cross_tiles(monster, allies, now)
            return

        def move(travel, wall_time):
            nonlocal start
            delay = wall_time - start - travel
            start = wall_time
            if delay > _EPSILON:
                self.arrivals = tuple(arrival + delay for arrival in self.arrivals)
            self._cross_tiles(monster, allies, wall_time)
            return self.hit_at is not None or self._next_cell >= len(self.path)

        finished = advance_hostile(start, now, self.position, move)
        if finished and self.hit_at is None and self._next_cell < len(self.path):
            self.hit_at = now

    def _cross_tiles(self, monster, allies, now):
        while self.hit_at is None and self._next_cell < len(self.path):
            arrival = self.arrivals[self._next_cell]
            if arrival > now + _EPSILON:
                return
            cell = self.path[self._next_cell]
            self._next_cell += 1
            target = next((ally for ally in allies if ally.deployed and ally.hp > 0 and _tile(ally.pos) == cell), None)
            if target is not None:
                self.hit_at, self.hit_cell = arrival, cell
                _strike(monster, target, allies, 1.05, arrival, now, heavy=True)


@dataclass
class CastleBossEvent:
    kind: str
    monster: "Monster"
    cells: tuple[Tile, ...]
    origin: Point
    target: Point
    facing: str
    started_at: float
    impact_at: float
    ends_at: float
    hits_left: int = 0
    fireballs: tuple[CastleFireball, ...] = ()


@dataclass
class _CastleState:
    monster: "Monster"
    next_cast_at: float
    event: CastleBossEvent | None = None
    contribution: dict[int, int] = field(default_factory=dict)
    next_regular: str = POISON
    seal_cast: bool = False
    resolved: bool = False
    poison_ticks: int = 0
    vulnerable_until: float = 0.0


def _aim(monster, target) -> tuple[Tile, str]:
    dx, dy = (end - start for start, end in zip(monster.pos, target, strict=True))
    if abs(dx) <= _EPSILON:
        facing = "left" if monster.direction == "left" else "right"
    else:
        facing = "left" if dx < 0 else "right"
    if abs(dy) > abs(dx):
        return (0, 1 if dy > 0 else -1), facing
    return (-1 if facing == "left" else 1, 0), facing


def _front_cell(origin_cell, forward, depth, side=0) -> Tile:
    x, y = origin_cell
    dx, dy = forward
    return x + dx * depth - dy * side, y + dy * depth + dx * side


def _poison_event(state, allies, damage_tiles, now):
    monster = state.monster
    target = min(allies, key=lambda ally: (-state.contribution.get(id(ally), 0), dist(ally.pos, monster.pos),
                                          _tile(ally.pos)))
    x, y = _tile(target.pos)
    cells = tuple(cell for cell in ((x, y), (x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)) if cell in damage_tiles)
    _, facing = _aim(monster, target.pos)
    impact_at = now + 1.65
    return CastleBossEvent(POISON, monster, cells, tuple(monster.pos), (x, y), facing, now,
                           impact_at, impact_at + _POISON_TICKS * _POISON_TICK)


def _fireball_event(monster, target, board, damage_tiles, now):
    origin = tuple(monster.pos)
    forward, facing = _aim(monster, target)
    origin_cell = _tile(origin)
    lanes = []
    for side in (-1, 0, 1):
        # A blocker can share the boss's rounded tile. Keep it in the center lane.
        first = 0 if side == 0 and origin_cell == _tile(target) else 1
        lane = []
        for depth in range(first, 8):
            cell = _front_cell(origin_cell, forward, depth, side)
            if cell not in board:
                break
            lane.append(cell)
        if any(cell in damage_tiles for cell in lane):
            lanes.append(lane)
    if not lanes:
        return None
    impact_at = now + 1.65
    fireballs = tuple(CastleFireball.launch(origin, lane, starts_at)
                      for starts_at in (impact_at, impact_at + _FIREBALL_SECOND_WAVE_DELAY)
                      for lane in lanes)
    cells = tuple(dict.fromkeys(cell for lane in lanes for cell in lane if cell in damage_tiles))
    ends_at = max(max(shot.ends_at for shot in fireballs) + .3,
                  impact_at + _FIREBALL_SECOND_WAVE_DELAY + _RECOVERY)
    return CastleBossEvent(FIREBALL, monster, cells, origin, tuple(target), facing, now,
                           impact_at, ends_at, fireballs=fireballs)


def _seal_event(monster, target, damage_tiles, now):
    origin = tuple(monster.pos)
    origin_cell = _tile(origin)
    target_cell = _tile(target)
    forward, facing = _aim(monster, target)
    cells = [_front_cell(origin_cell, forward, depth, side) for depth in (1, 2, 3) for side in (-1, 0, 1)]
    if origin_cell == target_cell:
        cells.insert(0, origin_cell)
    warned = tuple(cell for cell in cells if cell in damage_tiles)
    # If the deployable floor bends away from the boss, seal the aimed tile itself.
    if not warned and target_cell in damage_tiles:
        warned = (target_cell,)
    impact_at = now + SEAL_WINDUP
    return CastleBossEvent(SEAL, monster, warned,
                           origin, tuple(target), facing, now, impact_at, impact_at + _RECOVERY, SEAL_HITS)


class CastleBossPatterns:
    def __init__(self):
        self._states: dict[int, _CastleState] = {}
        self._roster: tuple["Player", ...] = ()
        self._last_time: float | None = None

    def clear(self):
        self._states.clear()
        self._roster = ()
        self._last_time = None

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

    def before_damage(self, monster, amount, now):
        state = self._states.get(id(monster))
        if state is not None and amount > 0 and now < state.vulnerable_until:
            return round(amount * CASTLE_VULNERABILITY_MULTIPLIER)
        return amount

    def record_hit(self, monster, now, *, dealt, source=None, source_pos=None, profile=None):
        """Receive only real positive attacks from PlayerCombat, including blocked hits."""
        if monster.profile != CASTLE_OVERLORD or monster.hp <= 0 or monster.reachedGoal:
            return
        state = self._states.setdefault(id(monster), _CastleState(monster, now + _FIRST_CAST_DELAY))
        if dealt > 0:
            if source is None and source_pos is not None:
                source = next((ally for ally in self._roster if ally.deployed and ally.profile == profile
                               and tuple(ally.pos) == tuple(source_pos)), None)
            if source is not None:
                identity = id(source)
                state.contribution[identity] = state.contribution.get(identity, 0) + dealt
        event = state.event
        if event is None or event.kind != SEAL or now < event.started_at or now + _EPSILON >= event.impact_at:
            return
        event.hits_left -= 1
        if event.hits_left == 0:
            monster.hit_armor = 0
            state.vulnerable_until = now + CASTLE_VULNERABILITY_SECONDS
            state.event = CastleBossEvent(SEAL_BREAK, monster, event.cells, event.origin, event.target, event.facing,
                                          now, now, now + _SEAL_STAGGER)
            monster.apply_stun(now, _SEAL_STAGGER)

    def update(self, monsters, allies, now, *, damage_tiles, ground_tiles, advance_hostile=None):
        if self._last_time is not None and now < self._last_time:
            self.clear()
        self._last_time = now
        self._roster = tuple(allies)
        targets = tuple(ally for ally in _active_allies(self._roster) if _tile(ally.pos) in damage_tiles)
        active = {id(monster): monster for monster in monsters
                  if monster.profile == CASTLE_OVERLORD and monster.hp > 0 and not monster.reachedGoal}
        self._states = {identity: state for identity, state in self._states.items() if identity in active}
        for identity, monster in active.items():
            state = self._states.setdefault(identity, _CastleState(monster, now + _FIRST_CAST_DELAY))
            phase = not state.seal_cast and monster.hp <= (monster.maxHp + 1) // 2 and bool(damage_tiles)
            if not phase:
                if state.event is not None:
                    self._update_event(state, now, advance_hostile=advance_hostile)
                    continue
                if not targets or monster.is_stunned(now) or now < state.next_cast_at:
                    continue
            target = (monster.blockedBy if any(monster.blockedBy is ally for ally in targets)
                      else min(targets, key=lambda ally: (dist(monster.pos, ally.pos), _tile(ally.pos)), default=None))
            if phase:
                # Phase changes replace the previous cast and its remaining projectiles or damage ticks.
                point = (target.pos if target is not None
                         else min(damage_tiles, key=lambda cell: (dist(monster.pos, cell), cell)))
                state.seal_cast = True
                if monster.half_health_started_at is not None:
                    immunity = monster.half_health_invulnerable_until - monster.half_health_started_at
                    monster.half_health_invulnerable_until = now + immunity
                self._begin(state, _seal_event(monster, point, damage_tiles, now), now, _SEAL_HOLD)
                continue
            if state.next_regular == POISON:
                event = _poison_event(state, targets, damage_tiles, now)
                self._begin(state, event, now, event.impact_at - now + _RECOVERY)
                state.next_regular = FIREBALL
                continue
            event = _fireball_event(monster, target.pos, ground_tiles | damage_tiles, damage_tiles, now)
            if event is None:
                # Try again from the next part of the walk rather than firing into a wall.
                state.next_cast_at = now + .25
                continue
            self._begin(state, event, now, event.impact_at - now + _FIREBALL_SECOND_WAVE_DELAY + _RECOVERY)
            state.next_regular = POISON

    @staticmethod
    def _begin(state, event, now, hold):
        state.event = event
        state.resolved = False
        state.poison_ticks = 0
        state.monster.apply_stun(now, hold)
        state.monster._movement_time = now

    def _update_event(self, state, now, *, advance_hostile=None):
        event, monster = state.event, state.monster
        if event.kind == POISON:
            while state.poison_ticks < _POISON_TICKS:
                tick_at = event.impact_at + state.poison_ticks * _POISON_TICK
                if tick_at > now + _EPSILON:
                    break
                state.poison_ticks += 1
                for ally in _active_allies(self._roster):
                    if _tile(ally.pos) in event.cells:
                        _strike(monster, ally, self._roster, .40, tick_at, now)
        elif event.kind == FIREBALL:
            for shot in event.fireballs:
                shot.resolve(monster, self._roster, now, advance_hostile=advance_hostile)
                if shot.hit_at is None:
                    event.ends_at = max(event.ends_at, shot.ends_at + .3)
        elif event.kind == SEAL:
            if now + _EPSILON < event.impact_at:
                monster.apply_stun(now, _SEAL_HOLD)
                monster._movement_time = now
            elif not state.resolved:
                state.resolved = True
                monster.apply_stun(now, max(0.0, event.ends_at - now))
                monster._movement_time = min(now, event.ends_at)
                for ally in _active_allies(self._roster):
                    if _tile(ally.pos) in event.cells:
                        _strike(monster, ally, self._roster, 2.10, event.impact_at, now, heavy=True)
        if now >= event.ends_at:
            state.event = None
            state.next_cast_at = event.ends_at + _CAST_COOLDOWN
