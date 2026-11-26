"""Battle behavior and MP costs for the existing champion skills."""

from dataclasses import dataclass


@dataclass(frozen=True)
class CharacterSkill:
    id: str
    mp_cost: int
    detail: str
    effect: str
    damage_scale: float = 0.0
    heal: int = 0
    duration: float = 0.0
    target_limit: int | None = 1
    damage_bonus: int = 0
    speed_multiplier: float = 1.0
    damage_reduction: float = 0.0
    radius: float = 0.0
    damage: int = 0
    hp_cost: int = 0
    health_bonus: int = 0
    block_bonus: int = 0
    shield_threshold: int = 0
    hit_count: int = 0
    displacement: float = 0.0


DEFENDER_GUARD = CharacterSkill("guard-stance", 14, "6초간 자신이 받는 피해 30% 감소", "buff",
                                duration=6, damage_reduction=0.30)


CHARACTER_SKILLS = {
    "0-swordsman": (
        CharacterSkill("azure-slash", 14, "6초간 자신의 공격력 +30%", "buff",
                       duration=6, damage_bonus=30),
        CharacterSkill("sword-dance", 28, "8초간 공격력 +35% · 공격 속도 +40%", "buff",
                       duration=8, damage_bonus=35, speed_multiplier=1.4),
    ),
    "1-guardian": (
        CharacterSkill("guardian-oath", 12, "9초간 자신이 받는 피해 45% 감소", "buff",
                       duration=9, damage_reduction=0.45),
        CharacterSkill("shield-bash", 26, "저지 중인 적 1명에게 공격력 160% 피해 · 2.5초 기절", "bash",
                       damage_scale=1.6, duration=2.5),
    ),
    "2-archer": (
        CharacterSkill("rapid-shot", 14, "8초간 자신의 공격 속도 +65%", "buff",
                       duration=8, speed_multiplier=1.65),
        CharacterSkill("split-arrows", 28, "범위 내 최대 4명에게 공격력 150% 화살", "shot",
                       damage_scale=1.5, target_limit=4),
    ),
    "3-crossbowman": (
        CharacterSkill("piercing-bolt", 14, "5초간 자신의 공격력 +50%", "buff",
                       duration=5, damage_bonus=50),
        CharacterSkill("weak-point", 28, "범위 내 적 1명에게 공격력 280% 피해", "shot", damage_scale=2.8),
    ),
    "4-cleric": (
        CharacterSkill("healing-light", 14, "범위 내 체력이 가장 낮은 아군 1명 HP 35 회복", "heal", heal=35),
        CharacterSkill("sanctuary", 28, "범위 내 모든 아군의 HP 30 회복", "heal", heal=30, target_limit=None),
    ),
    "5-herbalist": (
        CharacterSkill("first-aid", 12, "범위 내 체력이 가장 낮은 아군 1명 HP 32 회복", "heal", heal=32),
        CharacterSkill("regeneration-potion", 26, "범위 내 체력이 가장 낮은 아군 1명에게 8초간 초당 HP 6 회복", "regen",
                       heal=6, duration=8),
    ),
    "6-frost-mage": (
        CharacterSkill("frost-bind", 14, "7초간 자신의 공격 속도 +35%", "buff",
                       duration=7, speed_multiplier=1.35),
        CharacterSkill("frozen-prison", 30, "범위 내 모든 적을 3초간 기절", "stun", duration=3, target_limit=None),
    ),
    "7-shadow-thief": (
        CharacterSkill("vital-stab", 14, "6초간 자신의 공격 속도 +55%", "buff",
                       duration=6, speed_multiplier=1.55),
        CharacterSkill("paralysis-needle", 26, "범위 내 적 1명을 3.5초간 기절", "stun", duration=3.5),
    ),
    "9-whitehair": (
        CharacterSkill("crimson-draw", 16, "7초간 자신의 공격력 +40%", "buff",
                       duration=7, damage_bonus=40),
        CharacterSkill("white-storm", 30, "범위 내 적을 찾아 10회 연속 베고 마지막 적을 2초간 기절", "white-storm",
                       damage_scale=.42, hit_count=10, duration=2),
    ),
    "10-arcane-mage": (
        CharacterSkill("arcane-focus", 14, "6초간 자신의 공격력 +30%", "buff",
                       duration=6, damage_bonus=30),
    ),
    "11-field-medic": (
        DEFENDER_GUARD,
        CharacterSkill("field-aid", 22, "1.5칸 내 자신과 아군의 HP 25 회복", "field-aid", heal=25, radius=1.5),
    ),
    "12-bastion": (
        DEFENDER_GUARD,
        CharacterSkill("bastion-stance", 28, "8초간 기본 공격 중지 · 최대/현재 HP +50 · 저지 +2", "bastion-stance",
                       duration=8, health_bonus=50, block_bonus=2),
    ),
    "13-ember-bulwark": (
        DEFENDER_GUARD,
        CharacterSkill("ember-burst", 26, "자신 HP 20 소모 · 1.5칸 내 모든 적에게 피해 40", "ember-burst",
                       radius=1.5, damage=40, hp_cost=20),
    ),
    "14-gravity-warden": (
        DEFENDER_GUARD,
        CharacterSkill("gravity-pull", 30, "2.5칸 내 지상 적을 이동 경로 위에서 최대 1.5칸 끌어당김", "gravity-pull",
                       radius=2.5, displacement=1.5),
    ),
    "15-stone-shell": (
        DEFENDER_GUARD,
        CharacterSkill("stone-shell", 28, "8초 내 피해 12 이상 또는 고대 수호자의 강타 1회 흡수 · 자신 HP 30 회복 · 아군 회복 불가",
                       "stone-shell", duration=8, heal=30, shield_threshold=12),
    ),
    "16-reprisal-guard": (
        DEFENDER_GUARD,
        CharacterSkill("thunder-reprisal", 30, "10초 내 네 번째 공격을 받으면 공격한 적에게 반격 피해 75", "thunder-reprisal",
                       duration=10, damage=75, hit_count=4),
    ),
    "17-rune-bastion": (
        DEFENDER_GUARD,
        CharacterSkill("rune-ward", 32, "10초간 2.5칸 내 자신과 아군이 받는 물리·마법 피해 35% 감소", "rune-ward",
                       duration=10, damage_reduction=0.35, radius=2.5),
    ),
    "18-sun-hammer": (
        CharacterSkill("hammer-tempo", 14, "6초간 공격 속도 +35%", "buff",
                       duration=6, speed_multiplier=1.35),
        CharacterSkill("sun-wheel", 24, "8초간 사거리·공격력 증가, 범위 안의 무작위 적에게 주변 피해. 사용할수록 공격 속도 증가.",
                       "sun-wheel", duration=8, damage_bonus=35, speed_multiplier=1.25, radius=1.1, damage_scale=.55),
    ),
    "19-chainbreaker": (
        CharacterSkill("rush-readiness", 14, "6초간 공격력 +30%", "buff",
                       duration=6, damage_bonus=30),
        CharacterSkill("chain-surge", 28, "8초간 사거리 증가·공격력 +50%·받는 피해 30% 감소. 저지되지 않은 피격 적을 0.75칸 끌어당김.",
                       "chain-surge", duration=8, damage_bonus=50, damage_reduction=.30, displacement=.75),
    ),
    "20-ash-reaper": (
        CharacterSkill("reaper-tempo", 14, "6초간 공격력 +30%", "buff",
                       duration=6, damage_bonus=30),
        CharacterSkill("ash-judgment", 30, "최대 8회 또는 14초. 사거리 확장·공격할수록 공격력 증가·자기 회복. 종료 시 표식 적에게 추가 피해.",
                       "ash-judgment", duration=14, damage_bonus=30, heal=8, hit_count=8, damage_scale=1.8),
    ),
    "21-flameblade": (
        CharacterSkill("flame-focus", 16, "6초간 공격력 +40%", "buff",
                       duration=6, damage_bonus=40),
        CharacterSkill("flame-twilight", 32, "최대 HP +45, HP 전부 회복. 사거리·공격력이 오르며 최대 4명을 타격. 초마다 늘어나는 자기 피해를 받음.",
                       "flame-twilight", damage_bonus=100, target_limit=4, health_bonus=45),
    ),
    "22-dawnblade": (
        CharacterSkill("dawn-focus", 16, "6초간 공격력 +35%", "buff",
                       duration=6, damage_bonus=35),
        CharacterSkill("dawn-cleave", 34, "대기 중 충전을 6중첩까지 모음. 발동하면 9초간 넓은 범위와 추가 피해. 처치할 때 충전 1 감소.",
                       "dawn-cleave", duration=9, damage_bonus=50, target_limit=None, damage_scale=.35),
    ),
    "23-thunder-fist": (
        CharacterSkill("fist-tempo", 16, "6초간 공격 속도 +40%", "buff",
                       duration=6, speed_multiplier=1.4),
        CharacterSkill("thunder-forms", 22, "대상과 주변 적에게 공격력 170% 피해. 5번째 사용 후 사거리가 늘고 기본공격 2연타, MP 충전 시 자동 발동.",
                       "thunder-forms", damage_scale=1.7, radius=1.25),
    ),
}


def character_skill(profile: str, slot: int) -> CharacterSkill | None:
    """Look up a champion's one-based authored skill slot."""
    skills = CHARACTER_SKILLS.get(profile, ())
    if type(slot) is int and 1 <= slot <= len(skills):
        return skills[slot - 1]
    return None
