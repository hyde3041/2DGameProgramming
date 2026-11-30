"""Timed medic treatments, wards, and Reed's life-ember chain."""

from dataclasses import dataclass, field
from math import dist

from character import Player
from character_skills import CharacterSkill, MEDIC_RELEASE
from monster import Monster


MULTI_HEALERS = {"38-perfumer", "39-ptilopsis", "43-nightingale"}


@dataclass
class _Ember:
    target: Monster
    burns_at: float | None
    ends_at: float


@dataclass
class _Treatment:
    caster: Player
    skill: CharacterSkill
    started: float
    next_tick: float
    remaining: int
    partner: Player | None = None
    embers: dict[int, _Ember] = field(default_factory=dict)

    @property
    def ends_at(self):
        return self.started + self.skill.duration


class MedicCombat:
    def __init__(self, hit, effect, area, motion):
        self.hit, self.effect, self.area, self.motion = hit, effect, area, motion
        self.active: dict[int, _Treatment] = {}

    def clear(self):
        for treatment in tuple(self.active.values()):
            self.forget(treatment.caster)

    def forget(self, ally):
        for key, treatment in tuple(self.active.items()):
            if treatment.caster is ally or treatment.partner is ally:
                self._end(treatment)
                self.active.pop(key)

    @staticmethod
    def _end(treatment):
        treatment.caster._medic_ward = None
        treatment.caster._guard_attack_range = None
        if treatment.partner is not None:
            treatment.partner._plasma_sources.pop(id(treatment.caster), None)

    def channeling(self, caster, now):
        current = self.active.get(id(caster))
        return current is not None and current.skill.effect != "unstable-plasma" and now < current.ends_at

    def cast(self, caster, skill, allies, now):
        old = self.active.get(id(caster))
        if old is not None and now < old.ends_at:
            return False
        partner = None
        if skill.effect == "unstable-plasma":
            cells = caster.attack_cells()
            partner = max((ally for ally in allies.values() if ally is not caster and tuple(ally.pos) in cells),
                          key=lambda ally: ally.attack_power, default=None)
            if partner is None:
                return False
        if old is not None:
            self._end(old)
        current = _Treatment(caster, skill, now, now + MEDIC_RELEASE, skill.hit_count, partner)
        if old is not None and skill.effect == "life-ember":
            current.embers = old.embers
        self.active[id(caster)] = current
        if partner is not None:
            partner._plasma_sources[id(caster)] = (caster, now, current.ends_at, skill.damage_bonus)
            self.effect(caster, partner, "medic-plasma", now, skill_slot=2, link_source=True)
            current.next_tick = now + 1
        if skill.effect in ("enkephalin", "sanctuary-lantern"):
            offsets = caster.attack_cells(pos=(0, 0), direction="down", base=True)
            front = min(y for x, y in offsets)
            caster._guard_attack_range = tuple(offsets | {(x, front - 1) for x, y in offsets if y == front})
        if skill.damage_reduction:
            kind = "arts" if skill.effect == "sanctuary-lantern" else "physical"
            caster._medic_ward = (kind, skill.damage_reduction, now, current.ends_at)
        if skill.effect != "unstable-plasma":
            self.area(caster, skill.id, now, cells=frozenset(caster.attack_cells()), duration=skill.duration,
                      sustained=True)
        return True

    def update(self, allies, monsters, now):
        for key, current in tuple(self.active.items()):
            if key not in allies or (current.partner is not None and id(current.partner) not in allies):
                self.forget(current.caster)
                continue
            skill = current.skill
            while current.remaining and current.next_tick <= now + 1e-9:
                at = current.next_tick
                if skill.effect == "life-ember":
                    self._advance_embers(current, allies, monsters, at)
                self._pulse(current, allies, monsters, at)
                current.remaining -= 1
                current.next_tick += .6 if skill.effect == "enkephalin" else 1
            if current.embers:
                self._advance_embers(current, allies, monsters, now)
            if now >= current.ends_at and not current.embers:
                self._end(current)
                self.active.pop(key, None)

    def _heal(self, caster, ally, amount, now, kind="medic-heal", *, direct=True, origin=None, slot=2):
        if ally.deployed and ally.restore_hp(amount, source=caster, direct=direct):
            self.effect(caster, ally, kind, now, skill_slot=slot, link_source=True, source_pos=origin)

    def _pulse(self, current, allies, monsters, now):
        caster, skill = current.caster, current.skill
        index = skill.hit_count - current.remaining
        self.motion(caster, now, index)
        if skill.effect == "unstable-plasma":
            for member in (caster, current.partner):
                member.hp = max(1, member.hp - max(1, round(member.maxHp * skill.hp_cost / 100)))
            return
        if skill.effect == "life-ember":
            targets = sorted(caster.targets_in_range(monsters), key=lambda unit: dist(caster.pos, unit.pos))
            for target in targets[:skill.target_limit]:
                if target.hp > 0 and not target.is_half_health_invulnerable(now):
                    self._mark(current, target, now)
                    self._fire_hit(current, target, now)
                    self._burst_deaths(current, allies, monsters, now)
            return
        if skill.effect == "lavender-fragrance":
            for ally in allies.values():
                self._heal(caster, ally, 3, now, direct=False)
        candidates = caster.wounded_allies_in_range(allies.values())
        if skill.effect == "undying-beacon":
            cells = caster.attack_cells()
            candidates = [ally for ally in allies.values() if tuple(ally.pos) in cells and
                          (ally.has_attack_slow(now) or (ally.hp < ally.maxHp and ally.can_receive_healing(source=caster)))]
            candidates.sort(key=lambda unit: (not unit.has_attack_slow(now), unit.hp / unit.maxHp))
        else:
            candidates.sort(key=lambda unit: unit.hp / unit.maxHp)
        amount = round(skill.heal * (1 + caster.plasma_bonus(now) / 100))
        for ally in candidates[:skill.target_limit]:
            if skill.effect == "undying-beacon" and ally.cleanse_attack_slow(now):
                self.effect(caster, ally, "medic-cleanse", now, skill_slot=2, link_source=True)
            self._heal(caster, ally, amount, now)

    @staticmethod
    def _mark(current, target, now):
        previous = current.embers.get(id(target))
        if previous is None:
            current.embers[id(target)] = _Ember(target, now + 1, now + 2)
        else:
            previous.ends_at = now + 2
            if previous.burns_at is None:
                previous.burns_at = now + 1

    def _fire_hit(self, current, target, now, *, origin=None, burning=False):
        caster, skill = current.caster, current.skill
        scale = skill.damage_scale if origin is None else 1
        damage = max(1, round(caster.attack_power * scale * (1 + caster.skill_damage_bonus(now) / 100)))
        kind = "life-burst" if origin is not None else "life-flame"
        if burning:
            kind = "life-burn"
        self.hit(target, damage, caster.profile, caster.direction, now, skill_slot=2, skill_damage=True,
                 kind=kind, source=caster, source_monster=origin,
                 source_pos=caster.pos if origin is None else origin.pos)

    def _advance_embers(self, current, allies, monsters, now):
        self._burst_deaths(current, allies, monsters, now)
        for key, ember in tuple(current.embers.items()):
            if key not in current.embers:
                continue
            if ember.target.reachedGoal:
                current.embers.pop(key, None)
            elif ember.burns_at is not None and ember.burns_at <= now + 1e-9 and ember.target.hp > 0:
                at = ember.burns_at
                ember.burns_at = None
                self._fire_hit(current, ember.target, at, burning=True)
                self._burst_deaths(current, allies, monsters, at)
            if current.embers.get(key) is ember and now > ember.ends_at + 1e-9:
                current.embers.pop(key)
        self._burst_deaths(current, allies, monsters, now)

    def spread_deaths(self, allies, monsters, now):
        for current in self.active.values():
            if current.embers:
                self._burst_deaths(current, allies, monsters, now)

    def _burst_deaths(self, current, allies, monsters, now):
        caster, skill = current.caster, current.skill
        dead = [mark.target for mark in current.embers.values() if mark.target.hp <= 0]
        while dead:
            origin = dead.pop()
            mark = current.embers.pop(id(origin), None)
            if mark is None or origin.reachedGoal or now > mark.ends_at + 1e-9:
                continue
            self.area(caster, "life-ember", now, center=tuple(origin.pos), radius=skill.radius)
            for member in allies.values():
                if dist(member.pos, origin.pos) <= skill.radius:
                    self._heal(caster, member, skill.heal, now, kind="ember-heal", origin=tuple(origin.pos))
            for target in monsters:
                if (target.hp > 0 and not target.reachedGoal and dist(target.pos, origin.pos) <= skill.radius
                        and not target.is_half_health_invulnerable(now)):
                    self._mark(current, target, now)
                    self._fire_hit(current, target, now, origin=origin)
                    if target.hp <= 0:
                        dead.append(target)

    def offensive_heal(self, caster, allies, damage, now, slot):
        if damage <= 0 or caster is None or id(caster) not in allies or not caster.deployed or caster.hp <= 0:
            return
        wounded = caster.wounded_allies_in_range(allies.values())
        if wounded:
            target = min(wounded, key=lambda ally: ally.hp / ally.maxHp)
            self._heal(caster, target, max(1, damage // 2), now, "ember-heal", slot=slot)
