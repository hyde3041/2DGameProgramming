from dataclasses import dataclass, field, replace
from math import dist, floor, isfinite
from typing import ClassVar, TYPE_CHECKING

from character_skills import CharacterSkill, character_skill

if TYPE_CHECKING:
    from monster import Monster


# Fixed deployment prices for the available character profiles.
DEPLOYMENT_COSTS = {
    "0-swordsman": 5,
    "1-guardian": 7,
    "2-archer": 6,
    "3-crossbowman": 8,
    "4-cleric": 6,
    "5-herbalist": 5,
    "6-frost-mage": 8,
    "7-shadow-thief": 7,
    "9-whitehair": 5,
    "10-arcane-mage": 6,
    "11-field-medic": 7,
    "12-bastion": 8,
    "13-ember-bulwark": 8,
    "14-gravity-warden": 9,
    "15-stone-shell": 9,
    "16-reprisal-guard": 10,
    "17-rune-bastion": 10,
    "18-sun-hammer": 6,
    "19-chainbreaker": 8,
    "20-ash-reaper": 8,
    "21-flameblade": 9,
    "22-dawnblade": 10,
    "23-thunder-fist": 10,
}

DEFENDER_BASE_STATS = {
    "1-guardian": {"canStop": 2},
    "11-field-medic": {"hp": 125, "damage": 8, "canStop": 2},
    "12-bastion": {"hp": 145, "damage": 8, "canStop": 2},
    "13-ember-bulwark": {"hp": 138, "damage": 12, "canStop": 2},
    "14-gravity-warden": {"hp": 150, "damage": 10, "canStop": 2},
    "15-stone-shell": {"hp": 158, "damage": 11, "canStop": 2},
    "16-reprisal-guard": {"hp": 168, "damage": 13, "canStop": 3},
    "17-rune-bastion": {"hp": 175, "damage": 11, "canStop": 3},
}

GUARD_BASE_STATS = {
    "18-sun-hammer": {"hp": 112, "damage": 13, "attackSpeed": 0.9},
    "19-chainbreaker": {"hp": 144, "damage": 15, "canStop": 2},
    "20-ash-reaper": {"hp": 126, "damage": 15, "canStop": 2, "attackSpeed": 0.9},
    "21-flameblade": {"hp": 136, "damage": 18, "attackSpeed": 1.2},
    "22-dawnblade": {"hp": 152, "damage": 20, "canStop": 2, "attackSpeed": 0.85},
    "23-thunder-fist": {"hp": 125, "damage": 15, "attackSpeed": 1.35},
}

# Allowed tile types: 1 = ground, 2 = elevated.
DEPLOYMENT_TILES = {
    "0-swordsman": [1, 2],
    "1-guardian": [1, 2],
    "2-archer": [2],
    "3-crossbowman": [2],
    "4-cleric": [2],
    "5-herbalist": [2],
    "6-frost-mage": [2],
    "7-shadow-thief": [1, 2],
    "9-whitehair": [1, 2],
    "10-arcane-mage": [2],
    "11-field-medic": [1],
    "12-bastion": [1],
    "13-ember-bulwark": [1],
    "14-gravity-warden": [1],
    "15-stone-shell": [1],
    "16-reprisal-guard": [1],
    "17-rune-bastion": [1],
    "18-sun-hammer": [1],
    "19-chainbreaker": [1],
    "20-ash-reaper": [1],
    "21-flameblade": [1],
    "22-dawnblade": [1],
    "23-thunder-fist": [1],
}

# Both damage resolution and sprite recovery use these attack phases.
ATTACK_HIT_FRAMES = {
    "0-swordsman": 10,
    "1-guardian": 8,
    "2-archer": 7,
    "3-crossbowman": 7,
    "4-cleric": 7,
    "5-herbalist": 8,
    "6-frost-mage": 10,
    "7-shadow-thief": 7,
    "9-whitehair": 7,
    "10-arcane-mage": 7,
    "11-field-medic": 7,
    "12-bastion": 7,
    "13-ember-bulwark": 7,
    "14-gravity-warden": 7,
    "15-stone-shell": 7,
    "16-reprisal-guard": 7,
    "17-rune-bastion": 7,
    "18-sun-hammer": 7,
    "19-chainbreaker": 7,
    "20-ash-reaper": 7,
    "21-flameblade": 7,
    "22-dawnblade": 7,
    "23-thunder-fist": 7,
}
ATTACK_FRAME_COUNT = 16
ATTACK_RECOVERY_SPEED = 1.65  # Attack cycles per battle second.
ANTI_AIR_PROFILES = frozenset(("2-archer", "3-crossbowman", "6-frost-mage", "10-arcane-mage"))


# Base attack offsets facing down. The origin is the deployed character's tile.
DEFAULT_ATTACK_RANGE = ((0, 0), (0, -1))
DEFENDER_ATTACK_RANGE = ((-1, 0), (0, 0), (1, 0), (0, -1))
GUARD_CLEAVE_RANGE = ((0, 0), (-1, -1), (0, -1), (1, -1))
DEPLOYMENT_ATTACK_RANGES = {
    "0-swordsman": DEFAULT_ATTACK_RANGE,
    "1-guardian": DEFENDER_ATTACK_RANGE,
    "2-archer": (
        (0, 0),
        (-1, -1), (0, -1), (1, -1),
        (-1, -2), (0, -2), (1, -2),
        (0, -3),
    ),
    "3-crossbowman": ((0, 0), (0, -1), (0, -2), (0, -3), (0, -4)),
    "4-cleric": (
        (-1, 0), (0, 0), (1, 0),
        (-1, -1), (0, -1), (1, -1),
        (-1, -2), (0, -2), (1, -2),
    ),
    "5-herbalist": ((0, 0), (0, -1), (-1, -2), (0, -2), (1, -2), (0, -3)),
    "6-frost-mage": (
        (0, 0),
        (-1, -1), (0, -1), (1, -1),
        (-1, -2), (0, -2), (1, -2),
    ),
    "7-shadow-thief": ((0, 0), (0, -1), (0, -2)),
    "9-whitehair": ((0, 0), (-1, -1), (0, -1), (1, -1)),
    "10-arcane-mage": ((0, 0), (0, -1), (-1, -2), (0, -2), (1, -2), (0, -3)),
    "11-field-medic": DEFENDER_ATTACK_RANGE,
    "12-bastion": DEFENDER_ATTACK_RANGE,
    "13-ember-bulwark": DEFENDER_ATTACK_RANGE,
    "14-gravity-warden": DEFENDER_ATTACK_RANGE,
    "15-stone-shell": DEFENDER_ATTACK_RANGE,
    "16-reprisal-guard": DEFENDER_ATTACK_RANGE,
    "17-rune-bastion": DEFENDER_ATTACK_RANGE,
    "18-sun-hammer": DEFAULT_ATTACK_RANGE,
    "19-chainbreaker": GUARD_CLEAVE_RANGE,
    "20-ash-reaper": GUARD_CLEAVE_RANGE,
    "21-flameblade": DEFAULT_ATTACK_RANGE,
    "22-dawnblade": DEFENDER_ATTACK_RANGE,
    "23-thunder-fist": DEFAULT_ATTACK_RANGE,
}


@dataclass(frozen=True)
class _SkillBuff:
    started_at: float
    expires_at: float
    damage_bonus: int
    attack_speed_multiplier: float
    damage_reduction: float
    # A matching buff from another skill may last beyond the first skill's aura.
    first_skill_until: float | None = None

    def active_at(self, now: float) -> bool:
        return self.started_at <= now < self.expires_at


@dataclass(frozen=True)
class _AttackRecovery:
    started_at: float
    phase: float
    released: bool


@dataclass
class _DefenderStance:
    skill: CharacterSkill
    started_at: float
    expires_at: float
    bonus_applied: bool = False
    spent: bool = False
    hits: int = 0

    def active_at(self, now: float) -> bool:
        return not self.spent and self.started_at <= now < self.expires_at


@dataclass(frozen=True)
class DefenderImpact:
    kind: str
    attacker: "Monster"
    damage: int = 0


@dataclass(kw_only=True)
class Player:
    race: ClassVar[str] = "people"

    attackSpeed: float  # Attacks per second.
    damage: int
    hp: int
    cost: int
    maxHp: int | None = None
    mp: float = 0.0
    maxMp: float = 100.0
    mpRegen: float = 1.0  # MP per battle second while deployed and alive.
    canStop: int = 1  # Maximum monsters this character can block; 0 disables blocking.
    redeployDelay: float = 10.0  # Battle seconds before returning after withdrawal.
    allowedTiles: list[int] = field(default_factory=lambda: [1, 2])
    profile: str = ""
    champion_copies: int = 1
    direction: str = "down"  # Per-character facing: down, up, left, or right.
    deployed: bool = False
    pos: list[int] = field(default_factory=lambda: [0, 0])
    # Canonical offsets while facing down, with negative y pointing down.
    attackRange: list[list[int]] | None = None
    state: str = "idle"
    _animation_time: float = field(default=0.0, init=False, repr=False, compare=False)
    _state_started_at: float | None = field(default=None, init=False, repr=False, compare=False)
    _redeploy_ready_at: float = field(default=0.0, init=False, repr=False, compare=False)
    _mp_updated_at: float | None = field(default=None, init=False, repr=False, compare=False)
    _skill_buffs: list[_SkillBuff] = field(default_factory=list, init=False, repr=False, compare=False)
    _attack_speed_credit: float = field(default=0.0, init=False, repr=False, compare=False)
    _idle_time_at_attack_start: float = field(default=0.0, init=False, repr=False, compare=False)
    _last_attack_phase: float = field(default=0.0, init=False, repr=False, compare=False)
    _attack_recovery: _AttackRecovery | None = field(default=None, init=False, repr=False, compare=False)
    _defender_stance: _DefenderStance | None = field(default=None, init=False, repr=False, compare=False)
    _defender_impacts: list[DefenderImpact] = field(default_factory=list, init=False, repr=False, compare=False)
    _guard_attack_range: tuple[tuple[int, int], ...] | None = field(default=None, init=False, repr=False, compare=False)

    def __post_init__(self):
        if self.maxHp is None:
            self.maxHp = max(0, self.hp)
        if self.attackRange is None:
            offsets = DEPLOYMENT_ATTACK_RANGES.get(self.profile, DEFAULT_ATTACK_RANGE)
            self.attackRange = [list(offset) for offset in offsets]

    @property
    def star_level(self) -> int:
        return 2 if self.champion_copies >= 3 else 1

    def is_skill_unlocked(self, slot: int) -> bool:
        """Report whether an authored skill is available at this star level."""
        return (
            type(slot) is int
            and 1 <= slot <= self.star_level
            and character_skill(self.profile, slot) is not None
        )

    @property
    def attack_hit_phase(self) -> float:
        return ATTACK_HIT_FRAMES.get(self.profile, 8) / ATTACK_FRAME_COUNT

    def apply_skill_buff(
        self, now: float, duration: float, *, damage_bonus: int = 0,
        attack_speed_multiplier: float = 1.0, damage_reduction: float = 0.0,
        first_skill: bool = False,
    ) -> bool:
        """Add a timed bonus. Damage is measured in percentage points."""
        expires_at = now + duration
        if (self.hp <= 0 or duration <= 0 or type(damage_bonus) is not int or damage_bonus < 0
                or not all(isfinite(v) for v in (now, expires_at, attack_speed_multiplier, damage_reduction))
                or attack_speed_multiplier < 1 or not 0 <= damage_reduction <= 1):
            return False
        if not damage_bonus and attack_speed_multiplier == 1 and not damage_reduction:
            return False
        for index, buff in enumerate(self._skill_buffs):
            if (buff.active_at(now) and buff.damage_bonus == damage_bonus
                    and buff.attack_speed_multiplier == attack_speed_multiplier
                    and buff.damage_reduction == damage_reduction):
                if expires_at <= buff.expires_at:
                    return False
                self._skill_buffs[index] = replace(
                    buff, expires_at=expires_at,
                    first_skill_until=expires_at if first_skill else buff.first_skill_until,
                )
                return True
        self._skill_buffs.append(
            _SkillBuff(now, expires_at, damage_bonus, attack_speed_multiplier, damage_reduction,
                       first_skill_until=expires_at if first_skill else None)
        )
        return True

    def skill_damage_bonus(self, now: float) -> int:
        return sum(buff.damage_bonus for buff in self._skill_buffs if buff.active_at(now))

    def apply_attack_slow(self, now: float, duration: float, multiplier: float) -> bool:
        """Track a ground hazard on the same clock as the attack and its frames."""
        expires_at = now + duration
        if (self.hp <= 0 or duration <= 0 or not 0 < multiplier < 1
                or not all(isfinite(value) for value in (now, expires_at, multiplier))):
            return False
        for index, buff in enumerate(self._skill_buffs):
            if buff.attack_speed_multiplier == multiplier and buff.started_at <= now <= buff.expires_at:
                if expires_at <= buff.expires_at:
                    return False
                self._skill_buffs[index] = replace(buff, expires_at=expires_at)
                return True
        self._skill_buffs.append(_SkillBuff(now, expires_at, 0, multiplier, 0.0))
        return True

    def skill_buff_kinds(self, now: float, *, first_skill_only: bool = False) -> tuple[str, ...]:
        """Return the visible types of all currently active personal buffs."""
        active = [buff for buff in self._skill_buffs if buff.active_at(now)]
        if first_skill_only:
            active = [buff for buff in active if buff.first_skill_until is not None and now < buff.first_skill_until]
        kinds = []
        if any(buff.damage_bonus > 0 for buff in active):
            kinds.append("power")
        if any(buff.attack_speed_multiplier > 1 for buff in active):
            kinds.append("haste")
        if any(buff.damage_reduction > 0 for buff in active):
            kinds.append("guard")
        return tuple(kinds)

    def mitigate_damage(self, damage: int, now: float, *, ward_reduction: float = 0.0) -> int:
        reduction = max(
            (buff.damage_reduction for buff in self._skill_buffs if buff.active_at(now)), default=0.0,
        )
        # HP stays integral, including after reduced single-point damage.
        strongest = max(reduction, ward_reduction, self.ward_reduction_for(self, now))
        return max(0, floor(damage * (1.0 - strongest) + 1e-9))

    def can_receive_healing(self, *, source: "Player | None" = None) -> bool:
        return self.hp > 0 and (self.profile != "15-stone-shell" or source is self)

    def restore_hp(self, amount: int, *, source: "Player | None" = None) -> int:
        if amount <= 0 or not self.can_receive_healing(source=source) or self.hp >= self.maxHp:
            return 0
        recovered = min(amount, self.maxHp - self.hp)
        self.hp += recovered
        return recovered

    def _active_defender_stance(self, now: float) -> _DefenderStance | None:
        stance = self._defender_stance
        return stance if stance is not None and stance.active_at(now) else None

    def apply_defender_stance(self, skill: CharacterSkill, now: float) -> bool:
        expires_at = now + skill.duration
        if (self.hp <= 0 or skill.duration <= 0 or not isfinite(expires_at)
                or self._active_defender_stance(now) is not None):
            return False
        self.expire_defender_stance(now)
        applies_bonus = bool(skill.health_bonus or skill.block_bonus)
        self._defender_stance = _DefenderStance(skill, now, expires_at, bonus_applied=applies_bonus)
        if applies_bonus:
            self.maxHp += skill.health_bonus
            self.hp += skill.health_bonus
            self.canStop += skill.block_bonus
            self.update_state((), now=now)
        return True

    def _remove_defender_bonus(self) -> None:
        stance = self._defender_stance
        if stance is None or not stance.bonus_applied:
            return
        skill = stance.skill
        self.maxHp -= skill.health_bonus
        if self.hp > 0:
            self.hp = max(1, self.hp - skill.health_bonus)
        self.canStop -= skill.block_bonus
        stance.bonus_applied = False

    def expire_defender_stance(self, now: float) -> None:
        stance = self._defender_stance
        if stance is not None and now >= stance.expires_at:
            self._remove_defender_bonus()

    def clear_defender_stance(self) -> None:
        self._remove_defender_bonus()
        self._defender_stance = None
        self._defender_impacts.clear()

    def defender_aura(self, now: float) -> tuple[str, float, int] | None:
        stance = self._active_defender_stance(now)
        if stance is not None:
            return stance.skill.effect, stance.skill.radius, stance.hits
        return None

    def ward_reduction_for(self, ally: "Player", now: float) -> float:
        stance = self._active_defender_stance(now)
        if (self.deployed and self.hp > 0 and stance is not None and stance.skill.effect == "rune-ward"
                and dist(self.pos, ally.pos) <= stance.skill.radius):
            return stance.skill.damage_reduction
        return 0.0

    def receive_attack(self, damage: int, now: float, *, attacker: "Monster", minimum_hp: int = 0,
                       heavy: bool = False, ward_reduction: float = 0.0) -> None:
        if damage <= 0 or self.hp <= 0:
            return
        self.expire_defender_stance(now)
        stance = self._active_defender_stance(now)
        if (stance is not None and stance.skill.effect == "stone-shell"
                and (heavy or damage >= stance.skill.shield_threshold)):
            stance.spent = True
            self.restore_hp(stance.skill.heal, source=self)
            self._defender_impacts.append(DefenderImpact("stone-break", attacker))
            return

        self.hp = max(minimum_hp, self.hp - self.mitigate_damage(damage, now, ward_reduction=ward_reduction))
        if (self.hp > 0 and stance is not None and stance.skill.effect == "thunder-reprisal"
                and self.can_target_altitude(attacker)):
            stance.hits += 1
            if stance.hits == stance.skill.hit_count:
                stance.spent = True
                self._defender_impacts.append(DefenderImpact("thunder-reprisal", attacker, stance.skill.damage))

    def take_defender_impacts(self) -> tuple[DefenderImpact, ...]:
        impacts = tuple(self._defender_impacts)
        self._defender_impacts.clear()
        return impacts

    def _skill_speed_time(self, now: float) -> float:
        return sum(
            (buff.attack_speed_multiplier - 1.0)
            * max(0.0, min(now, buff.expires_at) - max(self._state_started_at, buff.started_at))
            for buff in self._skill_buffs
        )

    def clear_skill_buffs(self) -> None:
        if self.state == "attack" and self._state_started_at is not None:
            self._attack_speed_credit += self._skill_speed_time(self._animation_time)
        self._skill_buffs.clear()

    def update_mp(self, now: float):
        elapsed = 0.0 if self._mp_updated_at is None else max(0.0, now - self._mp_updated_at)
        self._mp_updated_at = now
        if self.deployed and self.hp > 0:
            self.mp = min(max(0.0, self.maxMp), max(0.0, self.mp) + elapsed * max(0.0, self.mpRegen))

    def redeploy_remaining(self, now: float | None = None) -> float:
        if now is None:
            now = self._animation_time
        return max(0.0, self._redeploy_ready_at - now)

    def reset_animation(self, battle_time: float):
        self.clear_skill_buffs()
        self.clear_defender_stance()
        self._guard_attack_range = None
        self._attack_speed_credit = 0.0
        self._attack_recovery = None
        self._last_attack_phase = 0.0
        self._idle_time_at_attack_start = 0.0
        self.state = "idle"
        self._mp_updated_at = battle_time
        self._animation_time = battle_time
        self._state_started_at = battle_time

    def sync_animation_time(self, battle_time: float):
        if self._state_started_at is None or battle_time < self._animation_time:
            self._state_started_at = battle_time
            self._attack_speed_credit = 0.0
        if battle_time < self._animation_time:
            self._skill_buffs.clear()
            self.clear_defender_stance()
            self._guard_attack_range = None
            self._attack_recovery = None
            self._last_attack_phase = 0.0
            self._idle_time_at_attack_start = 0.0
        self._animation_time = battle_time
        self.expire_defender_stance(battle_time)

    def attack_cells(self, *, pos=None, direction=None, base=False) -> set[tuple[int, int]]:
        """Return attack cells, optionally previewing another position or facing."""
        x, y = self.pos if pos is None else pos
        direction = self.direction if direction is None else direction
        cells = set()
        offsets = self.attackRange if base else self._guard_attack_range or self.attackRange
        for dx, dy in offsets:
            if direction == "up":
                dx, dy = -dx, -dy
            elif direction == "right":
                dx, dy = -dy, dx
            elif direction == "left":
                dx, dy = dy, -dx
            cells.add((x + dx, y + dy))
        return cells

    def extended_attack_range(self):
        """Return the active footprint and its extra cells while a skill extends reach."""
        if self._guard_attack_range is None:
            return set(), set()
        cells = self.attack_cells()
        return cells, cells - self.attack_cells(base=True)

    def can_target_altitude(self, unit) -> bool:
        """Check whether this champion can attack at the target's altitude."""
        return not getattr(unit, "airborne", False) or self.profile in ANTI_AIR_PROFILES

    def targets_in_range(self, units):
        """Return live enemies in the same cells shown by the range preview."""
        cells = self.attack_cells()
        # Moving monsters have fractional positions; each integer is a tile center.
        return [
            unit for unit in units
            if unit.race == "monster"
            and getattr(unit, "hp", 1) > 0
            and not getattr(unit, "reachedGoal", False)
            and self.can_target_altitude(unit)
            and (floor(unit.pos[0] + 0.5), floor(unit.pos[1] + 0.5)) in cells
        ]

    def update_state(self, units, *, now: float | None = None) -> str:
        """Select a motion. In combat, now is the shared battle time in seconds."""
        if now is not None:
            self.sync_animation_time(now)
        stance = self._active_defender_stance(self._animation_time)
        braced = stance is not None and stance.skill.effect == "bastion-stance"
        state = "attack" if not braced and self.attackSpeed > 0 and self.targets_in_range(units) else "idle"
        if self._state_started_at is None or state != self.state:
            if state == "attack":
                self._idle_time_at_attack_start = self._visible_idle_time()
                self._attack_recovery = None
            elif self._last_attack_phase >= 1 / ATTACK_FRAME_COUNT:
                phase = self._last_attack_phase
                self._attack_recovery = _AttackRecovery(
                    self._animation_time, phase, phase + 1e-9 >= self.attack_hit_phase,
                )
            self._state_started_at = self._animation_time
            self._attack_speed_credit = 0.0
            self._skill_buffs = [buff for buff in self._skill_buffs if buff.expires_at > self._animation_time]
        self.state = state
        if state == "attack":
            self._last_attack_phase = self.attack_cycles() % 1
        return self.state

    def _visible_idle_time(self) -> float:
        if self._attack_recovery is None:
            start = self._state_started_at
        else:
            recovery = self._attack_recovery
            remaining = 1 - recovery.phase if recovery.released else recovery.phase
            start = recovery.started_at + remaining / ATTACK_RECOVERY_SPEED
        return max(0.0, self._animation_time - start) if start is not None else 0.0

    def sprite_frame(self, idle_frames: int, attack_frames: int, fps: float) -> tuple[str, int]:
        """Present the idle pose at entry and finish or unwind an interrupted attack."""
        if self.state == "attack":
            cycles = self.attack_cycles()
            if cycles * attack_frames < 1:
                return "idle", int(self._idle_time_at_attack_start * fps) % idle_frames
            return "attack", int(cycles * attack_frames) % attack_frames
        if self._attack_recovery is not None:
            recovery = self._attack_recovery
            elapsed = (self._animation_time - recovery.started_at) * ATTACK_RECOVERY_SPEED
            phase = recovery.phase + elapsed if recovery.released else recovery.phase - elapsed
            if 0 < phase < 1:
                return "attack", int(phase * attack_frames)
        return "idle", int(self._visible_idle_time() * fps) % idle_frames

    def attack_cycles(self, now: float | None = None) -> float:
        """Return elapsed attack cycles, including the fractional position in this cycle."""
        if self.state != "attack" or self._state_started_at is None:
            return 0.0
        if now is None:
            now = self._animation_time
        elapsed = max(0.0, now - self._state_started_at)
        elapsed += self._attack_speed_credit + self._skill_speed_time(now)
        return max(0.0, elapsed * self.attackSpeed)

    def motion_frame(self, frame_count: int, fps: float, now: float | None = None) -> int:
        """Select a sprite frame from the synchronized battle time."""
        if self._state_started_at is None:
            return 0
        if now is None:
            now = self._animation_time
        if self.state == "attack":
            return int(self.attack_cycles(now) * frame_count) % frame_count
        return int((now - self._state_started_at) * fps) % frame_count
