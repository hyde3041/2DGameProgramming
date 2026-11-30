from dataclasses import dataclass, field
from math import dist, floor, hypot, isfinite
import random
from typing import ClassVar

from character import Player


BLOCK_RADIUS = 0.45  # Contact half-width in tiles, inside the blocker's own cell.
SPLIT_BLOOM = "split-bloom"
BLOOM_SPROUT = "bloom-sprout"
SPLIT_CHILD_COUNT = 2


@dataclass
class TravelMeter:
    """Tile distance physically traveled during one cannon mark, excluding teleport jumps."""
    starts_at: float
    ends_at: float
    distance: float = 0.0


def update_monsters(monsters, characters, now: float, *, blockers=None, launch_projectile=None):
    """Update blocking, movement and attacks using the same battle clock."""
    characters = tuple(characters)
    for character in characters:
        character.expire_defender_stance(now)
    ground_characters = characters if blockers is None else blockers
    blockers = [character for character in ground_characters
                if character.deployed and character.hp > 0 and character.canStop > 0]
    slots = {id(character): character.canStop for character in blockers}
    # Keep existing targets before considering any new arrivals.
    for monster in monsters:
        blocker = monster.blockedBy
        if blocker is None:
            continue
        if (monster.hp > 0 and not monster.reachedGoal and not monster.airborne
                and slots.get(id(blocker), 0) > 0
                and all(abs(a - b) <= BLOCK_RADIUS + 1e-9 for a, b in zip(monster.pos, blocker.pos))):
            slots[id(blocker)] -= 1
        else:
            monster.release_block(now)

    for monster in monsters:
        was_blocked = monster.blockedBy is not None
        available = [character for character in blockers if character.hp > 0 and slots[id(character)] > 0]
        monster.update(now, blockers=available, allies=characters, launch_projectile=launch_projectile)
        if not was_blocked and monster.blockedBy is not None:
            slots[id(monster.blockedBy)] -= 1
        monster.try_attack(characters, now=now)

    for monster in monsters:
        if monster.blockedBy is not None and monster.blockedBy.hp <= 0:
            monster.release_block(now)


@dataclass(kw_only=True)
class Monster:
    race: ClassVar[str] = "monster"

    attackSpeed: float  # Attacks per second.
    damage: int
    hp: int
    maxHp: int | None = None
    attackDelay: float = 1.0  # Walking seconds after a free attack finishes.
    attack_hit_phase: float = 0.5  # Fraction of the animation before the strike lands.
    lethal_attacks: bool = True
    moveSpeed: float = 0.6  # Tiles per battle second.
    profile: str = ""
    pos: list[float] = field(default_factory=lambda: [0.0, 0.0])
    direction: str = "right"
    # Canonical offsets while facing down, with negative y pointing down.
    attackRange: list[list[int]] = field(default_factory=lambda: [[0, 0], [0, -1]])
    state: str = "walk"
    airborne: bool = False
    projectile_speed: float = 0.0
    damage_type: str = "physical"
    split_side: int = field(default=0, compare=False)  # Separates twin sprites without moving their hit positions.
    hit_armor: int = 0
    max_hit_armor: int = field(default=0, init=False)
    half_health_started_at: float | None = field(default=None, init=False, compare=False)
    half_health_invulnerable_until: float = field(default=0.0, init=False, compare=False)
    spawnPos: list[float] = field(default_factory=list, init=False)
    goalPos: list[float] = field(default_factory=list, init=False)
    route: list[list[float]] = field(default_factory=list, init=False)
    teleports: set[int] = field(default_factory=set, init=False)
    routeIndex: int = field(default=0, init=False)
    reachedGoal: bool = field(default=False, init=False)
    blockedBy: Player | None = field(default=None, init=False, repr=False, compare=False)
    _has_split: bool = field(default=False, init=False, repr=False, compare=False)
    _walk_phase: float = field(default_factory=lambda: random.random(), init=False, repr=False, compare=False)
    _movement_time: float | None = field(default=None, init=False, repr=False, compare=False)
    _animation_time: float = field(default=0.0, init=False, repr=False, compare=False)
    _state_started_at: float | None = field(default=None, init=False, repr=False, compare=False)
    _attack_ends_at: float | None = field(default=None, init=False, repr=False, compare=False)
    _attack_target: Player | None = field(default=None, init=False, repr=False, compare=False)
    _last_hit_cycle: int = field(default=-1, init=False, repr=False, compare=False)
    _next_attack_at: float = field(default=0.0, init=False, repr=False, compare=False)
    _stuns: list[tuple[float, float]] = field(default_factory=list, init=False, repr=False, compare=False)
    _slows: list[tuple[float, float, float]] = field(default_factory=list, init=False, repr=False, compare=False)
    _stun_recovery_at: float | None = field(default=None, init=False, repr=False, compare=False)
    curse_doll: object | None = field(default=None, init=False, repr=False, compare=False)
    gravity_fields: dict = field(default_factory=dict, init=False, repr=False, compare=False)
    travel_meters: list[TravelMeter] = field(default_factory=list, init=False, repr=False, compare=False)

    def __post_init__(self):
        if self.maxHp is None:
            self.maxHp = max(0, self.hp)
        self.hit_armor = max(0, self.hit_armor)
        self.max_hit_armor = self.hit_armor

    def assign_route(self, start, goal, route, now: float, *, teleports=()):
        """Accept one map-selected route in logical (column, -row) coordinates."""
        points = [list(point) for point in route]
        spawn, destination = list(start), list(goal)
        if not points or any(len(point) != 2 or not all(isfinite(v) for v in point)
                             for point in [spawn, destination, *points]):
            raise ValueError("Monster route must contain finite two-coordinate points")
        if points[0] != spawn or points[-1] != destination or not isfinite(now):
            raise ValueError("Monster route must start at spawn and end at goal")
        teleport_indices = set(teleports)
        if any(type(index) is not int or not 1 <= index < len(points) for index in teleport_indices):
            raise ValueError("Teleport indices must identify destination waypoints after spawn")
        self.spawnPos = spawn
        self.goalPos = destination
        self.route = points
        self.teleports = teleport_indices
        self.pos = spawn.copy()
        self.routeIndex = 1
        self.reachedGoal = False
        self._has_split = False
        self.reset_animation(now)

    def is_stunned(self, now: float) -> bool:
        return any(start <= now < end for start, end in self._stuns)

    def is_half_health_invulnerable(self, now: float) -> bool:
        # A queued strike may carry an earlier timestamp even when resolved after the phase begins.
        return self.half_health_started_at is not None and now < self.half_health_invulnerable_until

    def apply_stun(self, now: float, duration: float) -> bool:
        """Interrupt the swing and retain an existing blocker until recovery."""
        expires_at = now + duration
        if self.hp <= 0 or self.reachedGoal or duration <= 0 or not isfinite(now) or not isfinite(expires_at):
            return False

        if self._stuns and now <= self._stuns[-1][1]:
            start, end = self._stuns[-1]
            if expires_at <= end:
                return False
            self._stuns[-1] = (start, expires_at)
        else:
            self._stuns.append((now, expires_at))
        self._stun_recovery_at = expires_at
        if self.state == "attack":
            self.set_state("walk", now=now)
        self._next_attack_at = max(self._next_attack_at, expires_at)
        return True

    def apply_slow(self, now: float, duration: float, multiplier: float) -> bool:
        expires_at = now + duration
        if (self.hp <= 0 or self.reachedGoal or duration <= 0 or not isfinite(now)
                or not isfinite(expires_at) or not 0 <= multiplier < 1):
            return False
        if any(start <= now and expires_at <= end and scale <= multiplier
               for start, end, scale in self._slows):
            return False
        self._slows.append((now, expires_at, multiplier))
        return True

    def _movement_seconds(self, start: float | None, now: float) -> float:
        if start is None or now <= start:
            return 0.0
        if not self._stuns and not self._slows:
            return now - start
        boundaries = {start, now}
        for period in (*self._stuns, *self._slows):
            boundaries.update(time for time in period[:2] if start < time < now)
        times = sorted(boundaries)
        elapsed = 0.0
        for left, right in zip(times, times[1:]):
            if self.is_stunned(left):
                continue
            multiplier = min((scale for a, b, scale in self._slows if a <= left < b), default=1.0)
            elapsed += (right - left) * multiplier
        return elapsed

    def attack_cells(self) -> set[tuple[int, int]]:
        """Rotate canonical range offsets around the monster's current tile."""
        x, y = (floor(value + 0.5) for value in self.pos)
        cells = set()
        for dx, dy in self.attackRange:
            if self.direction == "up":
                dx, dy = -dx, -dy
            elif self.direction == "right":
                dx, dy = -dy, dx
            elif self.direction == "left":
                dx, dy = dy, -dx
            cells.add((x + dx, y + dy))
        return cells

    def try_attack(self, units, *, now: float) -> bool:
        """Start one free attack; blocked monsters already attack continuously."""
        if (self.hp <= 0 or self.reachedGoal or self.blockedBy is not None
                or self.state != "walk" or self.attackSpeed <= 0 or now < self._next_attack_at
                or self.is_stunned(now)):
            return False
        cells = self.attack_cells()
        target = min(
            (unit for unit in units if unit.race == "people" and unit.deployed and unit.hp > 0
             and not unit.camouflaged(now) and tuple(unit.pos) in cells),
            key=lambda unit: dist(unit.pos, self.pos),
            default=None,
        )
        if target is None:
            return False
        self._begin_attack(target, now)
        self._attack_ends_at = now + 1.0 / self.attackSpeed
        return True

    def _begin_attack(self, target: Player, now: float):
        self.set_state("attack", now=now)
        self._state_started_at = now
        self._attack_ends_at = None
        self._attack_target = target
        self._last_hit_cycle = -1

    def _resolve_attack(self, now: float, allies=(), launch_projectile=None):
        target = self._attack_target
        if (target is None or self.hp <= 0 or self.reachedGoal or self.attackSpeed <= 0
                or now < self._animation_time or self.is_stunned(now)):
            return
        elapsed_cycles = (now - self._state_started_at) * self.attackSpeed
        hit_cycle = floor(elapsed_cycles - self.attack_hit_phase + 1e-9)
        if self._attack_ends_at is not None:
            hit_cycle = min(hit_cycle, 0)
        if hit_cycle <= self._last_hit_cycle:
            return
        self._last_hit_cycle = hit_cycle
        if (target.race == "people" and target.deployed and target.hp > 0
                and (target is self.blockedBy or not target.camouflaged(now) and tuple(target.pos) in self.attack_cells())):
            impact_at = self._state_started_at + (hit_cycle + self.attack_hit_phase) / self.attackSpeed
            if self.projectile_speed > 0 and launch_projectile is not None:
                launch_projectile(self, target, impact_at)
            else:
                self.hit_player(target, allies, impact_at)

    def hit_player(self, target, allies, now):
        ward = max((ally.ward_reduction_for(target, now, damage_type=self.damage_type)
                    for ally in allies if ally.deployed and ally.hp > 0),
                   default=0.0)
        target.receive_attack(self.damage, now, attacker=self, minimum_hp=0 if self.lethal_attacks else 1,
                              heavy=self.profile in ("ancient-guardian", "castle-overlord"), ward_reduction=ward,
                              damage_type=self.damage_type)
        if target.hp == 0:
            target.deployed = False
            target.reset_animation(now)

    def release_block(self, now: float):
        self.blockedBy = None
        self.set_state("walk", now=now)
        self._next_attack_at = now + max(0.0, self.attackDelay)

    def _shift_distance(self, distance, now):
        if any(owner.deployed and owner.hp > 0 and start <= now < end
               for owner, start, end in self.gravity_fields.values()):
            return distance * 1.5
        return distance

    def _record_shift(self, distance, now):
        for meter in self.travel_meters:
            if meter.starts_at <= now < meter.ends_at:
                meter.distance += distance

    def pull_toward(self, center, now: float, *, distance: float, ground_cells=None, along=None) -> bool:
        """Shift on walkable route segments; a directional impulse stops at the first turn."""
        if (self.airborne or self.moveSpeed <= 0 or self.hp <= 0 or self.reachedGoal or distance <= 0 or not isfinite(distance)
                or not isfinite(now) or not 1 <= self.routeIndex < len(self.route)
                or self.is_half_health_invulnerable(now)):
            return False

        def ground(point):
            return ground_cells is None or tuple(floor(value + 0.5) for value in point) in ground_cells

        if not ground(self.pos):
            return False
        distance = self._shift_distance(distance, now)
        best = None
        best_distance = dist(self.pos, center)
        for sign, first in ((1, self.routeIndex), (-1, self.routeIndex - 1)):
            point = self.pos
            remaining = distance
            endpoint = len(self.route) if sign == 1 else -1
            for index in range(first, endpoint, sign):
                waypoint = self.route[index]
                length = dist(point, waypoint)
                if length <= 1e-9:
                    continue
                next_index = index if sign == 1 else index + 1
                if next_index in self.teleports:
                    break
                step = min(remaining, length)
                if sign == 1 and index == len(self.route) - 1:
                    # Pulling cannot cause a goal escape on its own.
                    step = min(step, max(0.0, length - 0.001))
                ux, uy = ((end - start) / length for start, end in zip(point, waypoint))
                if along is not None and ux * along[0] + uy * along[1] < 1 - 1e-9:
                    break
                projection = (center[0] - point[0]) * ux + (center[1] - point[1]) * uy
                travel = min(step, max(0.0, projection))
                option = [point[0] + travel * ux, point[1] + travel * uy]
                target_distance = dist(option, center)
                if target_distance + 1e-9 < best_distance and ground(option):
                    best = option, max(1, next_index), distance - remaining + travel
                    best_distance = target_distance
                if step < length or not ground(waypoint):
                    break
                remaining -= length
                if remaining <= 1e-9:
                    break
                point = waypoint

        if best is None:
            return False
        self.pos, self.routeIndex, traveled = best
        self._record_shift(traveled, now)
        self.release_block(now)
        self._movement_time = now
        return True

    def retreat_along_route(self, now: float, *, distance: float, ground_cells=None) -> bool:
        """Nudge a walking enemy backward without crossing a teleport."""
        if (self.airborne or self.moveSpeed <= 0 or self.hp <= 0 or self.reachedGoal
                or distance <= 0 or not isfinite(distance) or not isfinite(now)
                or not 1 <= self.routeIndex < len(self.route) or self.is_half_health_invulnerable(now)):
            return False
        point = self.pos
        distance = self._shift_distance(distance, now)
        remaining = distance
        route_index = self.routeIndex
        for index in range(self.routeIndex, 0, -1):
            if index in self.teleports:
                break
            waypoint = self.route[index - 1]
            length = dist(point, waypoint)
            if length <= 1e-9:
                continue
            step = min(remaining, length)
            destination = [start + (end - start) * step / length for start, end in zip(point, waypoint)]
            if ground_cells is not None and tuple(floor(value + .5) for value in destination) not in ground_cells:
                break
            point, route_index = destination, index
            remaining -= step
            if remaining <= 1e-9:
                break
        if point is self.pos:
            return False
        self.pos, self.routeIndex = point, route_index
        self._record_shift(distance - remaining, now)
        self.release_block(now)
        self._movement_time = now
        return True

    def _try_block(self, destination, blockers, now: float) -> bool:
        """Stop at the first contact along this segment, including zero movement."""
        if self.airborne:
            return False
        closest = None
        for character in blockers:
            enter, leave = 0.0, 1.0
            for start, end, center in zip(self.pos, destination, character.pos):
                step = end - start
                if abs(step) <= 1e-12:
                    if abs(start - center) > BLOCK_RADIUS + 1e-9:
                        break
                else:
                    first = (center - BLOCK_RADIUS - start) / step
                    last = (center + BLOCK_RADIUS - start) / step
                    enter = max(enter, min(first, last))
                    leave = min(leave, max(first, last))
                if enter > leave:
                    break
            else:
                if closest is None or enter < closest[0]:
                    closest = (enter, character)
        if closest is None:
            return False
        fraction, blocker = closest
        self.pos = [start + (end - start) * fraction for start, end in zip(self.pos, destination)]
        self.blockedBy = blocker
        if abs(blocker.pos[0] - self.pos[0]) > 1e-9:
            self.direction = "right" if blocker.pos[0] > self.pos[0] else "left"
        if not self.is_stunned(now):
            self._begin_attack(blocker, now)
        return True

    def update(self, now: float, *, blockers=(), allies=(), launch_projectile=None):
        """Follow the assigned route once; never choose or recalculate a path here."""
        if not isfinite(now):
            raise ValueError("Battle time must be finite")
        if self._stun_recovery_at is not None and now >= self._stun_recovery_at:
            if self.blockedBy is not None and self.state == "walk":
                self._begin_attack(self.blockedBy, max(self._stun_recovery_at, self._animation_time))
            self._stun_recovery_at = None
        # A late update can cross both the hit frame and the end of the swing.
        self._resolve_attack(now, allies, launch_projectile)
        if self._attack_ends_at is not None:
            if now < self._animation_time:
                self.set_state("walk", now=now)
                self._next_attack_at = now
            elif now >= self._attack_ends_at:
                finished_at = self._attack_ends_at
                self.set_state("walk", now=finished_at)
                self._next_attack_at = finished_at + max(0.0, self.attackDelay)
        elapsed = self._movement_seconds(self._movement_time, now)
        # Cap each meter to the walking budget inside its lifetime even on a late frame.
        travel_budgets = []
        for meter in self.travel_meters:
            if self._movement_time is not None and self._movement_time < meter.ends_at:
                limit = self._movement_seconds(self._movement_time, min(now, meter.ends_at))
                preceding = self._movement_seconds(self._movement_time, min(now, meter.starts_at))
                travel_budgets.append((meter, limit * self.moveSpeed, preceding * self.moveSpeed))
        stunned = self.is_stunned(now)
        self._stuns[:] = [(start, end) for start, end in self._stuns if end > now]
        self._slows[:] = [(start, end, scale) for start, end, scale in self._slows if end > now]
        self._movement_time = now
        self.sync_animation_time(now)
        if (not self.route or self.reachedGoal or self.hp <= 0 or self.blockedBy is not None
                or (stunned and elapsed <= 0)):
            return
        if self._try_block(self.pos, blockers, now) or self.state != "walk" or self.moveSpeed <= 0:
            return

        remaining = elapsed * self.moveSpeed
        traveled = 0.0
        while self.routeIndex < len(self.route):
            target = self.route[self.routeIndex]
            if self.routeIndex in self.teleports:
                self.pos = target.copy()
                self.routeIndex += 1
                if self._try_block(self.pos, blockers, now):
                    break
                continue
            dx, dy = target[0] - self.pos[0], target[1] - self.pos[1]
            distance = hypot(dx, dy)
            if distance <= 1e-9:
                self.pos = target.copy()
                self.routeIndex += 1
                continue
            if remaining <= 0:
                break
            if dx:
                self.direction = "right" if dx > 0 else "left"
            step = min(remaining, distance)
            destination = [self.pos[0] + dx * step / distance, self.pos[1] + dy * step / distance]
            start = self.pos
            if self._try_block(destination, blockers, now):
                traveled += dist(start, self.pos)
                break
            traveled += step
            if remaining + 1e-9 >= distance:
                self.pos = target.copy()
                self.routeIndex += 1
                remaining = max(0.0, remaining - distance)
            else:
                self.pos[0] += dx * remaining / distance
                self.pos[1] += dy * remaining / distance
                break
        for meter, limit, preceding in travel_budgets:
            meter.distance += max(0.0, min(traveled, limit) - preceding)
        if self.routeIndex >= len(self.route):
            self.pos = self.goalPos.copy()
            self.reachedGoal = True

    def reset_animation(self, battle_time: float):
        self.blockedBy = None
        self._stuns.clear()
        self._slows.clear()
        self.gravity_fields.clear()
        self.travel_meters.clear()
        self.curse_doll = None
        self._stun_recovery_at = None
        self._attack_ends_at = None
        self._attack_target = None
        self._last_hit_cycle = -1
        self._next_attack_at = battle_time
        self.state = "walk"
        self._movement_time = battle_time
        self._animation_time = battle_time
        self._state_started_at = battle_time

    def sync_animation_time(self, battle_time: float):
        if self._state_started_at is None or battle_time < self._animation_time:
            self._state_started_at = battle_time
            self._last_hit_cycle = -1
        self._animation_time = battle_time

    def set_state(self, state: str, *, now: float | None = None):
        """Switch between the existing walk and attack motions."""
        if state not in ("walk", "attack"):
            raise ValueError("Monster state must be 'walk' or 'attack'")
        if state != self.state or state == "walk":
            self._attack_ends_at = None
            self._attack_target = None
        if now is not None:
            self.sync_animation_time(now)
        if self._state_started_at is None or state != self.state:
            self._state_started_at = self._animation_time
        if state != self.state:
            self._movement_time = self._animation_time
        self.state = state

    def motion_frame(self, frame_count: int, fps: float, now: float | None = None) -> int:
        """Select a frame from the same battle clock used by player characters."""
        # Each spawn gets one fixed walking offset, never a new random frame per draw.
        offset = int(self._walk_phase * frame_count) if self.state == "walk" else 0
        if self._state_started_at is None:
            return offset
        if now is None:
            now = self._animation_time
        for start, end in self._stuns:
            if start <= now < end:
                now = max(start, self._state_started_at)
                break
        if self.state == "attack":
            fps = frame_count * self.attackSpeed
        return (int((now - self._state_started_at) * fps) + offset) % frame_count


def split_defeated_monsters(monsters, now: float) -> list[Monster]:
    """Return new sprouts for actual deaths without changing the active enemy list."""
    children = []
    for parent in monsters:
        if parent.profile != SPLIT_BLOOM or parent.hp > 0 or parent.reachedGoal or parent._has_split:
            continue
        for index in range(SPLIT_CHILD_COUNT):
            child = Monster(profile=BLOOM_SPROUT, hp=36, attackSpeed=1.25, damage=1,
                            attack_hit_phase=7 / 16, lethal_attacks=parent.lethal_attacks,
                            moveSpeed=max(.90, parent.moveSpeed) + .10 * index, direction=parent.direction,
                            split_side=-1 if index == 0 else 1)
            if parent.route:
                child.assign_route(parent.spawnPos, parent.goalPos, parent.route, now, teleports=parent.teleports)
                child.routeIndex = parent.routeIndex
            else:
                child.reset_animation(now)
            child.pos = parent.pos.copy()
            child._walk_phase = (parent._walk_phase + index / SPLIT_CHILD_COUNT) % 1
            children.append(child)
        parent.release_block(now)
        parent._has_split = True
    return children
