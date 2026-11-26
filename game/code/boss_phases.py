"""Forest and castle boss transitions driven by the battle clock."""

from dataclasses import dataclass

from monster import Monster


FOREST_SPLIT_BOSS = "forest-split-boss"
FOREST_BOSS_FAST = "forest-boss-fast"
FOREST_BOSS_HEAVY = "forest-boss-heavy"
CASTLE_OVERLORD = "castle-overlord"
CASTLE_VULNERABILITY_SECONDS = 4.0
CASTLE_VULNERABILITY_MULTIPLIER = 1.5


@dataclass(frozen=True)
class PhaseEvent:
    """A visual transition. Cells identify the branches from the split bloom."""

    kind: str
    monster: Monster
    started_at: float
    ends_at: float
    origin: tuple[float, float]
    target: tuple[float, float]
    cells: tuple[tuple[float, float], ...] = ()

    @property
    def impact_at(self):
        return self.started_at


@dataclass
class _CastleState:
    monster: Monster
    renewed: bool = False
    vulnerable_until: float = 0.0


class BossPhases:
    """Store once-per-battle phase progress for each spawned boss."""

    def __init__(self, vulnerability_seconds=CASTLE_VULNERABILITY_SECONDS):
        self.vulnerability_seconds = vulnerability_seconds
        self._castle_states: dict[int, _CastleState] = {}
        self._events: list[PhaseEvent] = []

    def clear(self):
        self._castle_states.clear()
        self._events.clear()

    def before_damage(self, monster, amount: int, now: float) -> int:
        state = self._castle_states.get(id(monster))
        if state is not None and amount > 0 and now < state.vulnerable_until:
            return round(amount * CASTLE_VULNERABILITY_MULTIPLIER)
        return amount

    def after_damage(self, monster, previous_hp: int, previous_armor: int, now: float):
        """Open a damage window on shield break and restore the shield once at half HP."""
        if monster.profile != CASTLE_OVERLORD or monster.max_hit_armor < 1 or previous_hp <= 0:
            return
        identity = id(monster)
        if identity not in self._castle_states:
            self._castle_states[identity] = _CastleState(monster)
        state = self._castle_states[identity]
        point = tuple(monster.pos)
        threshold = (monster.maxHp + 1) // 2
        if not state.renewed and previous_hp > threshold >= monster.hp:
            # Reserve the second phase even if a single skill crosses the entire lower HP bar.
            monster.hp = threshold
            monster.hit_armor = monster.max_hit_armor
            state.renewed = True
            state.vulnerable_until = now
            monster.apply_stun(now, .85)
            self._events[:] = [event for event in self._events if event.monster is not monster]
            self._events.append(PhaseEvent("castle-shield-renew", monster, now, now + .85, point, point))
        elif previous_armor > 0 and monster.hit_armor == 0:
            state.vulnerable_until = now + self.vulnerability_seconds
            monster.apply_stun(now, .54)
            self._events.append(PhaseEvent("castle-shield-break", monster, now, state.vulnerable_until, point, point))

    def split_defeated(self, monsters, now: float, *, route_for) -> list[Monster]:
        """Return both boss fragments once before victory accounting removes the parent."""
        children = []
        for parent in monsters:
            if parent.profile != FOREST_SPLIT_BOSS or parent.hp > 0 or parent.reachedGoal or parent._has_split:
                continue
            plans = tuple(route_for(parent))
            origin = tuple(parent.pos)
            branches = []
            for index, (profile, hp, speed, attack_speed, damage) in enumerate((
                    (FOREST_BOSS_FAST, 44, 1.18, 1.30, 2),
                    (FOREST_BOSS_HEAVY, 78, .68, .85, 4))):
                child = Monster(profile=profile, hp=hp, moveSpeed=speed, attackSpeed=attack_speed,
                                damage=damage, direction=parent.direction, lethal_attacks=parent.lethal_attacks,
                                attack_hit_phase=(7 if index == 0 else 8) / 16)
                if index < len(plans):
                    child.assign_route(*plans[index], now=now)
                    if len(child.route) > 1:
                        branch = child.route[1]
                        branches.append(tuple(branch))
                        child.pos = [start + (end - start) * .18 for start, end in zip(child.pos, branch)]
                        if branch[0] != child.route[0][0]:
                            child.direction = "right" if branch[0] > child.route[0][0] else "left"
                elif parent.route:
                    child.assign_route(parent.spawnPos, parent.goalPos, parent.route, now=now, teleports=parent.teleports)
                    child.pos = parent.pos.copy()
                    child.routeIndex = parent.routeIndex
                else:
                    child.pos = parent.pos.copy()
                    child.reset_animation(now)
                children.append(child)
            parent.release_block(now)
            parent._has_split = True
            self._events.append(PhaseEvent("forest-split", parent, now, now + .95, origin, origin, tuple(branches)))
        return children

    def visuals(self, now: float):
        self._events[:] = [event for event in self._events if event.ends_at > now]
        return tuple(event for event in self._events if event.started_at <= now)
