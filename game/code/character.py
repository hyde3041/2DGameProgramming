from collections.abc import Iterable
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
    "24-ripple-mage": 8,
    "25-dream-mage": 8,
    "26-oracle-mage": 7,
    "27-cinder-mage": 9,
    "28-tempest-mage": 9,
    "29-beacon-mage": 10,
    "30-elegy-mage": 10,
    "31-shamare": 7,
    "32-ascalon": 8,
    "33-gladiia": 8,
    "34-weedy": 9,
    "35-angelina": 9,
    "36-dorothy": 10,
    "37-ling": 10,
    "38-perfumer": 7,
    "39-ptilopsis": 8,
    "40-warfarin": 8,
    "41-shining": 9,
    "42-lumen": 9,
    "43-nightingale": 10,
    "44-reed-flame": 10,
    "45-pinecone": 7,
    "46-april": 7,
    "47-pozemka": 8,
    "48-fiammetta": 9,
    "49-precis": 9,
    "50-rosmontis": 10,
    "51-typhon": 10,
}

DEFENDER_BASE_STATS = {
    "1-guardian": dict(hp=182, damage=10, attackSpeed=.90, canStop=2, mpRegen=1.45, redeployDelay=12),
    "11-field-medic": dict(hp=193, damage=9, attackSpeed=.88, canStop=2, mpRegen=1.60, redeployDelay=12),
    "12-bastion": dict(hp=226, damage=10, attackSpeed=.78, canStop=2, mpRegen=1.38, redeployDelay=14),
    "13-ember-bulwark": dict(hp=197, damage=15, attackSpeed=.92, canStop=2, mpRegen=1.45, redeployDelay=12),
    "14-gravity-warden": dict(hp=211, damage=12, attackSpeed=.84, canStop=2, mpRegen=1.48, redeployDelay=14),
    "15-stone-shell": dict(hp=255, damage=15, attackSpeed=.88, canStop=2, mpRegen=1.46, redeployDelay=14),
    "16-reprisal-guard": dict(hp=227, damage=14, attackSpeed=1.01, canStop=3, mpRegen=1.43, redeployDelay=15),
    "17-rune-bastion": dict(hp=250, damage=11, attackSpeed=.83, canStop=3, mpRegen=1.60, redeployDelay=16),
}

GUARD_BASE_STATS = {
    "0-swordsman": dict(hp=128, damage=15, attackSpeed=1.05, mpRegen=1.45, redeployDelay=10),
    "9-whitehair": dict(hp=150, damage=19, attackSpeed=1.10, mpRegen=1.35, redeployDelay=13),
    "18-sun-hammer": dict(hp=146, damage=17, attackSpeed=.90, mpRegen=1.40, redeployDelay=11),
    "19-chainbreaker": dict(hp=170, damage=18, attackSpeed=1.07, canStop=2, mpRegen=1.48, redeployDelay=12),
    "20-ash-reaper": dict(hp=158, damage=21, attackSpeed=.93, canStop=2, mpRegen=1.40, redeployDelay=12),
    "21-flameblade": dict(hp=165, damage=21, attackSpeed=1.15, mpRegen=1.40, redeployDelay=14),
    "22-dawnblade": dict(hp=187, damage=25, attackSpeed=.87, canStop=2, mpRegen=1.45, redeployDelay=15),
    "23-thunder-fist": dict(hp=152, damage=18, attackSpeed=1.40, mpRegen=1.45, redeployDelay=13),
}

SPECIALIST_BASE_STATS = {
    "31-shamare": dict(hp=91, damage=12, attackSpeed=.94, canStop=0, mpRegen=1.52, redeployDelay=10),
    "32-ascalon": dict(hp=136, damage=12, attackSpeed=.91, canStop=0, mpRegen=1.43, redeployDelay=12),
    "33-gladiia": dict(hp=162, damage=17, attackSpeed=.93, canStop=2, mpRegen=1.45, redeployDelay=12),
    "34-weedy": dict(hp=166, damage=19, attackSpeed=.84, canStop=2, mpRegen=1.42, redeployDelay=14),
    "35-angelina": dict(hp=101, damage=17, attackSpeed=.98, canStop=0, mpRegen=1.50, redeployDelay=13),
    "36-dorothy": dict(hp=105, damage=13, attackSpeed=1.29, canStop=0, mpRegen=1.46, redeployDelay=14),
    "37-ling": dict(hp=112, damage=17, attackSpeed=.91, canStop=0, mpRegen=1.51, redeployDelay=15),
}

MEDIC_BASE_STATS = {
    "38-perfumer": dict(hp=93, damage=9, basicHeal=8, attackSpeed=.86, canStop=0, mpRegen=1.56, redeployDelay=10),
    "39-ptilopsis": dict(hp=96, damage=12, basicHeal=10, attackSpeed=.86, canStop=0, mpRegen=1.58, redeployDelay=12),
    "40-warfarin": dict(hp=100, damage=13, basicHeal=15, attackSpeed=.96, canStop=0, mpRegen=1.48, redeployDelay=12),
    "41-shining": dict(hp=115, damage=16, basicHeal=18, attackSpeed=.90, canStop=0, mpRegen=1.50, redeployDelay=14),
    "42-lumen": dict(hp=104, damage=14, basicHeal=16, attackSpeed=1.02, canStop=0, mpRegen=1.53, redeployDelay=13),
    "43-nightingale": dict(hp=112, damage=15, basicHeal=13, attackSpeed=.90, canStop=0, mpRegen=1.55, redeployDelay=15),
    "44-reed-flame": dict(hp=115, damage=20, basicHeal=0, attackSpeed=1.02, canStop=0, mpRegen=1.50, redeployDelay=15),
}

PURE_MEDICS = frozenset(MEDIC_BASE_STATS) - {"44-reed-flame"}
SNIPER_BASE_STATS = {
    "45-pinecone": dict(hp=106, damage=14, attackSpeed=.78, canStop=0, mpRegen=1.5, maxMp=36, redeployDelay=11),
    "46-april": dict(hp=89, damage=15, attackSpeed=1.22, canStop=0, mpRegen=1.55, redeployDelay=4.5),
    "47-pozemka": dict(hp=99, damage=17, attackSpeed=.92, canStop=0, mpRegen=1.55, redeployDelay=12),
    "48-fiammetta": dict(hp=113, damage=21, attackSpeed=.74, canStop=0, mpRegen=1.42, redeployDelay=14),
    "49-precis": dict(hp=128, damage=16, attackSpeed=1.0, canStop=0, mpRegen=1.56, redeployDelay=13),
    "50-rosmontis": dict(hp=122, damage=22, attackSpeed=.82, canStop=0, mpRegen=1.55, redeployDelay=15),
    "51-typhon": dict(hp=107, damage=24, attackSpeed=.78, canStop=0, mpRegen=1.5, redeployDelay=14),
}
ALLY_BASE_STATS = DEFENDER_BASE_STATS | GUARD_BASE_STATS | SPECIALIST_BASE_STATS | MEDIC_BASE_STATS | SNIPER_BASE_STATS | {
    "2-archer": dict(hp=84, damage=12, attackSpeed=1.25, canStop=0, mpRegen=1.35, redeployDelay=9),
    "3-crossbowman": dict(hp=92, damage=19, attackSpeed=.76, canStop=0, mpRegen=1.35, redeployDelay=11),
    "4-cleric": dict(hp=90, damage=8, attackSpeed=.87, canStop=0, mpRegen=1.55, redeployDelay=10, basicHeal=10),
    "5-herbalist": dict(hp=98, damage=9, attackSpeed=1.14, canStop=0, mpRegen=1.45, redeployDelay=8.5, basicHeal=7),
    "6-frost-mage": dict(hp=96, damage=13, attackSpeed=1, canStop=0, mpRegen=1.55, redeployDelay=12),
    "7-shadow-thief": dict(hp=102, damage=12, attackSpeed=1.25, mpRegen=1.45, redeployDelay=7.5),
    "10-arcane-mage": dict(hp=93, damage=14, attackSpeed=.97, canStop=0, mpRegen=1.45, redeployDelay=10),
    "24-ripple-mage": dict(hp=100, damage=12, attackSpeed=.91, canStop=0, mpRegen=1.46, redeployDelay=12),
    "25-dream-mage": dict(hp=92, damage=16, attackSpeed=.82, canStop=0, mpRegen=1.43, redeployDelay=12),
    "26-oracle-mage": dict(hp=89, damage=15, attackSpeed=.78, canStop=0, mpRegen=1.45, redeployDelay=11),
    "27-cinder-mage": dict(hp=105, damage=19, attackSpeed=.84, canStop=0, mpRegen=1.48, redeployDelay=14),
    "28-tempest-mage": dict(hp=95, damage=17, attackSpeed=.90, canStop=0, mpRegen=1.48, redeployDelay=14),
    "29-beacon-mage": dict(hp=98, damage=16, attackSpeed=1.10, canStop=0, mpRegen=1.50, redeployDelay=15),
    "30-elegy-mage": dict(hp=107, damage=21, attackSpeed=.90, canStop=0, mpRegen=1.52, redeployDelay=16),
}

MELEE_PROFILES = frozenset((*DEFENDER_BASE_STATS, *GUARD_BASE_STATS, "32-ascalon", "33-gladiia", "34-weedy"))
RANGED_PROFILES = frozenset(("2-archer", "3-crossbowman", *SNIPER_BASE_STATS))
HEALER_PROFILES = frozenset(("4-cleric", "5-herbalist", *MEDIC_BASE_STATS))
MAGE_PROFILES = frozenset(profile for profile in ALLY_BASE_STATS if profile.endswith("-mage"))
SPECIAL_PROFILES = frozenset(("7-shadow-thief", *SPECIALIST_BASE_STATS))
RANGED_SPECIALISTS = frozenset(("31-shamare", "35-angelina", "36-dorothy", "37-ling"))
SCOUT_LENS_PROFILES = RANGED_PROFILES | HEALER_PROFILES | SPECIAL_PROFILES
RELIC_CONTROL_PROFILES = SPECIAL_PROFILES | MAGE_PROFILES

# Allowed tile types: 1 = ground, 2 = elevated.
DEPLOYMENT_TILES = {
    "0-swordsman": [1, 2],
    "1-guardian": [1, 2],
    "2-archer": [2],
    "3-crossbowman": [2],
    "4-cleric": [2],
    "5-herbalist": [2],
    "7-shadow-thief": [1, 2],
    "9-whitehair": [1, 2],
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
    **{profile: [2] for profile in MAGE_PROFILES},
    **{profile: [2] for profile in RANGED_SPECIALISTS},
    **{profile: [2] for profile in MEDIC_BASE_STATS},
    **{profile: [2] for profile in SNIPER_BASE_STATS},
    "32-ascalon": [1],
    "33-gladiia": [1, 2],
    "34-weedy": [1, 2],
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
    "24-ripple-mage": 7,
    "25-dream-mage": 7,
    "26-oracle-mage": 7,
    "27-cinder-mage": 7,
    "28-tempest-mage": 7,
    "29-beacon-mage": 7,
    "30-elegy-mage": 7,
    **{profile: 7 for profile in SPECIALIST_BASE_STATS},
    **{profile: 7 for profile in MEDIC_BASE_STATS},
    **{profile: 7 for profile in SNIPER_BASE_STATS},
}
ATTACK_FRAME_COUNT = 16
ATTACK_RECOVERY_SPEED = 1.65  # Attack cycles per battle second.
ANTI_AIR_PROFILES = (RANGED_PROFILES - {"50-rosmontis"}) | MAGE_PROFILES | RANGED_SPECIALISTS | {"33-gladiia", "44-reed-flame"}


# Base attack offsets facing down. The origin is the deployed character's tile.
DEFAULT_ATTACK_RANGE = ((0, 0), (0, -1))
DEFENDER_ATTACK_RANGE = ((-1, 0), (0, 0), (1, 0), (0, -1))
GUARD_CLEAVE_RANGE = ((0, 0), (-1, -1), (0, -1), (1, -1))
CASTER_FAN_RANGE = ((0, 0), (-1, -1), (0, -1), (1, -1), (-1, -2), (0, -2), (1, -2))
MEDIC_RANGE = tuple((x, y) for y in (0, -1, -2) for x in (-1, 0, 1))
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
    "24-ripple-mage": CASTER_FAN_RANGE,
    "25-dream-mage": ((0, 0), (0, -1), (-1, -2), (0, -2), (1, -2), (0, -3)),
    "26-oracle-mage": CASTER_FAN_RANGE,
    "27-cinder-mage": ((0, 0), (0, -1), (0, -2), (0, -3), (0, -4)),
    "28-tempest-mage": (*CASTER_FAN_RANGE, (0, -3)),
    "29-beacon-mage": CASTER_FAN_RANGE,
    "30-elegy-mage": (*CASTER_FAN_RANGE, (0, -3)),
    "31-shamare": CASTER_FAN_RANGE,
    "32-ascalon": tuple((x, y) for x in (-1, 0, 1) for y in (-1, 0, 1)),
    "33-gladiia": ((0, 0), (0, -1), (0, -2)),
    "34-weedy": DEFAULT_ATTACK_RANGE,
    "35-angelina": CASTER_FAN_RANGE,
    "36-dorothy": (*CASTER_FAN_RANGE, (0, -3)),
    "37-ling": CASTER_FAN_RANGE,
    "38-perfumer": MEDIC_RANGE,
    "39-ptilopsis": MEDIC_RANGE,
    "40-warfarin": (*MEDIC_RANGE, (0, -3)),
    "41-shining": (*MEDIC_RANGE, (0, -3)),
    "42-lumen": (*MEDIC_RANGE, (-2, -1), (2, -1), (0, -3)),
    "43-nightingale": MEDIC_RANGE,
    "44-reed-flame": (*CASTER_FAN_RANGE, (0, -3)),
    "45-pinecone": CASTER_FAN_RANGE,
    "46-april": (*CASTER_FAN_RANGE, (0, -3)),
    "47-pozemka": (*CASTER_FAN_RANGE, (0, -3)),
    "48-fiammetta": (*CASTER_FAN_RANGE, (-1, -3), (0, -3), (1, -3)),
    "49-precis": tuple((x, y) for x in (-1, 0, 1) for y in (-1, 0, 1)),
    "50-rosmontis": (*CASTER_FAN_RANGE, (-1, -3), (0, -3), (1, -3)),
    "51-typhon": (*CASTER_FAN_RANGE, (-1, -3), (0, -3), (1, -3), (0, -4)),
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
    basicHeal: int = 0  # Restores this much HP on a basic action if an ally in range is wounded.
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
    _plasma_sources: dict[int, tuple["Player", float, float, int]] = field(
        default_factory=dict, init=False, repr=False, compare=False)
    _medic_ward: tuple[str, float, float, float] | None = field(default=None, init=False, repr=False, compare=False)
    _cleanse_until: float = field(default=float("-inf"), init=False, repr=False, compare=False)
    _attack_speed_credit: float = field(default=0.0, init=False, repr=False, compare=False)
    _camouflage_end: float = field(default=float("-inf"), init=False, repr=False, compare=False)
    _idle_time_at_attack_start: float = field(default=0.0, init=False, repr=False, compare=False)
    _last_attack_phase: float = field(default=0.0, init=False, repr=False, compare=False)
    _attack_recovery: _AttackRecovery | None = field(default=None, init=False, repr=False, compare=False)
    _defender_stance: _DefenderStance | None = field(default=None, init=False, repr=False, compare=False)
    _defender_impacts: list[DefenderImpact] = field(default_factory=list, init=False, repr=False, compare=False)
    _guard_attack_range: tuple[tuple[int, int], ...] | None = field(default=None, init=False, repr=False, compare=False)
    _relics: frozenset[int] = field(default_factory=frozenset, init=False, repr=False, compare=False)
    _relic_hp_bonus: int = field(default=0, init=False, repr=False, compare=False)
    _relic_speed_bonus: float = field(default=0.0, init=False, repr=False, compare=False)
    _relic_honed: bool = field(default=False, init=False, repr=False, compare=False)
    _relic_battle_started_at: float = field(default=0.0, init=False, repr=False, compare=False)
    _relic_regen_at: float | None = field(default=None, init=False, repr=False, compare=False)

    def __post_init__(self):
        if self.maxHp is None:
            self.maxHp = max(0, self.hp)
        if self.attackRange is None:
            offsets = DEPLOYMENT_ATTACK_RANGES.get(self.profile, DEFAULT_ATTACK_RANGE)
            self.attackRange = [list(offset) for offset in offsets]

    @property
    def is_melee(self) -> bool:
        return self.profile in MELEE_PROFILES

    @property
    def attack_power(self) -> float:
        return max(0, self.damage) * (1.12 if 0 in self._relics else 1.0)

    def apply_relics(self, numbers: Iterable[int], *, upgraded: bool = False, gold: int = 0,
                     now: float = 0.0) -> None:
        self._relics = frozenset(numbers)
        self._relic_honed = 16 in self._relics and upgraded
        self._relic_battle_started_at = now
        self._relic_speed_bonus = (
            (12 + min(12, max(0, gold) // 3)) / 100 if 6 in self._relics else 0
        )
        base_hp = self.maxHp - self._relic_hp_bonus
        bonus = floor(base_hp * .18 + .5) if 1 in self._relics else 0
        if self.hp > 0:
            self.hp = min(base_hp + bonus, max(1, self.hp + bonus - self._relic_hp_bonus))
        self.maxHp = base_hp + bonus
        self._relic_hp_bonus = bonus
        self._relic_regen_at = now + 2 if self.deployed and 13 in self._relics else None

    def relic_damage_bonus(self, *, skill_damage: bool, boss: bool) -> int:
        bonus = 20 if self._relic_honed else 0
        if (10 in self._relics and skill_damage
                or 11 in self._relics and not skill_damage and self.profile in RANGED_PROFILES):
            bonus += 20
        if 23 in self._relics and boss:
            bonus += 25
        return bonus

    def relic_stun_aftermath(self, target: "Monster", starts_at: float) -> None:
        if 14 in self._relics and self.profile in RELIC_CONTROL_PROFILES:
            target.apply_slow(starts_at, 2.0, .75)

    def relic_hit_slow(self, target: "Monster", now: float) -> None:
        if 22 in self._relics and self.profile in RELIC_CONTROL_PROFILES:
            target.apply_slow(now, 1.5, .8)

    def update_relic_regeneration(self, now: float) -> None:
        next_tick = self._relic_regen_at
        if next_tick is not None and now + 1e-9 >= next_tick and self.hp > 0 and self.deployed:
            ticks = 1 + floor((now - next_tick + 1e-9) / 2)
            self._relic_regen_at += ticks * 2
            self.restore_hp(ticks * max(1, floor(self.maxHp * .01 + .5)), source=self)

    @property
    def star_level(self) -> int:
        return 2 if self.champion_copies >= 2 else 1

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
        return self.plasma_bonus(now) + sum(buff.damage_bonus for buff in self._skill_buffs if buff.active_at(now))

    def plasma_bonus(self, now: float) -> int:
        return max((bonus for source, start, end, bonus in self._plasma_sources.values()
                    if source.deployed and source.hp > 0 and start <= now < end), default=0)

    def has_attack_slow(self, now: float) -> bool:
        return any(buff.attack_speed_multiplier < 1 and buff.active_at(now) for buff in self._skill_buffs)

    def cleanse_attack_slow(self, now: float) -> bool:
        if not self.has_attack_slow(now):
            return False
        self._skill_buffs = [replace(buff, expires_at=now)
                             if buff.attack_speed_multiplier < 1 and buff.active_at(now) else buff
                             for buff in self._skill_buffs]
        self._cleanse_until = now + 1.25
        return True

    def apply_attack_slow(self, now: float, duration: float, multiplier: float) -> bool:
        """Track a ground hazard on the same clock as the attack and its frames."""
        expires_at = now + duration
        if (self.hp <= 0 or now < self._cleanse_until or duration <= 0 or not 0 < multiplier < 1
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
        if any(buff.damage_bonus > 0 for buff in active) or (not first_skill_only and self.plasma_bonus(now)):
            kinds.append("power")
        if any(buff.attack_speed_multiplier > 1 for buff in active):
            kinds.append("haste")
        if any(buff.damage_reduction > 0 for buff in active):
            kinds.append("guard")
        return tuple(kinds)

    def mitigate_damage(self, damage: int, now: float, *, ward_reduction: float = 0.0, damage_type="physical") -> int:
        reduction = max(
            (buff.damage_reduction for buff in self._skill_buffs if buff.active_at(now)), default=0.0,
        )
        # HP stays integral, including after reduced single-point damage.
        strongest = max(reduction, ward_reduction, self.ward_reduction_for(self, now, damage_type=damage_type))
        multiplier = 1.0 - strongest
        if self.deployed and 8 in self._relics:
            multiplier *= .88
        if self.deployed and 18 in self._relics and self.is_melee:
            multiplier *= .85
        return max(0, floor(damage * multiplier + 1e-9))

    def can_receive_healing(self, *, source: "Player | None" = None) -> bool:
        return self.hp > 0 and (self.profile != "15-stone-shell" or source is self)

    def restore_hp(self, amount: int, *, source: "Player | None" = None, direct: bool = False) -> int:
        if amount <= 0 or not self.can_receive_healing(source=source) or self.hp >= self.maxHp:
            return 0
        if direct and source is not None:
            bonus = (20 if 2 in source._relics else 0) + (20 if source._relic_honed else 0)
            if 19 in source._relics and source.profile in HEALER_PROFILES and self.hp * 2 <= self.maxHp:
                bonus += 30
            if bonus:
                amount = (amount * (100 + bonus) + 50) // 100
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

    def ward_reduction_for(self, ally: "Player", now: float, *, damage_type="physical") -> float:
        if not self.deployed or self.hp <= 0:
            return 0.0
        if self._medic_ward is not None:
            kind, reduction, start, end = self._medic_ward
            if kind == damage_type and start <= now < end and tuple(ally.pos) in self.attack_cells():
                return reduction
        stance = self._active_defender_stance(now)
        if (self.deployed and self.hp > 0 and stance is not None and stance.skill.effect == "rune-ward"
                and dist(self.pos, ally.pos) <= stance.skill.radius):
            return stance.skill.damage_reduction
        return 0.0

    def receive_attack(self, damage: int, now: float, *, attacker: "Monster", minimum_hp: int = 0,
                       heavy: bool = False, ward_reduction: float = 0.0, damage_type="physical") -> None:
        if damage <= 0 or self.hp <= 0:
            return
        doll = getattr(attacker, "curse_doll", None)
        if doll is not None and doll.affects(attacker, now):
            damage = max(1, round(damage * .65))
        self.expire_defender_stance(now)
        stance = self._active_defender_stance(now)
        if (stance is not None and stance.skill.effect == "stone-shell"
                and (heavy or damage >= stance.skill.shield_threshold)):
            stance.spent = True
            self.restore_hp(stance.skill.heal, source=self, direct=True)
            self._defender_impacts.append(DefenderImpact("stone-break", attacker))
            return

        self.hp = max(minimum_hp, self.hp - self.mitigate_damage(damage, now, ward_reduction=ward_reduction,
                                                                 damage_type=damage_type))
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
            rate = max(0.0, self.mpRegen) * (1.35 if 7 in self._relics else 1.0)
            self.mp = min(max(0.0, self.maxMp), max(0.0, self.mp) + elapsed * rate)

    def redeploy_remaining(self, now: float | None = None) -> float:
        if now is None:
            now = self._animation_time
        return max(0.0, self._redeploy_ready_at - now)

    def reset_animation(self, battle_time: float):
        self.clear_skill_buffs()
        self._camouflage_end = float("-inf")
        if self.deployed and self.hp > 0:
            if self.profile == "46-april":
                self.enable_camouflage(battle_time, 5.0, 40)
            elif self.profile == "45-pinecone":
                self.mp = max(self.mp, 12.0)
        self._plasma_sources.clear()
        self._cleanse_until = float("-inf")
        self._medic_ward = None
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
        self._relic_regen_at = battle_time + 2 if self.deployed and 13 in self._relics else None

    def sync_animation_time(self, battle_time: float):
        if self._state_started_at is None or battle_time < self._animation_time:
            self._state_started_at = battle_time
            self._attack_speed_credit = 0.0
        if battle_time < self._animation_time:
            self._skill_buffs.clear()
            self._camouflage_end = float("-inf")
            self._plasma_sources.clear()
            self._cleanse_until = float("-inf")
            self._medic_ward = None
            self.clear_defender_stance()
            self._guard_attack_range = None
            self._attack_recovery = None
            self._last_attack_phase = 0.0
            self._idle_time_at_attack_start = 0.0
        self._animation_time = battle_time
        self.expire_defender_stance(battle_time)

    def enable_camouflage(self, now, duration, bonus):
        self._camouflage_end = now + duration
        self.apply_skill_buff(now, duration, damage_bonus=bonus)

    def camouflaged(self, now):
        return self.deployed and self.hp > 0 and now < self._camouflage_end

    def attack_cells(self, *, pos=None, direction=None, base=False) -> set[tuple[int, int]]:
        """Return attack cells, optionally previewing another position or facing."""
        x, y = self.pos if pos is None else pos
        direction = self.direction if direction is None else direction
        cells = set()
        offsets = self.attackRange if base else self._guard_attack_range or self.attackRange
        if (4 in self._relics and self.profile in SCOUT_LENS_PROFILES
                and offsets and offsets is self.attackRange):
            front = min(dy for _, dy in offsets)
            offsets = (*offsets, *((dx, dy - 1) for dx, dy in offsets if dy == front))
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

    def wounded_allies_in_range(self, units):
        cells = self.attack_cells()
        return [ally for ally in units
                if ally.race == "people" and ally.deployed and ally.hp < ally.maxHp
                and tuple(ally.pos) in cells and ally.can_receive_healing(source=self)]

    def update_state(self, units, *, now: float | None = None) -> str:
        """Select a motion. In combat, now is the shared battle time in seconds."""
        if now is not None:
            self.sync_animation_time(now)
        stance = self._active_defender_stance(self._animation_time)
        braced = stance is not None and stance.skill.effect == "bastion-stance"
        ready = not braced and self.attackSpeed > 0
        if self.basicHeal:
            units = tuple(units)
        has_target = ready and (
            (self.basicHeal and self.wounded_allies_in_range(units))
            or (self.profile not in PURE_MEDICS and self.targets_in_range(units))
        )
        state = "attack" if has_target else "idle"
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
        relic_time = elapsed * self._relic_speed_bonus
        if 21 in self._relics:
            opening_end = min(now, self._relic_battle_started_at + 15)
            relic_time += max(0.0, opening_end - self._state_started_at) * .20
        elapsed += relic_time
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


def campaign_player(profile: str) -> Player:
    """Build a fresh unit with the same balance used in battle, menus and practice."""
    return Player(profile=profile, cost=DEPLOYMENT_COSTS[profile], allowedTiles=DEPLOYMENT_TILES[profile].copy(),
                  **ALLY_BASE_STATS[profile])
