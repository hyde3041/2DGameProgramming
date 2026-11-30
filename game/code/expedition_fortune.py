"""Lantern fuel and the three coins carried through one expedition region."""

import random
from collections import deque
from dataclasses import dataclass
from math import ceil

from character import Player


MAX_LIGHT = 18
PURSE_SIZE = 10
DRAW_COUNT = 3


@dataclass(frozen=True)
class RegionCoin:
    id: str
    name: str
    description: str
    harmful: bool = False
    bargain: bool = False

    @property
    def symbol(self) -> str:
        return self.id


COIN_POOL = (
    RegionCoin("gear", "교대 톱니", "전투마다 처음으로 대원을 퇴각시키면 배치 자원 +4."),
    RegionCoin("fuse", "삼연 심지", "서로 다른 대원 3명을 배치하면 전장의 아군 전체 MP +8. 전투당 1회."),
    RegionCoin("leaf", "접목잎", "각 대원의 첫 배치 때 상하좌우 아군이 각자 최대 HP의 25% 회복."),
    RegionCoin("dew", "달이슬", "12초마다 전장에서 HP 비율이 가장 낮은 아군이 최대 HP의 20% 회복."),
    RegionCoin("crown", "교대 왕관", "직전 배치와 다른 유형(근접·원거리)의 대원은 배치 비용 -2. 최소 1."),
    RegionCoin("seal", "성문 봉인", "일반 적 돌파 시 배치 자원 5를 소모해 방어 피해 1을 막음. 전투당 1회."),
    RegionCoin("toll", "통행세", "전투 시작 시 배치 자원이 4 줄어듭니다.", harmful=True),
    RegionCoin("shackle", "납 족쇄", "퇴각시킨 대원의 재배치 대기 시간이 4초 늘어납니다.", harmful=True),
    RegionCoin("crack", "금 간 갑주", "전투마다 처음 배치한 대원이 최대 HP의 20%를 잃습니다. 최소 HP 1.", harmful=True),
    RegionCoin("tithe", "도굴꾼의 몫", "전투 방의 첫 클리어 보상에서 골드 2를 떼어 갑니다.", harmful=True),
    RegionCoin("laststand", "배수진", "시작 코스트 +15 / 시작 방어 1 고정", bargain=True),
    RegionCoin("loan", "고리대금", "시작 코스트 +12 / 자연 코스트 회복 속도 절반", bargain=True),
    RegionCoin("bloodbell", "피의 종", "대원별 첫 배치 MP +30 / 최대 HP 40% 지불(최소 1)", bargain=True),
    RegionCoin("hourglass", "역류 모래시계", "퇴각 기본 대기 절반 / 재배치 비용 +5", bargain=True),
    RegionCoin("twins", "쌍둥이 인장", "짝수 번째 배치 비용 -8 / 홀수 번째 배치 비용 +4", bargain=True),
    RegionCoin("smuggler", "밀수 등잔", "첫 승리 시 등불 +2 / 보상 골드 -4", bargain=True),
    RegionCoin("wager", "도박꾼의 금니", "거점 무피해 승리 시 골드 +8 / 거점 피격 시 보상 골드 0", bargain=True),
    RegionCoin("oath", "공허의 서약", "승리 보상 희망 +3 / 승리 경험치 0", bargain=True),
    RegionCoin("ballast", "잠수종", "시작 방어 +3 / 모든 배치 비용 +3", bargain=True),
    RegionCoin("chalice", "핏빛 성배", "12초마다 다친 대원 HP 40% 회복 / 각자 MP 12 지불", bargain=True),
    RegionCoin("martyr", "희생양", "첫 퇴각 시 남은 아군 MP +24 / 퇴각자 대기 +30초", bargain=True),
    RegionCoin("glassfang", "유리 송곳니", "첫 배치 대원 15초간 공속 2배 / 이후 배치 비용 +3", bargain=True),
)


def lantern_penalties(light: int) -> tuple[int, int]:
    """Defense points and starting deployment resources lost at this light."""
    if light <= 0:
        return 1, 6
    if light <= 2:
        return 0, 3
    return 0, 0


class ExpeditionFortune:
    def __init__(self):
        self.region: str | None = None
        self.purse: tuple[RegionCoin, ...] = ()
        self.coins: tuple[RegionCoin, ...] = ()
        self.offers: tuple[RegionCoin, ...] = ()
        self.light = MAX_LIGHT
        self.current_room = 0
        self.opened_rooms: set[int] = set()
        self._neighbors = ()
        self.begin_battle(0)

    def enter_region(self, region: str, *, carry: RegionCoin | None = None, neighbors=()) -> bool:
        if self.region == region:
            return False
        if carry is not None and carry not in COIN_POOL:
            raise ValueError("The carried coin must belong to the expedition catalog")
        purse = self._draw(COIN_POOL, PURSE_SIZE, carry)
        self.coins = self._draw(purse, DRAW_COUNT, carry)
        self.purse = purse
        self.offers = ()
        self.region = region
        self.light = MAX_LIGHT
        self.current_room = 0
        self.opened_rooms.clear()
        self._neighbors = neighbors
        self.begin_battle(0)
        return True

    @staticmethod
    def _draw(pool, count: int, carry: RegionCoin | None) -> tuple[RegionCoin, ...]:
        if carry is None:
            return tuple(random.sample(pool, count))
        others = [coin for coin in pool if coin != carry]
        result = random.sample(others, count - 1)
        result.insert(random.randrange(count), carry)
        return tuple(result)

    def prepare_exchange(self) -> tuple[RegionCoin, ...]:
        if self.purse and not self.offers:
            inactive = [coin for coin in self.purse if coin not in self.coins]
            self.offers = tuple(random.sample(inactive, DRAW_COUNT))
        return self.offers

    def exchange(self, out_index: int, in_index: int) -> bool:
        if (type(out_index) is not int or not 0 <= out_index < len(self.coins)
                or type(in_index) is not int or not 0 <= in_index < len(self.offers)):
            return False
        hand = list(self.coins)
        hand[out_index] = self.offers[in_index]
        self.coins = tuple(hand)
        self.offers = ()
        return True

    def has(self, symbol: str) -> bool:
        return any(coin.id == symbol for coin in self.coins)

    def travel_distance(self, room_number: int) -> int | None:
        if self.region is None or room_number == self.current_room:
            return 0
        if not self._neighbors:
            return 1
        frontier = deque([(self.current_room, 0)])
        seen = {self.current_room}
        while frontier:
            room, steps = frontier.popleft()
            for neighbor in self._neighbors[room]:
                if neighbor in seen:
                    continue
                # After retreat, leave the unfinished room by a previously opened road.
                if room not in self.opened_rooms and neighbor not in self.opened_rooms:
                    continue
                if neighbor == room_number:
                    return steps + 1
                if neighbor in self.opened_rooms:
                    seen.add(neighbor)
                    frontier.append((neighbor, steps + 1))
        return None

    def projected_light(self, room_number: int) -> int:
        return max(0, self.light - (self.travel_distance(room_number) or 0))

    def visit(self, room_number: int, *, open_room: bool = True) -> bool:
        if self.region is None:
            return True
        steps = self.travel_distance(room_number)
        if steps is None:
            return False
        self.light = max(0, self.light - steps)
        self.current_room = room_number
        if open_room:
            self.opened_rooms.add(room_number)
        return True

    def begin_battle(self, now: float) -> None:
        self.pending_notices: deque[tuple[str, str]] = deque()
        self._deployed_members: set[int] = set()
        self._deployment_count = 0
        self.defense_breached = False
        self._last_melee: bool | None = None
        self._spent: set[str] = set()
        self._next_heal_at = now + 12

    def deployment_discount(self, character: Player) -> int:
        if (self.has("crown") and self._last_melee is not None
                and self._last_melee != character.is_melee):
            return 2
        return 0

    def price_before_crown(self, character: Player, base: int) -> int:
        if self.has("ballast"):
            base += 3
        if self.has("hourglass") and id(character) in self._deployed_members:
            base += 5
        if self.has("glassfang") and self._deployment_count:
            base += 3
        if self.has("twins"):
            base += 4 if self._deployment_count % 2 == 0 else -8
        return base

    def on_deploy(self, character: Player, party: list[Player], discount_received: int, now: float) -> None:
        if not self.coins:
            return
        self._deployment_count += 1
        if self.has("glassfang") and self._deployment_count == 1:
            character.apply_skill_buff(now, 15, attack_speed_multiplier=2)
            self.pending_notices.append(("glassfang", "유리 송곳니 · 선봉 공속 2배"))
        if self.has("crown"):
            self._last_melee = character.is_melee
            if discount_received > 0:
                self.pending_notices.append(("crown", f"교대 왕관 · 배치 비용 -{discount_received}"))
        if id(character) in self._deployed_members:
            return
        if not self._deployed_members and self.has("crack"):
            lost = min(character.hp - 1, ceil(character.maxHp * .20))
            if lost > 0:
                character.hp -= lost
                self.pending_notices.append(("crack", f"금 간 갑주 · 첫 대원 HP -{lost}"))
        self._deployed_members.add(id(character))
        if self.has("bloodbell"):
            lost = min(character.hp - 1, ceil(character.maxHp * .40))
            before = character.mp
            character.hp -= lost
            character.mp = min(character.maxMp, character.mp + 30)
            self.pending_notices.append(("bloodbell", f"피의 종 · MP +{character.mp - before:g}, HP -{lost}"))
        if self.has("fuse") and len(self._deployed_members) == 3:
            charged = 0
            for ally in party:
                if ally.deployed and ally.hp > 0 and ally.mp < ally.maxMp:
                    ally.mp = min(ally.maxMp, ally.mp + 8)
                    charged += 1
            if charged:
                self.pending_notices.append(("fuse", f"삼연 심지 · 아군 {charged}명 MP 충전"))
        if self.has("leaf"):
            x, y = character.pos
            healed = 0
            for ally in party:
                if ally.deployed and abs(ally.pos[0] - x) + abs(ally.pos[1] - y) == 1:
                    healed += ally.restore_hp(ceil(ally.maxHp * .25))
            if healed:
                self.pending_notices.append(("leaf", f"접목잎 · 이웃 아군 HP +{healed}"))

    def withdraw_bonus(self, capacity: int) -> int:
        if self.has("gear") and "gear" not in self._spent:
            self._spent.add("gear")
            gained = min(4, max(0, capacity))
            if gained:
                self.pending_notices.append(("gear", f"교대 톱니 · 배치 자원 +{gained}"))
            return gained
        return 0

    def withdraw_delay(self, character: Player, party: list[Player]) -> float:
        delay = max(0., character.redeployDelay)
        if self.has("hourglass"):
            delay /= 2
        if self.has("shackle"):
            delay += 4
            self.pending_notices.append(("shackle", "납 족쇄 · 재배치 대기 +4초"))
        if self.has("martyr") and "martyr" not in self._spent:
            self._spent.add("martyr")
            delay += 30
            for ally in party:
                if ally.deployed and ally.hp > 0:
                    ally.mp = min(ally.maxMp, ally.mp + 24)
            self.pending_notices.append(("martyr", "희생양 · 남은 아군 MP 충전, 재배치 +30초"))
        return delay

    def use_seal(self, available_cost: int) -> bool:
        if self.has("seal") and "seal" not in self._spent and available_cost >= 5:
            self._spent.add("seal")
            self.pending_notices.append(("seal", "성문 봉인 · 방어 피해 1 차단"))
            return True
        return False

    def update_battle(self, party: list[Player], now: float) -> None:
        if now < self._next_heal_at:
            return
        first_tick = self._next_heal_at
        pulses = 1 + int((now - first_tick) // 12)
        self._next_heal_at += 12 * pulses
        dew, chalice = self.has("dew"), self.has("chalice")
        if not (dew or chalice):
            return
        dew_heal = chalice_heal = 0
        for pulse in range(pulses):
            wounded = [ally for ally in party
                       if ally.deployed and ally.can_receive_healing() and ally.hp < ally.maxHp]
            if not wounded:
                break
            if dew:
                target = min(wounded, key=lambda ally: ally.hp / ally.maxHp)
                dew_heal += target.restore_hp(ceil(target.maxHp * .20))
            if chalice:
                tick = first_tick + pulse * 12
                for ally in wounded:
                    if ally.hp >= ally.maxHp or (ally._mp_updated_at is not None and ally._mp_updated_at > tick):
                        continue
                    ally.update_mp(tick)
                    if ally.mp >= 12:
                        ally.mp -= 12
                        chalice_heal += ally.restore_hp(ceil(ally.maxHp * .40))
        if dew_heal:
            self.pending_notices.append(("dew", f"달이슬 · 아군 HP +{dew_heal}"))
        if chalice_heal:
            self.pending_notices.append(("chalice", f"핏빛 성배 · MP 지불, 아군 HP +{chalice_heal}"))
