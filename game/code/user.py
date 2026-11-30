from bisect import bisect_right
from collections.abc import Iterable
from math import ceil
from character import Player
from expedition_fortune import MAX_LIGHT, ExpeditionFortune, lantern_penalties
from relics import RELICS


MAX_COST = 99
costCount = 1  # Seconds between cost increases. Must be positive.
BATTLE_REWARD_SCENE = 4
FORMATION_SCENE = 5
STARTER_SELECTION_SCENE = 6
RELIC_SCENE = 7
OPERATION_PREVIEW_SCENE = 8
COIN_EXCHANGE_SCENE = 12
STARTER_COUNT = 3
FORMATION_SIZE = 8
CHAMPION_CLEAR_GOLD = 5
CLEAR_XP = 2
STARTING_HOPE = 2
CLEAR_HOPE = 2
SHOP_XP_PRICE = 4
SHOP_XP_AMOUNT = 4
SHOP_LEVEL_XP = (0, 4, 10, 18, 28)
CHAMPION_TIERS = {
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
    "24-ripple-mage": 3,
    "25-dream-mage": 3,
    "26-oracle-mage": 2,
    "27-cinder-mage": 4,
    "28-tempest-mage": 4,
    "29-beacon-mage": 5,
    "30-elegy-mage": 5,
    "31-shamare": 2,
    "32-ascalon": 3,
    "33-gladiia": 3,
    "34-weedy": 4,
    "35-angelina": 4,
    "36-dorothy": 5,
    "37-ling": 5,
    "38-perfumer": 2,
    "39-ptilopsis": 3,
    "40-warfarin": 3,
    "41-shining": 4,
    "42-lumen": 4,
    "43-nightingale": 5,
    "44-reed-flame": 5,
    "45-pinecone": 2,
    "46-april": 3,
    "47-pozemka": 3,
    "48-fiammetta": 4,
    "49-precis": 4,
    "50-rosmontis": 5,
    "51-typhon": 5,
}


def champion_tier(character: Player) -> int:
    return CHAMPION_TIERS.get(character.profile, max(1, character.cost - 4))


class User:
    def __init__(self, hp: int = 0, money: int = 0, *, scene=None):
        self.pos: list[int] = []
        self.expedition = ExpeditionFortune()
        self.last_coin_reward_notice = ""
        self.item: list[int] = []
        self.character: list[Player] = []
        self.hp = hp
        self._defense_capacity = hp
        self._canteen_defense = 0
        self._battle_defense_bonus = 0
        self._queued_battle_defense = 0
        self._queued_starting_cost = 0
        self._ember_spent = False
        self._honed_profiles: set[str] = set()
        self._relic_rerolls = 0
        self.money = money
        self.hope = STARTING_HOPE
        self.cost = 0
        self.xp = 0
        self.scene = scene
        self.battle_room: int | None = None
        self._champion_catalog: tuple[Player, ...] = ()
        self._starter_selection: list[Player] = []
        self._formation: tuple[Player | None, ...] | None = None
        self._formation_draft: tuple[Player | None, ...] | None = None
        self._formation_return_scene = 1
        self._cost_updated_at: float | None = None

    def has_relic(self, number: int) -> bool:
        return number in self.item

    def available_relics(self) -> tuple[int, ...]:
        return tuple(number for number in RELICS if not self.has_relic(number))

    def award_relic(self, number: int) -> bool:
        if type(number) is not int or number not in RELICS or self.has_relic(number):
            return False
        self.item.append(number)
        if number == 5:
            self._defense_capacity += 3
            self.hp += 3
        elif number == 20:
            self._relic_rerolls = 2
        return True

    def can_buy_relic(self, number: int) -> bool:
        return (type(number) is int and number in RELICS and not self.has_relic(number)
                and self.money >= RELICS[number].price)

    def buy_relic(self, number: int) -> bool:
        if not self.can_buy_relic(number) or not self.award_relic(number):
            return False
        self.money -= RELICS[number].price
        return True

    @property
    def relic_rerolls(self) -> int:
        return self._relic_rerolls

    def spend_relic_reroll(self) -> bool:
        if not self._relic_rerolls:
            return False
        self._relic_rerolls -= 1
        return True

    @property
    def defense_capacity(self) -> int:
        return self._defense_capacity + self._canteen_defense + self._battle_defense_bonus

    @property
    def next_battle_defense(self) -> int:
        return self._starting_resources(self.expedition.light)[0]

    @property
    def next_battle_starting_cost(self) -> int:
        return self._starting_resources(self.expedition.light)[1]

    def expedition_resources(self, room_number: int) -> tuple[int, int]:
        return self._starting_resources(self.expedition.projected_light(room_number))

    def _starting_resources(self, light: int, *, notify: bool = False) -> tuple[int, int]:
        defense_loss, cost_loss = lantern_penalties(light)
        defense = self._defense_capacity + self._canteen_defense
        if self.expedition.has("ballast"):
            defense += 3
        if self._queued_battle_defense or defense_loss:
            defense = max(1, defense + self._queued_battle_defense - defense_loss)
        cost = 30 + 2 * (self.level - 1) + (4 if self.has_relic(9) else 0)
        if self.expedition.has("laststand"):
            defense = 1
            cost += 15
        if self.expedition.has("loan"):
            cost += 12
        cost = max(0, min(MAX_COST, cost + self._queued_starting_cost - cost_loss))
        if self.expedition.has("toll"):
            toll = min(cost, 4)
            cost -= toll
            if notify and toll:
                self.expedition.pending_notices.append(("toll", f"통행세 · 시작 배치 자원 -{toll}"))
        return defense, cost

    def queue_next_battle_bonus(self, *, defense: int = 0, starting_cost: int = 0) -> None:
        self._queued_battle_defense += defense
        self._queued_starting_cost += starting_cost

    @property
    def ember_available(self) -> bool:
        return self.has_relic(17) and not self._ember_spent

    def revive_defense(self) -> bool:
        if self.scene != 2 or self.hp != 0 or not self.ember_available:
            return False
        self._ember_spent = True
        self.hp = max(1, ceil(self._defense_capacity * .30))
        return True

    def take_defense_damage(self, amount: int) -> None:
        if amount <= 0:
            return
        if self.expedition.use_seal(self.cost):
            self.cost -= 5
            amount -= 1
        if amount > 0:
            self.expedition.defense_breached = True
        self.hp = max(0, self.hp - amount)

    @property
    def starter_candidates(self) -> tuple[Player, ...]:
        return tuple(character for character in self._champion_catalog if champion_tier(character) == 1)

    @property
    def starter_selection(self) -> tuple[Player, ...]:
        return tuple(self._starter_selection)

    def begin_starter_selection(self, catalog: Iterable[Player]) -> bool:
        if self.scene != 0 or self.character:
            return False
        roster = {}
        for character in catalog:
            roster.setdefault(character.profile, character)
        if sum(champion_tier(character) == 1 for character in roster.values()) < STARTER_COUNT:
            return False
        self._champion_catalog = tuple(roster.values())
        self.scene = STARTER_SELECTION_SCENE
        return True

    def toggle_starter(self, character: Player) -> bool:
        if self.scene != STARTER_SELECTION_SCENE or not any(member is character for member in self.starter_candidates):
            return False
        for index, member in enumerate(self._starter_selection):
            if member is character:
                del self._starter_selection[index]
                return True
        if len(self._starter_selection) >= STARTER_COUNT:
            return False
        self._starter_selection.append(character)
        return True

    def confirm_starters(self) -> bool:
        if self.scene != STARTER_SELECTION_SCENE or len(self._starter_selection) != STARTER_COUNT:
            return False
        for character in self._starter_selection:
            character.champion_copies = 1
        self.character.extend(self._starter_selection)
        self._starter_selection.clear()
        self.scene = 1
        return True

    def cancel_starter_selection(self) -> bool:
        if self.scene != STARTER_SELECTION_SCENE:
            return False
        self._starter_selection.clear()
        self._champion_catalog = ()
        self.scene = 0
        return True

    def owns_champion(self, character: Player) -> bool:
        return any(member is character for member in self.character)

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
        if self.scene not in (1, OPERATION_PREVIEW_SCENE):
            return False
        self._formation_draft = self.formation_slots
        self._formation_return_scene = self.scene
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
        self.scene = self._formation_return_scene
        return True

    def set_formation_slot(self, index: int, character: Player | None) -> bool:
        if self.scene != FORMATION_SCENE or type(index) is not int or not 0 <= index < FORMATION_SIZE:
            return False
        if character is not None and not self.owns_champion(character):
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
        if self.expedition.offers or not self.expedition.visit(room, open_room=False):
            return
        self._formation_draft = None
        self.battle_room = room
        self.scene = 2
        self.expedition.begin_battle(now)
        self.hp, self.cost = self._starting_resources(self.expedition.light, notify=True)
        self._battle_defense_bonus = self.hp - (self._defense_capacity + self._canteen_defense)
        self._queued_battle_defense = 0
        self._queued_starting_cost = 0
        self._cost_updated_at = now
        for character in self.character:
            character.deployed = False
            character.direction = "down"
            character.mp = 0.0
            character._redeploy_ready_at = now
            character.reset_animation(now)
            character.apply_relics(self.item, upgraded=character.profile in self._honed_profiles,
                                   gold=self.money, now=now)
            character.hp = character.maxHp

    def _base_deployment_cost(self, character: Player) -> int:
        if self.has_relic(12) and character.is_melee:
            return max(1, character.cost - 2)
        return character.cost

    def _deployment_prices(self, character: Player) -> tuple[int, int]:
        base = self._base_deployment_cost(character)
        if self.scene != 2:
            return base, 0
        floor = min(1, base)
        before_crown = max(floor, self.expedition.price_before_crown(character, base))
        price = max(floor, before_crown - self.expedition.deployment_discount(character))
        return price, before_crown - price

    def deployment_cost(self, character: Player) -> int:
        return self._deployment_prices(character)[0]

    def can_deploy(self, character: Player, now: float | None = None) -> bool:
        return (
            self.scene == 2
            and any(member is character for member in self.battle_party)
            and character.hp > 0
            and not character.deployed
            and character.redeploy_remaining(now) <= 0
            and self.cost >= self.deployment_cost(character)
        )

    def deploy_character(self, character: Player, pos, now: float, *, direction: str = "down") -> bool:
        if direction not in ("up", "down", "left", "right") or not self.can_deploy(character, now):
            return False
        position = list(pos)
        if any(member.deployed and member.pos == position for member in self.character):
            return False
        price, crown_discount = self._deployment_prices(character)
        self.cost -= price
        character.pos = position
        character.direction = direction
        character.deployed = True
        character.reset_animation(now)
        self.expedition.on_deploy(character, self.character, crown_discount, now)
        return True

    def withdraw_character(self, character: Player, now: float) -> bool:
        if (self.scene != 2 or not any(member is character for member in self.character)
                or not character.deployed):
            return False
        character.update_mp(now)
        character.deployed = False
        character.direction = "down"
        character.reset_animation(now)
        character._redeploy_ready_at = now + self.expedition.withdraw_delay(character, self.character)
        self.gain_deployment_cost(self.expedition.withdraw_bonus(MAX_COST - self.cost))
        return True

    def update_battle(self, now: float):
        self.update_cost(now)
        self.expedition.update_battle(self.character, now)
        for character in self.character:
            character.update_mp(now)
            character.sync_animation_time(now)

    def update_cost(self, now: float):
        if self._cost_updated_at is None:
            return
        interval = costCount / (1.2 if self.has_relic(3) else 1.0)
        if self.expedition.has("loan"):
            interval *= 2
        gained = int((now - self._cost_updated_at) / interval)
        if gained > 0:
            self.gain_deployment_cost(gained)
            self._cost_updated_at += gained * interval

    def gain_deployment_cost(self, amount: int):
        self.cost = min(self.cost + amount, MAX_COST)

    @property
    def level(self) -> int:
        return bisect_right(SHOP_LEVEL_XP, self.xp)

    @property
    def xp_to_next_level(self) -> int:
        level = self.level
        return SHOP_LEVEL_XP[level] - self.xp if level < len(SHOP_LEVEL_XP) else 0

    def can_buy_shop_xp(self) -> bool:
        return (self.scene == RELIC_SCENE and self.money >= SHOP_XP_PRICE
                and self.xp_to_next_level > 0)

    def buy_shop_xp(self) -> bool:
        if not self.can_buy_shop_xp():
            return False
        self.money -= SHOP_XP_PRICE
        self.xp = min(SHOP_LEVEL_XP[-1], self.xp + SHOP_XP_AMOUNT)
        return True

    def can_acquire_champion(self, champion: Player, price: int) -> bool:
        if type(price) is not int or price < 0 or self.hope < price:
            return False
        if self.owns_champion(champion):
            return champion.star_level < 2
        return all(member.profile != champion.profile for member in self.character)

    def acquire_champion(self, champion: Player, price: int) -> bool:
        """Recruit a new ally or promote an owned ally using hope."""
        if not self.can_acquire_champion(champion, price):
            return False
        self.hope -= price
        if self.owns_champion(champion):
            champion.champion_copies = 2
            if self.has_relic(16):
                self._honed_profiles.add(champion.profile)
        else:
            champion.champion_copies = 1
            self.character.append(champion)
        return True

    def close_battle_rewards(self) -> None:
        if self.scene == BATTLE_REWARD_SCENE:
            self.scene = COIN_EXCHANGE_SCENE if self.expedition.offers else 1

    def confirm_coin_exchange(self, out_index: int, in_index: int) -> bool:
        if self.scene == COIN_EXCHANGE_SCENE and self.expedition.exchange(out_index, in_index):
            self.scene = 1
            return True
        return False

    def finish_battle(self, cleared: bool, *, boss: bool = False, elite: bool = False) -> bool:
        """Return whether this battle recorded a new room clear."""
        if self.battle_room is None:
            return False
        first_clear = cleared and self.battle_room not in self.pos
        self.last_coin_reward_notice = ""
        if first_clear:
            extra_gold, extra_xp, extra_hope = (3, 2, 2) if boss else (2, 1, 1) if elite else (0, 0, 0)
            gold, xp, hope = self._coin_rewards(
                CHAMPION_CLEAR_GOLD + extra_gold, CLEAR_XP + extra_xp, CLEAR_HOPE + extra_hope,
            )
            self.xp = min(SHOP_LEVEL_XP[-1], self.xp + xp)
            self.pos.append(self.battle_room)
            if self.expedition.region is not None:
                self.expedition.opened_rooms.add(self.battle_room)
            self.money += gold
            self.hope += hope
            self._canteen_defense = 2 if self.has_relic(24) and not boss else 0

        self.battle_room = None
        self._battle_defense_bonus = 0
        self._cost_updated_at = None
        self.scene = BATTLE_REWARD_SCENE if first_clear else 1
        if self.expedition.prepare_exchange() and not first_clear:
            self.scene = COIN_EXCHANGE_SCENE
        for character in self.character:
            character.deployed = False
            character.direction = "down"
            character.mp = 0.0
            character._redeploy_ready_at = 0.0
            character.reset_animation(0.0)
            character.hp = character.maxHp
        return first_clear

    def _coin_rewards(self, gold: int, xp: int, hope: int) -> tuple[int, int, int]:
        effects = []
        if self.expedition.has("tithe"):
            gold -= 2
            effects.append("도굴꾼의 몫 · 골드 -2")
        if self.expedition.has("smuggler"):
            gold -= 4
            light_before = self.expedition.light
            self.expedition.light = min(MAX_LIGHT, light_before + 2)
            effects.append(f"밀수 등잔 · 등불 +{self.expedition.light - light_before}")
        if self.expedition.has("oath"):
            xp = 0
            hope += 3
            effects.append("공허의 서약 · 희망 +3")
        if self.expedition.has("wager"):
            if self.expedition.defense_breached:
                gold = 0
                effects.append("도박꾼의 금니 · 골드 몰수")
            else:
                gold += 8
                effects.append("도박꾼의 금니 · 골드 +8")
        if len(effects) == 1:
            self.last_coin_reward_notice = effects[0]
        elif effects:
            self.last_coin_reward_notice = "동전 정산 · " + " · ".join(effect.split(" · ")[0] for effect in effects)
        return max(0, gold), xp, hope
