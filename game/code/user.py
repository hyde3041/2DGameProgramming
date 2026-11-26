from bisect import bisect_right
from random import choice, choices

from character import Player


MAX_COST = 99
costCount = 1  # Seconds between cost increases. Must be positive.
CHAMPION_SHOP_SCENE = 3
BATTLE_REWARD_SCENE = 4
FORMATION_SCENE = 5
FORMATION_SIZE = 8
CHAMPION_SHOP_SIZE = 5
CHAMPION_SHOP_REFRESH_COST = 2
CHAMPION_CLEAR_GOLD = 5
CLEAR_XP = 2
SHOP_XP_PRICE = 4
SHOP_XP_AMOUNT = 4
SHOP_LEVEL_XP = (0, 4, 10, 18, 28)
SHOP_TIER_WEIGHTS_BY_LEVEL = (
    (55, 26, 14, 5, 1),
    (39, 32, 21, 8, 3),
    (28, 33, 25, 14, 8),
    (18, 29, 31, 22, 15),
    (9, 23, 33, 35, 32),
)
CHAMPION_SHOP_PRICES = {
    "0-swordsman": 1,
    "1-guardian": 1,
    "2-archer": 1,
    "3-crossbowman": 1,
    "4-cleric": 1,
    "5-herbalist": 1,
    "6-frost-mage": 3,
    "7-shadow-thief": 1,
    "9-whitehair": 4,
    "10-arcane-mage": 1,
    "11-field-medic": 2,
    "12-bastion": 3,
    "13-ember-bulwark": 3,
    "14-gravity-warden": 4,
    "15-stone-shell": 4,
    "16-reprisal-guard": 5,
    "17-rune-bastion": 5,
    "18-sun-hammer": 2,
    "19-chainbreaker": 3,
    "20-ash-reaper": 3,
    "21-flameblade": 4,
    "22-dawnblade": 5,
    "23-thunder-fist": 5,
}


def champion_shop_price(character: Player) -> int:
    return CHAMPION_SHOP_PRICES.get(character.profile, max(1, character.cost - 4))


def _tier_percentages(weights: tuple[int, ...]) -> tuple[int, ...]:
    total = sum(weights)
    if not total:
        return (0,) * len(weights)
    shares = [divmod(weight * 100, total) for weight in weights]
    percentages = [percent for percent, _ in shares]
    # Allocate rounding points by remainder so the display always totals 100%.
    by_remainder = sorted(range(len(shares)), key=lambda index: shares[index][1], reverse=True)
    for index in by_remainder[:100 - sum(percentages)]:
        percentages[index] += 1
    return tuple(percentages)


class User:
    def __init__(self, hp: int = 0, money: int = 0, *, scene=None):
        self.pos: list[int] = []
        self.item: list = []
        self.character: list[Player] = []
        self.hp = hp
        self.money = money
        self.cost = 0
        self.xp = 0
        self.scene = scene
        self.battle_room: int | None = None
        self.champion_shop: list[Player | None] = []
        self._formation: tuple[Player | None, ...] | None = None
        self._formation_draft: tuple[Player | None, ...] | None = None
        self._cost_updated_at: float | None = None

    def _owned_formation_slots(self, slots: tuple[Player | None, ...] | None) -> tuple[Player | None, ...]:
        owned = {id(member): member for member in self.character}
        if slots is not None:
            return tuple(owned.get(id(member)) for member in slots)
        first_members = tuple(owned.values())[:FORMATION_SIZE]
        return first_members + (None,) * (FORMATION_SIZE - len(first_members))

    @property
    def battle_party(self) -> tuple[Player, ...]:
        return tuple(member for member in self._owned_formation_slots(self._formation) if member is not None)

    @property
    def formation_slots(self) -> tuple[Player | None, ...]:
        slots = self._formation_draft if self.scene == FORMATION_SCENE else self._formation
        return self._owned_formation_slots(slots)

    def open_formation(self) -> bool:
        if self.scene != 1:
            return False
        self._formation_draft = self.formation_slots
        self.scene = FORMATION_SCENE
        return True

    def close_formation(self, *, save: bool = False) -> bool:
        if self.scene != FORMATION_SCENE:
            return False
        if save:
            slots = self.formation_slots
            if all(member is None for member in slots):
                return False
            self._formation = slots
        self._formation_draft = None
        self.scene = 1
        return True

    def set_formation_slot(self, index: int, character: Player | None) -> bool:
        if self.scene != FORMATION_SCENE or type(index) is not int or not 0 <= index < FORMATION_SIZE:
            return False
        if character is not None and not any(member is character for member in self.character):
            return False
        slots = list(self.formation_slots)
        if character is not None:
            for source, member in enumerate(slots):
                if member is character:
                    slots[source] = slots[index]
                    break
        slots[index] = character
        self._formation_draft = tuple(slots)
        return True

    def quick_fill_formation(self) -> bool:
        if self.scene != FORMATION_SCENE:
            return False
        slots = self.formation_slots
        used = {id(member) for member in slots if member is not None}
        remaining = iter({id(member): member for member in self.character if id(member) not in used}.values())
        self._formation_draft = tuple(member if member is not None else next(remaining, None) for member in slots)
        return True

    def clear_formation(self) -> bool:
        if self.scene != FORMATION_SCENE:
            return False
        self._formation_draft = (None,) * FORMATION_SIZE
        return True

    def begin_battle(self, room: int, now: float):
        self.champion_shop.clear()
        self._formation_draft = None
        self.battle_room = room
        self.scene = 2
        self.cost = min(MAX_COST, 30 + 2 * (self.level - 1))
        self._cost_updated_at = now
        for character in self.character:
            character.deployed = False
            character.direction = "down"
            character.mp = 0.0
            character._redeploy_ready_at = now
            character.reset_animation(now)

    def can_deploy(self, character: Player, now: float | None = None) -> bool:
        return (
            self.scene == 2
            and any(member is character for member in self.battle_party)
            and character.hp > 0
            and not character.deployed
            and character.redeploy_remaining(now) <= 0
            and self.cost >= character.cost
        )

    def deploy_character(self, character: Player, pos, now: float, *, direction: str = "down") -> bool:
        if direction not in ("up", "down", "left", "right") or not self.can_deploy(character, now):
            return False
        position = list(pos)
        if any(member.deployed and member.pos == position for member in self.character):
            return False
        self.cost -= character.cost
        character.pos = position
        character.direction = direction
        character.deployed = True
        character.reset_animation(now)
        return True

    def withdraw_character(self, character: Player, now: float) -> bool:
        if (self.scene != 2 or not any(member is character for member in self.character)
                or not character.deployed):
            return False
        character.update_mp(now)
        character.deployed = False
        character.direction = "down"
        character.reset_animation(now)
        character._redeploy_ready_at = now + max(0.0, character.redeployDelay)
        return True

    def update_battle(self, now: float):
        self.update_cost(now)
        for character in self.character:
            character.update_mp(now)
            character.sync_animation_time(now)

    def update_cost(self, now: float):
        if self._cost_updated_at is None:
            return
        gained = int((now - self._cost_updated_at) / costCount)
        if gained > 0:
            self.cost = min(self.cost + gained, MAX_COST)
            self._cost_updated_at += gained * costCount

    @property
    def level(self) -> int:
        return bisect_right(SHOP_LEVEL_XP, self.xp)

    @property
    def xp_to_next_level(self) -> int:
        level = self.level
        return SHOP_LEVEL_XP[level] - self.xp if level < len(SHOP_LEVEL_XP) else 0

    @property
    def shop_odds(self) -> tuple[int, ...]:
        """Nominal first-slot percentages when all five tiers are stocked."""
        return _tier_percentages(SHOP_TIER_WEIGHTS_BY_LEVEL[self.level - 1])

    @property
    def available_shop_odds(self) -> tuple[int, ...]:
        """Show first-slot tier percentages for a fresh roll of the current roster."""
        tiers = self._shop_tiers()
        weights = SHOP_TIER_WEIGHTS_BY_LEVEL[self.level - 1]
        return _tier_percentages(tuple(weight if tier in tiers else 0 for tier, weight in enumerate(weights, 1)))

    def can_buy_shop_xp(self) -> bool:
        return (self.scene == CHAMPION_SHOP_SCENE and self.money >= SHOP_XP_PRICE
                and self.xp_to_next_level > 0)

    def buy_shop_xp(self) -> bool:
        if not self.can_buy_shop_xp():
            return False
        self.money -= SHOP_XP_PRICE
        self.xp = min(SHOP_LEVEL_XP[-1], self.xp + SHOP_XP_AMOUNT)
        return True

    def _shop_tiers(self) -> dict[int, list[Player]]:
        tiers = {}
        seen_profiles = set()
        last_tier = len(SHOP_TIER_WEIGHTS_BY_LEVEL[0])
        for character in self.character:
            if character.profile in seen_profiles:
                continue
            seen_profiles.add(character.profile)
            tier = min(champion_shop_price(character), last_tier)
            tiers.setdefault(tier, []).append(character)
        return tiers

    def _roll_champion_shop(self, *, new_profiles: set[str] | None = None) -> list[Player | None]:
        weights = SHOP_TIER_WEIGHTS_BY_LEVEL[self.level - 1]
        tiers = self._shop_tiers()
        offer_limit = min(CHAMPION_SHOP_SIZE, sum(len(pool) for pool in tiers.values()))
        offers = []
        while len(offers) < offer_limit:
            available = tiers
            if new_profiles and len(offers) == offer_limit - 1:
                # Preserve normal draws until the last slot, then guarantee a changed lineup.
                available = {}
                for tier, pool in tiers.items():
                    unseen = [champion for champion in pool if champion.profile in new_profiles]
                    if unseen:
                        available[tier] = unseen
            # Draw a tier first so tiers with more champions do not get extra weight.
            tier, = choices(tuple(available), weights=[weights[value - 1] for value in available])
            champion = choice(available[tier])
            if new_profiles and champion.profile in new_profiles:
                new_profiles = None
            pool = tiers[tier]
            offers.append(champion)
            pool.remove(champion)
            if not pool:
                del tiers[tier]
        return offers

    def can_buy_champion(self, slot: int) -> bool:
        if (self.scene != CHAMPION_SHOP_SCENE or type(slot) is not int
                or not 0 <= slot < len(self.champion_shop)):
            return False
        champion = self.champion_shop[slot]
        return (champion is not None
                and champion.star_level < 2
                and any(champion is character for character in self.character)
                and self.money >= champion_shop_price(champion))

    def buy_champion(self, slot: int) -> bool:
        if not self.can_buy_champion(slot):
            return False
        champion = self.champion_shop[slot]
        assert champion is not None
        self.money -= champion_shop_price(champion)
        champion.champion_copies += 1
        self.champion_shop[slot] = None
        return True

    def _new_shop_profiles(self) -> set[str]:
        if self.scene != CHAMPION_SHOP_SCENE or self.money < CHAMPION_SHOP_REFRESH_COST:
            return set()
        visible = {champion.profile for champion in self.champion_shop if champion is not None}
        return {champion.profile for champion in self.character} - visible

    def can_refresh_champion_shop(self) -> bool:
        return bool(self._new_shop_profiles())

    def refresh_champion_shop(self) -> bool:
        new_profiles = self._new_shop_profiles()
        if not new_profiles:
            return False
        self.champion_shop = self._roll_champion_shop(new_profiles=new_profiles)
        self.money -= CHAMPION_SHOP_REFRESH_COST
        return True

    def open_champion_shop(self) -> bool:
        if self.scene != BATTLE_REWARD_SCENE:
            return False
        self.champion_shop = self._roll_champion_shop()
        self.scene = CHAMPION_SHOP_SCENE
        return True

    def close_battle_rewards(self) -> None:
        if self.scene == BATTLE_REWARD_SCENE:
            self.scene = 1

    def close_champion_shop(self) -> None:
        if self.scene == CHAMPION_SHOP_SCENE:
            self.champion_shop.clear()
            self.scene = 1

    def finish_battle(self, cleared: bool) -> bool:
        """Return whether this battle recorded a new room clear."""
        if self.battle_room is None:
            return False
        first_clear = cleared and self.battle_room not in self.pos
        if first_clear:
            self.xp = min(SHOP_LEVEL_XP[-1], self.xp + CLEAR_XP)
            self.pos.append(self.battle_room)
            self.money += CHAMPION_CLEAR_GOLD

        self.battle_room = None
        self.champion_shop.clear()
        self._cost_updated_at = None
        self.scene = BATTLE_REWARD_SCENE if first_clear else 1
        for character in self.character:
            character.deployed = False
            character.direction = "down"
            character.mp = 0.0
            character._redeploy_ready_at = 0.0
            character.reset_animation(0.0)
        return first_clear
