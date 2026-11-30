"""Job traits shared by combat, the champion shop and the battle HUD."""

from dataclasses import dataclass

from character import HEALER_PROFILES, MAGE_PROFILES, RANGED_PROFILES, RANGED_SPECIALISTS, SPECIAL_PROFILES


PASSIVE_THRESHOLD = 3
SKILL_THRESHOLD = 5
SUPPORT_HP_PER_SECOND = 3
SUPPORT_SKILL_HP = 35
SUPPORT_SKILL_MP = 25


@dataclass(frozen=True)
class Synergy:
    name: str
    bonus_label: str
    skill_name: str
    skill_description: str
    profiles: frozenset[str]
    damage_bonus: int = 0
    skill_damage: int = 0
    skill_target_limit: int | None = None


# Secondary traits overlap so each job can reach five distinct champions.
SYNERGIES = {
    "attack": Synergy(
        "공격", "소속 기본 공격 피해 +20%", "일제 돌격",
        "소속 동료의 공격 범위 내 적에게 피해 30",
        frozenset({
            "0-swordsman", "1-guardian", "2-archer", "3-crossbowman", "7-shadow-thief", "9-whitehair",
            "18-sun-hammer", "19-chainbreaker", "20-ash-reaper", "21-flameblade", "22-dawnblade",
            "23-thunder-fist", "32-ascalon", "33-gladiia", "34-weedy", "44-reed-flame",
        }),
        damage_bonus=20, skill_damage=30,
    ),
    "ranged": Synergy(
        "원거리", "소속 기본 공격 피해 +20%", "집중 사격",
        "소속 동료의 공격 범위 내 적 최대 3명에게 피해 25",
        RANGED_PROFILES | HEALER_PROFILES | MAGE_PROFILES | RANGED_SPECIALISTS,
        damage_bonus=20, skill_damage=25, skill_target_limit=3,
    ),
    "support": Synergy(
        "지원", "배치 동료 초당 HP 3 회복", "응급 치유",
        "살아 있는 배치 동료의 HP 35·MP 25 회복",
        HEALER_PROFILES | {"1-guardian", "6-frost-mage", "7-shadow-thief",
                           "30-elegy-mage", "31-shamare", "35-angelina", "37-ling"},
    ),
    "tactics": Synergy(
        "특수", "소속 기본 공격 피해 +15%", "전술 폭발",
        "전장에 남은 적 모두에게 피해 20",
        SPECIAL_PROFILES | {"3-crossbowman", "5-herbalist", "6-frost-mage", "9-whitehair",
                            "24-ripple-mage", "25-dream-mage"},
        damage_bonus=15, skill_damage=20,
    ),
}


def champion_synergies(profile: str) -> tuple[str, ...]:
    return tuple(key for key, trait in SYNERGIES.items() if profile in trait.profiles)


def synergy_counts(characters) -> dict[str, int]:
    deployed_profiles = {character.profile for character in characters if character.deployed and character.hp > 0}
    return {key: len(deployed_profiles & trait.profiles) for key, trait in SYNERGIES.items()}
