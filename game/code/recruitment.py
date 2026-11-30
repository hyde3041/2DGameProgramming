"""Single-use, class-specific recruitment rewards."""

from dataclasses import dataclass, field
from random import choice

from character import ANTI_AIR_PROFILES, Player
from user import User, champion_tier


def recruitment_price(champion: Player, *, owned=False) -> int:
    return max(0, champion_tier(champion) - (2 if owned else 1))


@dataclass
class RecruitmentTicket:
    role: str
    candidates: tuple[Player, ...]
    recruited: Player | None = field(init=False, default=None)

    def can_recruit(self, user: User, index: int) -> bool:
        if self.recruited is not None or type(index) is not int or not 0 <= index < len(self.candidates):
            return False
        champion = self.candidates[index]
        return user.can_acquire_champion(champion, recruitment_price(champion, owned=user.owns_champion(champion)))

    def recruit(self, user: User, index: int) -> Player | None:
        if not self.can_recruit(user, index):
            return None
        champion = self.candidates[index]
        price = recruitment_price(champion, owned=user.owns_champion(champion))
        if user.acquire_champion(champion, price):
            self.recruited = champion
        return self.recruited


def roll_recruitment(user: User, catalog, definitions) -> RecruitmentTicket | None:
    """Pick an available class and retain the same candidates when reopened."""
    owned = {member.profile: member for member in user.character}
    roster = {}
    for champion in catalog:
        roster.setdefault(champion.profile, owned.get(champion.profile, champion))

    by_role = {}
    for profile, champion in roster.items():
        if profile == "6-frost-mage" and profile not in owned:
            # Legacy companions already in a party can still awaken.
            continue
        if profile in owned and champion.star_level == 2:
            continue
        role = definitions.get(profile.split("-", 1)[-1], {}).get("class")
        if role:
            by_role.setdefault(role, []).append(champion)
    if not by_role:
        return None

    roles = tuple(by_role)
    if not ANTI_AIR_PROFILES.intersection(owned):
        anti_air_roles = tuple(role for role, candidates in by_role.items()
                               if any(member.profile in ANTI_AIR_PROFILES for member in candidates))
        roles = anti_air_roles or roles
    role = choice(roles)
    candidates = sorted(by_role[role], key=lambda member: recruitment_price(member, owned=member.profile in owned))
    return RecruitmentTicket(role, tuple(candidates))
