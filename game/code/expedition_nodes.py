"""One-time expedition choices and their effects on the active run."""

from dataclasses import dataclass
from random import choice as pick_event

from expedition_fortune import MAX_LIGHT
from relics import RELICS, roll_relics
from user import SHOP_LEVEL_XP


@dataclass(frozen=True)
class ExpeditionChoice:
    title: str
    description: str
    gold: int = 0
    xp: int = 0
    defense: int = 0
    starting_cost: int = 0
    relic: bool = False
    light: int = 0
    hope: int = 0


@dataclass(frozen=True)
class ExpeditionNode:
    title: str
    description: str
    choices: tuple[ExpeditionChoice, ...]
    art_name: str
    art_panel: int = 0
    art_panels: int = 1
    resident: str | None = None


_CAMP = ExpeditionNode(
    "정비소", "다음 전투를 앞두고 한 가지 보급을 고릅니다.",
    (
        ExpeditionChoice("방어 보강", "다음 전투 방어 포인트 +1", defense=1),
        ExpeditionChoice("배치 물자 챙기기", "다음 전투 시작 코스트 +5", starting_cost=5),
    ),
    "forge-smith", resident="대장장이 브리카",
)
_MINER = "광부 돌메"
_FERRYKEEPER = "뱃사공 물비"
_FENCING_INSTRUCTOR = "가면 교관 베리에"

REGIONAL_EVENTS = {
    "cave": (
        ExpeditionNode("폐광의 잠긴 상자", "버려진 굴착 장비 밑에서 잠긴 보관함을 찾았습니다.", (
            ExpeditionChoice("잠금 해제", "골드 3 소모 · 미보유 유물 1개", gold=-3, relic=True),
            ExpeditionChoice("고철 회수", "골드 +1", gold=1),
        ), "expedition-events", 0, 3, resident=_MINER),
        ExpeditionNode("마지막 심지", "길을 잃은 광부가 꺼져 가는 등을 내밉니다. 허리춤에는 봉인된 기름병이 하나 남았습니다.", (
            ExpeditionChoice("우리 등불에서 불을 나눈다", "등불 -2 · 희망 +3", light=-2, hope=3),
            ExpeditionChoice("예비 기름병을 산다", "골드 -2 · 등불 최대 +4", gold=-2, light=4),
            ExpeditionChoice("출구까지 노랫소리로 이끈다", "희망 +1", hope=1),
        ), "events-cave", 0, 2, resident=_MINER),
        ExpeditionNode("끊어진 선로", "푸른 광석을 실은 광차가 갈림길에 걸렸습니다. 짐칸 아래 금속 상자가 매달려 있습니다.", (
            ExpeditionChoice("방패를 받치고 상자를 꺼낸다", "다음 전투 방어 포인트 -1 · 미보유 유물 1개", defense=-1, relic=True),
            ExpeditionChoice("브레이크를 풀고 광맥까지 간다", "등불 -2 · 골드 +5", light=-2, gold=5),
            ExpeditionChoice("제동 쐐기를 보급품으로 챙긴다", "다음 전투 시작 코스트 +3", starting_cost=3),
        ), "events-cave", 1, 2),
    ),
    "forest": (
        ExpeditionNode("가시덤불의 금맥", "가시덤불 안쪽에 금화가 걸려 있습니다.", (
            ExpeditionChoice("덤불 속 수색", "다음 전투 방어 포인트 -1 · 골드 +4", gold=4, defense=-1),
            ExpeditionChoice("가장자리 수색", "골드 +1", gold=1),
        ), "expedition-events", 1, 3, resident=_FERRYKEEPER),
        ExpeditionNode("밤안개 나루", "뱃사공이 종이등을 들어 올립니다. 뱃삯으로는 동전보다 여행 이야기를 좋아한다고 합니다.", (
            ExpeditionChoice("소중한 기억 하나를 들려준다", "희망 -1 · 등불 최대 +4", hope=-1, light=4),
            ExpeditionChoice("갑판을 보강하고 보급선을 빌린다", "다음 전투 방어 포인트 -1 · 시작 코스트 +9", defense=-1, starting_cost=9),
            ExpeditionChoice("나루에 밀려온 짐을 건진다", "골드 +2", gold=2),
        ), "events-forest", 0, 2, resident=_FERRYKEEPER),
        ExpeditionNode("은방울을 단 사슴", "흰 사슴의 뿔에 은방울이 엉켜 있습니다. 방울이 울릴 때마다 숲속의 길이 바뀝니다.", (
            ExpeditionChoice("소원 하나를 걸고 은방울을 받는다", "희망 -2 · 미보유 유물 1개", hope=-2, relic=True),
            ExpeditionChoice("약초를 사서 상처를 돌본다", "골드 -2 · 다음 전투 방어 포인트 +2", gold=-2, defense=2),
            ExpeditionChoice("얽힌 가지를 풀어 놓아준다", "희망 +1", hope=1),
        ), "events-forest", 1, 2, resident="흰 사슴 이슬뿔"),
    ),
    "castle": (
        ExpeditionNode("왕실의 전술 기록", "봉인된 전술 기록과 의식에 쓰던 금화를 찾았습니다.", (
            ExpeditionChoice("봉인 해독", "골드 3 소모 · 경험치 최대 +4", gold=-3, xp=4),
            ExpeditionChoice("금화 회수", "골드 +2", gold=2),
        ), "expedition-events", 2, 3, resident=_FENCING_INSTRUCTOR),
        ExpeditionNode("가면 교관의 마지막 수업", "빈 무도회장에서 교관이 연습검을 내밉니다. 바닥에는 한 사람 몫의 발자국만 남아 있습니다.", (
            ExpeditionChoice("불이 잦아들 때까지 대련한다", "등불 -2 · 경험치 최대 +4", light=-2, xp=4),
            ExpeditionChoice("수업료를 내고 선제 전술을 익힌다", "골드 -2 · 다음 전투 시작 코스트 +7", gold=-2, starting_cost=7),
            ExpeditionChoice("검례로 답하고 길을 떠난다", "희망 +1", hope=1),
        ), "events-castle", 0, 2, resident=_FENCING_INSTRUCTOR),
        ExpeditionNode("돌아온 전령", "열린 새장에 까마귀 한 마리가 앉아 있습니다. 빈 전서통을 내밀고 답장을 기다립니다.", (
            ExpeditionChoice("고향에 편지와 여비를 보낸다", "골드 -2 · 희망 +3", gold=-2, hope=3),
            ExpeditionChoice("남은 인맥으로 보급을 요청한다", "희망 -1 · 다음 전투 시작 코스트 +8", hope=-1, starting_cost=8),
            ExpeditionChoice("주인 없는 황동 전서통을 판다", "골드 +2", gold=2),
        ), "events-castle", 1, 2, resident="전령 까마귀 봉랍"),
    ),
}


def expedition_node(kind: str, region: str) -> ExpeditionNode:
    if kind == "camp":
        return _CAMP
    if kind == "event":
        return pick_event(REGIONAL_EVENTS[region])
    raise ValueError(f"Unknown expedition node kind {kind!r}")


def choice_unavailable(user, choice: ExpeditionChoice, *, room_number: int | None = None) -> str | None:
    light = user.expedition.light
    if room_number is not None:
        if room_number in user.expedition.opened_rooms:
            return "이미 둘러본 방입니다"
        distance = user.expedition.travel_distance(room_number)
        if distance is None:
            return "지금은 갈 수 없는 방입니다"
        light = max(0, light - distance)
    if choice.gold < 0 and user.money < -choice.gold:
        return "골드가 부족합니다"
    if choice.hope < 0 and user.hope < -choice.hope:
        return "희망이 부족합니다"
    if choice.light < 0 and light < -choice.light:
        return "등불이 부족합니다"
    if choice.light > 0 and light == MAX_LIGHT:
        return "등불이 가득 찼습니다"
    if choice.relic and not user.available_relics():
        return "새로 얻을 유물이 없습니다"
    if choice.xp and user.xp_to_next_level <= 0:
        return "이미 최고 레벨입니다"
    if choice.defense:
        if choice.defense > 0 and user.expedition.has("laststand"):
            return "배수진으로 방어 포인트가 1에 고정됩니다"
        defense = user.next_battle_defense if room_number is None else user.expedition_resources(room_number)[0]
        if defense + choice.defense < 1:
            return "다음 전투 방어 포인트를 1 이상 남겨야 합니다"
    return None


def apply_expedition_choice(user, choice: ExpeditionChoice, *, room_number: int | None = None) -> str | None:
    """Claim a reachable stop once; pay its travel cost before applying the encounter's fuel change."""
    if choice_unavailable(user, choice, room_number=room_number) is not None:
        return None

    result = []
    if choice.relic:
        offers = roll_relics(user.available_relics(), count=1)
        if not offers or not user.award_relic(offers[0]):
            return None
        result.append(f"{RELICS[offers[0]].name} 획득")
    if room_number is not None:
        user.expedition.visit(room_number)
    if choice.gold:
        user.money += choice.gold
        result.append(f"골드 {choice.gold:+d}")
    if choice.hope:
        user.hope += choice.hope
        result.append(f"희망 {choice.hope:+d}")
    if choice.light:
        change = min(choice.light, MAX_LIGHT - user.expedition.light)
        user.expedition.light += change
        result.append(f"등불 {change:+d}")
    if choice.xp:
        gained = min(choice.xp, SHOP_LEVEL_XP[-1] - user.xp)
        user.xp += gained
        result.append(f"경험치 +{gained}")
    if choice.defense or choice.starting_cost:
        user.queue_next_battle_bonus(defense=choice.defense, starting_cost=choice.starting_cost)
        if choice.defense:
            result.append(f"다음 전투 방어 포인트 {choice.defense:+d}")
        if choice.starting_cost:
            result.append(f"다음 전투 시작 코스트 +{choice.starting_cost}")
    return " · ".join(result)
