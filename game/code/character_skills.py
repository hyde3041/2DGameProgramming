"""Battle behavior and MP costs for champion skills."""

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
    deployment_gain: int = 0


DEFENDER_GUARD = CharacterSkill("guard-stance", 14, "6초간 자신이 받는 피해 30% 감소", "buff",
                                duration=6, damage_reduction=0.30)


ECHO_PULSE_COUNT = 3
ECHO_WINDUP = .24
SWORD_RAIN_WINDUP = .29
SWORD_RAIN_INTERVAL = .28
SWORD_RAIN_SECONDS = SWORD_RAIN_WINDUP + SWORD_RAIN_INTERVAL + .17
ECHO_INTERVAL = .48
CASTER_RELEASE = .30
CASTER_PULSE_INTERVALS = {"oracle-field": .8, "cinder-lane": .8, "tempest-chain": .45,
                          "beacon-swarm": .65, "elegy-chorus": .8}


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
        CharacterSkill("sword-rain", 28, "배치 코스트 9 회복. 주변 2칸의 지상·공중 적에게 공격력 105%의 마법 피해를 두 번 주고 2초간 기절시킨다.",
                       "sword-rain", damage_scale=1.05, duration=2, hit_count=2, deployment_gain=9),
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
    "24-ripple-mage": (
        CharacterSkill("resonant-focus", 14, "6초간 공격 속도 +30%", "buff",
                       duration=6, speed_multiplier=1.30),
        CharacterSkill("echo-wave", 30, "전방 한 줄을 더해 범위 내 적을 공격력 55%로 3회 타격. 일반 적은 1.15초간 35% 감속, 지상 적은 최대 0.25칸 후퇴.",
                       "echo-wave", damage_scale=.55, duration=1.15, speed_multiplier=.65,
                       target_limit=None, hit_count=ECHO_PULSE_COUNT, displacement=.25),
    ),
    "25-dream-mage": (
        CharacterSkill("lull-focus", 14, "6초간 공격력 +30%", "buff",
                       duration=6, damage_bonus=30),
        CharacterSkill("dream-seed", 28, "보스를 제외한 적 최대 2명을 2.4초간 재움. 깨어날 때 1.15칸 내 적에게 공격력 110% 피해.",
                       "dream-seed", damage_scale=1.10, duration=2.4, target_limit=2, radius=1.15),
    ),
    "26-oracle-mage": (
        CharacterSkill("oracle-focus", 14, "6초간 공격력 +25%", "buff", duration=6, damage_bonus=25),
        CharacterSkill("oracle-field", 26, "전방 사거리가 한 줄 늘어나며, 범위 내 모든 적을 공격력 80%로 4회 동시 타격.",
                       "oracle-field", damage_scale=.80, hit_count=4, target_limit=None),
    ),
    "27-cinder-mage": (
        CharacterSkill("cinder-focus", 15, "6초간 공격력 +35%", "buff", duration=6, damage_bonus=35),
        CharacterSkill("cinder-lane", 30, "전방 직선의 지상 적 전체에 공격력 80%로 6회 화상 피해.",
                       "cinder-lane", damage_scale=.80, hit_count=6, target_limit=None),
    ),
    "28-tempest-mage": (
        CharacterSkill("tempest-focus", 15, "6초간 공격 속도 +35%", "buff", duration=6, speed_multiplier=1.35),
        CharacterSkill("tempest-chain", 32, "범위 내 체력이 가장 높은 적의 위치에 4회 낙뢰. 폭풍 안의 적을 시작으로 "
                       "1.5칸 안의 다음 적까지 최대 3명을 연쇄 타격.", "tempest-chain",
                       damage_scale=.80, hit_count=4, target_limit=3, radius=1.5),
    ),
    "29-beacon-mage": (
        CharacterSkill("beacon-focus", 16, "6초간 공격 속도 +40%", "buff", duration=6, speed_multiplier=1.4),
        CharacterSkill("beacon-swarm", 34, "전장 전체에 드론을 6회 출격. 매번 출구에 가까운 적 최대 3명을 추적해 "
                       "공격력 80% 피해.", "beacon-swarm", damage_scale=.80, hit_count=6, target_limit=3),
    ),
    "30-elegy-mage": (
        CharacterSkill("elegy-focus", 16, "6초간 공격력 +35%", "buff", duration=6, damage_bonus=35),
        CharacterSkill("elegy-chorus", 34, "4초간 확장 범위 내 적 최대 4명을 5회 타격. 범위 안의 적 투사체를 "
                       "92% 감속하고 종료 시 남아 있는 투사체를 소멸.", "elegy-chorus",
                       damage_scale=.85, hit_count=5, duration=4, target_limit=4, speed_multiplier=.08),
    ),
    "31-shamare": (
        CharacterSkill("shamare-focus", 10, "6초간 공격 속도 +25%", "buff", duration=6, speed_multiplier=1.25),
        CharacterSkill("curse-doll", 18, "선택한 칸에 12초간 인형 설치. 1.5칸 내 적의 공격 피해 35% 감소, 받는 피해 30% 증가.",
                       "curse-doll", duration=12, radius=1.5),
    ),
    "32-ascalon": (
        CharacterSkill("ascalon-focus", 12, "6초간 공격력 +30%", "buff", duration=6, damage_bonus=30),
        CharacterSkill("shadow-corrosion", 24, "주변 지상 적을 1초마다 4회 침식. 4초간 최대 3중첩 지속 피해, 일반 적은 중첩당 15% 감속. 처치 시 주변에 1중첩 전파.",
                       "shadow-corrosion", damage_scale=.34, duration=4, hit_count=4, radius=1.35),
    ),
    "33-gladiia": (
        CharacterSkill("gladiia-focus", 12, "6초간 공격력 +35%", "buff", duration=6, damage_bonus=35),
        CharacterSkill("tidal-vortex", 27, "가장 먼 적의 발을 3초간 묶고 소용돌이로 주변을 6회 타격. 지상 적을 중심에 모은 뒤 자신에게 당김. 보스는 피해만 받음.",
                       "tidal-vortex", damage_scale=.45, duration=3, hit_count=6, radius=1.5, displacement=1.5),
    ),
    "34-weedy": (
        CharacterSkill("weedy-focus", 13, "6초간 공격력 +35%", "buff", duration=6, damage_bonus=35),
        CharacterSkill("nitrogen-cannon", 27, "전방 4칸에 수압포를 발사해 지상 적을 밀어냄. 4초간 실제 이동 거리 1칸마다 공격력 55%의 추가 피해. 보스는 밀리지 않음.",
                       "nitrogen-cannon", damage_scale=1.45, duration=4, displacement=1.5),
    ),
    "35-angelina": (
        CharacterSkill("angelina-focus", 13, "6초간 공격 속도 +35%", "buff", duration=6, speed_multiplier=1.35),
        CharacterSkill("antigravity-field", 28, "6초간 넓어진 범위에서 적 최대 4명을 동시에 공격. 전장의 일반 적이 밀치기와 끌어당기기에 1.5배 멀리 이동.",
                       "antigravity-field", damage_scale=.85, duration=6, hit_count=6, target_limit=4),
    ),
    "36-dorothy": (
        CharacterSkill("dorothy-focus", 14, "6초간 공격 속도 +35%", "buff", duration=6, speed_multiplier=1.35),
        CharacterSkill("resonance-trap", 12, "선택한 칸에 공명 지뢰 설치. 지상 적이 밟으면 십자 2칸에 공격력 240% 피해와 3초 감속을 주고 범위 내 지뢰가 연쇄 폭발.",
                       "resonance-trap", damage_scale=2.4, duration=3, speed_multiplier=.45),
    ),
    "37-ling": (
        CharacterSkill("ling-focus", 14, "6초간 공격력 +35%", "buff", duration=6, damage_bonus=35),
        CharacterSkill("dragon-confluence", 16, "선택한 칸에 적을 저지하는 용을 소환. 인접한 용을 합체시키고 소환·합체 시 8초간 주변에 주기적으로 피해.",
                       "dragon-confluence", duration=8, damage_scale=.65, radius=1.25),
    ),
    "45-pinecone": (
        CharacterSkill("nail-burst", 12, "산탄 한 발을 소모해 전방 범위 전체에 165% 피해. MP 12마다 한 발, 최대 3발.",
                       "nail-burst", damage_scale=1.65),
        CharacterSkill("overpressure-burst", 24, "산탄 두 발을 소모해 전방 범위 전체에 270% 피해. 인접 칸은 350%.",
                       "overpressure-burst", damage_scale=2.70),
    ),
    "46-april": (
        CharacterSkill("april-focus", 12, "6초간 공격 속도 +30%. 배치 시 자동으로 5초간 위장하고 공격력 +40%.",
                       "buff", duration=6, speed_multiplier=1.30),
        CharacterSkill("flexible-camouflage", 21, "다시 위장해 8초간 적의 일반 공격 대상으로 선택되지 않고 공격력 +40%.",
                       "flexible-camouflage", duration=8, damage_bonus=40),
    ),
    "47-pozemka": (
        CharacterSkill("typewriter", 12, "선택한 고지대에 20초간 타자기 설치. 본체와 같은 방향을 향해 독립 사격. 재설치 시 이전 기계 회수.",
                       "typewriter", duration=20, damage_scale=.75),
        CharacterSkill("crossfire-burst", 22, "본체와 설치한 타자기가 각각 자신의 사거리 안에 있는 적에게 3연사.",
                       "crossfire-burst", damage_scale=.92, hit_count=3),
    ),
    "48-fiammetta": (
        CharacterSkill("fiammetta-focus", 14, "6초간 공격력 +35%.", "buff", duration=6, damage_bonus=35),
        CharacterSkill("fixed-barrage", 25, "전방 3칸 지점을 계속 포격. 반경 1.35칸에 125%, 중심 0.55칸은 205% 피해. 다시 눌러 종료.",
                       "fixed-barrage", damage_scale=1.25, radius=1.35),
    ),
    "49-precis": (
        CharacterSkill("precis-focus", 13, "6초간 회전 칼날의 공격력 +40%.", "buff", duration=6, damage_bonus=40),
        CharacterSkill("crescent-orbit", 25, "칼날 3개가 2.4초 동안 반경 2.45칸까지 퍼졌다 돌아옴. 각 칼날에 닿으면 130% 피해.",
                       "crescent-orbit", duration=2.4, damage_scale=1.30, radius=2.45),
    ),
    "50-rosmontis": (
        CharacterSkill("rosmontis-focus", 15, "7초간 공격력 +35%.", "buff", duration=7, damage_bonus=35),
        CharacterSkill("tactical-walls", 30, "범위 내 지상에 전술 장벽 최대 2개를 투하. 장벽은 10초간 적 2명씩 저지. 그동안 저지된 적 최대 2명에게 집중 사격.",
                       "tactical-walls", duration=10, damage_scale=1.65, target_limit=2),
    ),
    "51-typhon": (
        CharacterSkill("typhon-focus", 15, "7초간 공격력 +40%.", "buff", duration=7, damage_bonus=40),
        CharacterSkill("hunting-mark", 32, "범위 안 최대 HP가 가장 높은 적을 표식. 사거리 밖까지 추적하며 4차례에 걸쳐 화살 3발씩 발사. 인접 적에게 분산되고 착탄 시 피해.",
                       "hunting-mark", damage_scale=.80, hit_count=4, radius=1.15),
    ),
}


MEDIC_RELEASE = .25
MEDIC_SIGNATURES = {
    "38-perfumer": CharacterSkill("lavender-fragrance", 22, "1초마다 6회 전장의 아군 전체 HP 3 회복. 범위 내 부상자 최대 3명은 HP 12 추가 회복.",
                                  "lavender-fragrance", heal=12, duration=6, hit_count=6, target_limit=3),
    "39-ptilopsis": CharacterSkill("enkephalin", 24, "전방 사거리 +1칸. 0.6초마다 범위 내 아군 최대 3명의 HP를 14씩 8회 회복.",
                                   "enkephalin", heal=14, duration=4.8, hit_count=8, target_limit=3),
    "40-warfarin": CharacterSkill("unstable-plasma", 24, "6초간 범위 내 공격력이 가장 높은 동료 1명의 공격력 +60%. 자신과 대상은 매초 최대 HP 3%를 소모하며 HP 1에서 멈춤.",
                                  "unstable-plasma", duration=6, hit_count=6, damage_bonus=60, hp_cost=3),
    "41-shining": CharacterSkill("creed-field", 28, "6초간 범위 내 아군의 물리 피해 40% 감소. 매초 부상자 1명의 HP 24 회복.",
                                 "creed-field", duration=6, hit_count=6, damage_reduction=.40, heal=24),
    "42-lumen": CharacterSkill("undying-beacon", 27, "1초마다 5회 아군 1명의 HP 25 회복. 공격 감속 중인 아군을 우선해 정화하고 1.25초간 재적용 방지.",
                               "undying-beacon", duration=5, hit_count=5, heal=25),
    "43-nightingale": CharacterSkill("sanctuary-lantern", 32, "6초간 전방 사거리 +1칸. 범위 내 아군의 마법 피해 50% 감소. 매초 최대 3명의 HP 18 회복.",
                                     "sanctuary-lantern", duration=6, hit_count=6, target_limit=3, heal=18, damage_reduction=.5),
    "44-reed-flame": CharacterSkill("life-ember", 32, "5회(1초 간격) 적 2명에 불씨. 명중·1초 뒤 각각 공격력 65% 피해. 2초 내 사망 시 1.25칸 연쇄 폭발(100%)·아군 HP 12 회복.",
                                    "life-ember", duration=5, hit_count=5, target_limit=2, damage_scale=.65, radius=1.25, heal=12),
}
MEDIC_FOCUS_COSTS = {
    "38-perfumer": 13,
    "39-ptilopsis": 14,
    "40-warfarin": 14,
    "41-shining": 15,
    "42-lumen": 15,
    "43-nightingale": 16,
    "44-reed-flame": 16,
}
for _profile, _signature in MEDIC_SIGNATURES.items():
    CHARACTER_SKILLS[_profile] = (
        CharacterSkill(_profile.split("-", 1)[1] + "-focus", MEDIC_FOCUS_COSTS[_profile], "6초간 기본 행동 속도 +30%",
                       "buff", duration=6, speed_multiplier=1.3),
        _signature,
    )


def character_skill(profile: str, slot: int) -> CharacterSkill | None:
    """Look up a champion's one-based authored skill slot."""
    skills = CHARACTER_SKILLS.get(profile, ())
    if type(slot) is int and 1 <= slot <= len(skills):
        return skills[slot - 1]
    return None
