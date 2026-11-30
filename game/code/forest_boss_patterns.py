"""Forest boss attacks, route charges, and destructible roots."""

from dataclasses import dataclass
from math import dist, floor

from monster import Monster


FOREST_SPLIT_BOSS = "forest-split-boss"
FOREST_WARDEN_BOSS = "forest-warden-boss"
FOREST_ANTLER_BOSS = "forest-antler-boss"
FOREST_CARAPACE_BOSS = "forest-carapace-boss"
FOREST_WARDEN_FIST = "forest-warden-fist"

_OPENING = {
    FOREST_SPLIT_BOSS: 2.6,
    FOREST_WARDEN_BOSS: 2.6,
    FOREST_ANTLER_BOSS: 2.6,
    FOREST_CARAPACE_BOSS: 2.6,
    FOREST_WARDEN_FIST: 1.25,
}
_COOLDOWNS = {
    FOREST_SPLIT_BOSS: 7.2,
    FOREST_WARDEN_BOSS: 7.0,
    FOREST_ANTLER_BOSS: 7.4,
    FOREST_CARAPACE_BOSS: 4.0,
    FOREST_WARDEN_FIST: 4.7,
}
_PHASE_RECOVERY = 1.0
_DAMAGE = {
    "forest-root-lash": 1.4,
    "warden-slam": 1.55,
    "warden-fist-smash": 1.3,
    "antler-charge": 1.6,
}
_CARDINAL = ((1, 0), (0, 1), (-1, 0), (0, -1))
_FACING = dict(zip(("right", "up", "left", "down"), _CARDINAL))
_SPORE_SECONDS = 6.0
_SPORE_MULTIPLIER = .7


@dataclass(frozen=True)
class ForestBossEvent:
    """A locked clock and footprint shared by combat and the battle renderer."""

    kind: str
    monster: Monster
    cells: tuple[tuple[int, int], ...]
    origin: tuple[float, float]
    target: tuple[float, float]
    started_at: float
    impact_at: float
    ends_at: float
    paths: tuple[tuple[tuple[float, float], ...], ...] = ()
    affected_groups: tuple[tuple[tuple[int, int], ...], ...] = ()
    auxiliary: Monster | None = None
    landing_index: int | None = None


@dataclass
class _ForestState:
    monster: Monster
    next_cast_at: float
    event: ForestBossEvent | None = None
    impact_resolved: bool = False
    phase_started: bool = False
    phase_ready_at: float = 0.0
    fist: Monster | None = None
    fist_break_emitted: bool = False


def _tile(point):
    return tuple(floor(value + .5) for value in point)


def _facing_to(monster, cell):
    dx, dy = cell[0] - monster.pos[0], cell[1] - monster.pos[1]
    if abs(dx) > abs(dy):
        return (1 if dx > 0 else -1), 0
    if abs(dy) > 1e-9:
        return 0, (1 if dy > 0 else -1)
    return _FACING.get(monster.direction, (1, 0))


def _aim(monster, occupied, reach):
    return min((cell for cell in occupied if dist(monster.pos, cell) <= reach),
               key=lambda cell: (dist(monster.pos, cell), cell), default=None)


def _new_event(kind, monster, cells, target, now, windup, recovery, **kwargs):
    return ForestBossEvent(kind, monster, tuple(cells), tuple(monster.pos), target,
                           now, now + windup, now + windup + recovery, **kwargs)


def _root_lash(monster, occupied, damage_tiles, now, *, phase):
    target = _aim(monster, occupied, 2.3)
    x, y = _tile(monster.pos)
    if target is None and phase:
        dx, dy = _FACING.get(monster.direction, (1, 0))
        ahead = (x + dx, y + dy)
        target = min(damage_tiles, key=lambda cell: (dist(cell, ahead), cell), default=None)
    if target is None:
        return None
    dx, dy = _facing_to(monster, target)
    cells = (target, (x + dx, y + dy), (x + 2 * dx, y + 2 * dy))
    if phase:
        cells += ((x + dx - dy, y + dy + dx), (x + dx + dy, y + dy - dx))
    footprint = tuple(dict.fromkeys(cell for cell in cells if cell in damage_tiles))
    return _new_event("forest-root-lash", monster, footprint, target, now, 1.45, .58)


def _warden_slam(state, occupied, damage_tiles, now):
    monster = state.monster
    target = _aim(monster, occupied, 1.65)
    if target is None:
        return None
    x, y = target
    dx, dy = _facing_to(monster, target)
    # With the fist gone, the one remaining arm can only strike the core tile.
    crippled = state.fist is not None and state.fist.hp <= 0
    cells = (target,) if crippled else (target, (x - dy, y + dx), (x + dy, y - dx))
    kind = "warden-fist-smash" if monster.profile == FOREST_WARDEN_FIST else "warden-slam"
    return _new_event(kind, monster, (cell for cell in cells if cell in damage_tiles),
                      target, now, 1.25 if kind == "warden-fist-smash" else 1.6, .66)


def _warden_detach(state, occupied, ground_tiles, now):
    monster = state.monster
    origin = _tile(monster.pos)
    route = {tuple(point) for point in monster.route}
    nearby = [cell for cell in ground_tiles if cell != origin and dist(origin, cell) <= 2.25]
    if not nearby:
        nearby = ground_tiles
    if not nearby:
        return None
    target = min(nearby, key=lambda cell: (cell in occupied, cell in route, dist(origin, cell), cell))
    return _new_event("warden-detach", monster, (), target, now, 1.15, .66)


def _antler_charge(state, blockers, ground_tiles, damage_tiles, branch_paths, now, *, echo):
    monster = state.monster
    origin = tuple(monster.pos)
    route_index = monster.routeIndex
    primary = [origin]
    # Respect a defender already stopping the boss, even if the path cursor has
    # advanced past that defender's tile after a previous charge.
    standing_tile = _tile(monster.blockedBy.pos) if monster.blockedBy is not None else _tile(origin)
    standing_index = route_index - 1
    if (standing_tile in blockers and 0 <= standing_index < len(monster.route)
            and tuple(monster.route[standing_index]) == standing_tile
            and dist(origin, standing_tile) < .5):
        primary.append(standing_tile)
        landing_index = standing_index
    else:
        # The finish tile is left to ordinary movement and normal leak handling.
        for index in range(route_index, min(route_index + 3, len(monster.route) - 1)):
            tile = tuple(monster.route[index])
            if tile not in ground_tiles or index in monster.teleports:
                break
            primary.append(tile)
            if tile in blockers:
                break
        landing_index = route_index + len(primary) - 2
    if len(primary) == 1 and echo and route_index >= 2:
        back_index = route_index - 2
        step_back = tuple(monster.route[back_index])
        if step_back in ground_tiles and dist(origin, step_back) <= 1.6 and route_index - 1 not in monster.teleports:
            primary.append(step_back)
            landing_index = back_index
    if len(primary) == 1 and echo:
        # The echo can still travel when the main body is beside an exit or jump.
        primary.append(origin)
        landing_index = route_index - 1
    if len(primary) == 1:
        return None

    paths = (tuple(primary),)
    if echo:
        primary_tiles = set(primary[1:])
        valid_branches = [tuple(tuple(cell) for cell in branch[:4]) for branch in branch_paths
                          if len(branch) >= 3 and all(tuple(cell) in ground_tiles for cell in branch[:4])]
        if valid_branches:
            alternate = min(valid_branches,
                            key=lambda branch: (len(primary_tiles.intersection(branch)), dist(origin, branch[0])))
            if not primary_tiles.issuperset(alternate[1:]):
                paths += (alternate,)

    cells = tuple(dict.fromkeys(_tile(point) for path in paths for point in path if _tile(point) in damage_tiles))
    if not cells:
        return None
    return _new_event("antler-charge", monster, cells, primary[-1], now, 1.75, .55,
                      paths=paths, landing_index=landing_index)


def _spore_cloud(monster, occupied, damage_tiles, now, *, phase):
    anchor = _aim(monster, occupied, 3.5)
    origin = _tile(monster.pos)
    if anchor is None and phase:
        anchor = origin
    if anchor is None:
        return None
    ax, ay = anchor
    options = []
    for x, y in sorted(damage_tiles):
        if dist((x + .5, y + .5), origin) > 3.2:
            continue
        cells = tuple(cell for cell in ((x, y), (x + 1, y), (x, y + 1), (x + 1, y + 1))
                      if cell in damage_tiles)
        if len(cells) < 2:
            continue
        options.append(((x + .5, y + .5), cells))
    if not options and phase:
        nearest = min(damage_tiles, key=lambda cell: (dist(cell, origin), cell), default=None)
        if nearest is not None:
            options.append((nearest, (nearest,)))
    if not options:
        return None
    first_center, first = min(options, key=lambda option: (
        anchor not in option[1], -len(occupied.intersection(option[1])), dist(option[0], (ax, ay)), option[0],
    ))
    separated = [(center, group) for center, group in options
                 if all(dist(a, b) > 1 for a in first for b in group)]
    if not separated:
        separated = [(center, group) for center, group in options if set(first).isdisjoint(group)]
    if not separated:
        if not phase:
            return None
        return _new_event("spore-cloud", monster, first, first_center, now, 1.9, _SPORE_SECONDS,
                          affected_groups=(first,), paths=((tuple(monster.pos), first_center),))
    second_center, second = min(separated, key=lambda option: (
        not bool(occupied.intersection(option[1])), dist(origin, option[0]), -dist(first_center, option[0]), option[0],
    ))
    return _new_event("spore-cloud", monster, first + second, first_center, now, 1.9, _SPORE_SECONDS,
                      affected_groups=(first, second), paths=((tuple(monster.pos), first_center),
                                                               (tuple(monster.pos), second_center)))


class ForestBossPatterns:
    """Run intermittent specials without changing a boss's ordinary attacks."""

    def __init__(self):
        self._states: dict[int, _ForestState] = {}
        self._clouds: list[ForestBossEvent] = []
        self._breaks: list[ForestBossEvent] = []

    def clear(self):
        self._states.clear()
        self._clouds.clear()
        self._breaks.clear()

    def is_detached(self, monster):
        state = self._states.get(id(monster))
        return state is not None and state.fist is not None

    def visuals(self, now):
        for state in self._states.values():
            event = state.event
            if (event is not None and state.monster.hp > 0 and not state.monster.reachedGoal
                    and event.started_at <= now < event.ends_at
                    and (event.kind != "spore-cloud" or not state.impact_resolved)):
                yield event
        yield from (event for event in (*self._clouds, *self._breaks) if event.started_at <= now < event.ends_at)

    def update(self, monsters, allies, now, *, damage_tiles, ground_tiles, branch_paths):
        active = {id(monster): monster for monster in monsters if monster.profile in _OPENING
                  and monster.hp > 0 and not monster.reachedGoal}
        self._clouds[:] = [event for event in self._clouds if now < event.ends_at]
        self._breaks[:] = [event for event in self._breaks if now < event.ends_at]
        for key, state in self._states.items():
            fist = state.fist
            if fist is None:
                continue
            if key not in active and fist.hp > 0:
                fist.hp = 0
                active.pop(id(fist), None)
            if fist.hp <= 0 and not state.fist_break_emitted:
                self._breaks.append(_new_event("warden-fist-break", fist, (), tuple(fist.pos), now, 0, .66,
                                               auxiliary=state.monster))
                state.fist_break_emitted = True
        self._states = {key: state for key, state in self._states.items() if key in active}

        allies = tuple(ally for ally in allies if ally.deployed and ally.hp > 0)
        occupied = {_tile(ally.pos) for ally in allies if _tile(ally.pos) in damage_tiles}
        blockers = {_tile(ally.pos) for ally in allies if ally.canStop > 0 and _tile(ally.pos) in ground_tiles}
        spawned = []
        for key, monster in active.items():
            if key not in self._states:
                self._states[key] = _ForestState(monster, now + _OPENING[monster.profile])
            state = self._states[key]
            forced_phase = not state.phase_started and monster.half_health_started_at is not None
            if forced_phase:
                # Drop a regular windup. Spore patches that already landed remain active.
                state.event = None
            event = state.event
            if event is not None and not state.impact_resolved and now >= event.impact_at:
                fist = self._impact(state, event, allies, now)
                if fist is not None:
                    spawned.append(fist)
                state.impact_resolved = True
            if event is not None and now >= event.ends_at:
                state.event = None
                cooldown = 2.25 if event.kind == "warden-detach" else _COOLDOWNS[monster.profile]
                state.next_cast_at = event.ends_at + cooldown
                state.phase_ready_at = event.ends_at + _PHASE_RECOVERY
            if not forced_phase and (state.event is not None or monster.is_stunned(now)):
                continue
            phase = forced_phase or (not state.phase_started and monster.hp <= (monster.maxHp + 1) // 2
                                     and monster.profile in (FOREST_WARDEN_BOSS, FOREST_ANTLER_BOSS))
            if not forced_phase and now < (state.phase_ready_at if phase else state.next_cast_at):
                continue
            event = self._plan(state, occupied, blockers, damage_tiles, ground_tiles, branch_paths, now, phase=phase)
            if event is None:
                continue
            state.event = event
            state.impact_resolved = False
            if phase:
                state.phase_started = True
            if forced_phase:
                monster.half_health_invulnerable_until = max(monster.half_health_invulnerable_until, event.impact_at)
            if event.target[0] != event.origin[0]:
                monster.direction = "right" if event.target[0] > event.origin[0] else "left"
            resume_at = event.impact_at + .65 if event.kind == "spore-cloud" else event.ends_at
            monster.apply_stun(now, resume_at - now)
            # Warning positions are frozen before ordinary monster movement is sampled.
            monster._movement_time = now

        if self._clouds:
            for ally in allies:
                cell = _tile(ally.pos)
                remaining = max((event.ends_at - now for event in self._clouds if cell in event.cells), default=0)
                if remaining > 0:
                    ally.apply_attack_slow(now, min(.12, remaining), _SPORE_MULTIPLIER)
        return spawned

    @staticmethod
    def _plan(state, occupied, blockers, damage_tiles, ground_tiles, branch_paths, now, *, phase):
        monster = state.monster
        if monster.profile == FOREST_SPLIT_BOSS:
            return _root_lash(monster, occupied, damage_tiles, now, phase=phase)
        if monster.profile == FOREST_ANTLER_BOSS:
            if occupied or phase:
                return _antler_charge(state, blockers, ground_tiles, damage_tiles, branch_paths, now, echo=phase)
            return None
        if monster.profile == FOREST_CARAPACE_BOSS:
            return _spore_cloud(monster, occupied, damage_tiles, now, phase=phase)
        if phase:
            return _warden_detach(state, occupied, ground_tiles, now)
        return _warden_slam(state, occupied, damage_tiles, now)

    def _impact(self, state, event, allies, now):
        monster = event.monster
        if event.kind == "warden-detach":
            fist = Monster(profile=FOREST_WARDEN_FIST, hp=42, moveSpeed=0, attackSpeed=.78, damage=5,
                           attack_hit_phase=.5, pos=list(event.target), direction=monster.direction,
                           attackRange=[[0, 0], *[list(point) for point in _CARDINAL]],
                           lethal_attacks=monster.lethal_attacks)
            fist.reset_animation(now)
            state.fist = fist
            return fist
        if event.kind == "spore-cloud":
            if now < event.ends_at:
                self._clouds.append(event)
            return None
        if event.kind == "antler-charge":
            monster.release_block(event.impact_at)
            monster.pos[:] = event.target
            monster.routeIndex = event.landing_index + 1
            monster._movement_time = now

        damage = max(1, round(monster.damage * _DAMAGE[event.kind]))
        for ally in allies:
            if _tile(ally.pos) not in event.cells:
                continue
            ward = max((source.ward_reduction_for(ally, event.impact_at) for source in allies), default=0.0)
            ally.receive_attack(damage, event.impact_at, attacker=monster, heavy=True,
                                minimum_hp=0 if monster.lethal_attacks else 1, ward_reduction=ward)
            if ally.hp == 0:
                ally.deployed = False
                ally.reset_animation(now)
        return None
