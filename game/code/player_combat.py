from dataclasses import dataclass, field
from math import dist, floor, hypot
from typing import TYPE_CHECKING

from character import ATTACK_HIT_FRAMES as ATTACK_HIT_FRAMES
from character import Player
from character_skills import CharacterSkill, character_skill
from guard_combat import FORM_COUNT, GUARD_EFFECTS, SLASH_INTERVAL, GuardCombat
from skill_motion import SHIELD_BASH_RELEASE, THUNDER_IMPACT_SECONDS, skill_cast_duration, skill_motion_style
from synergy import (
    PASSIVE_THRESHOLD,
    SKILL_THRESHOLD,
    SUPPORT_HP_PER_SECOND,
    SUPPORT_SKILL_HP,
    SUPPORT_SKILL_MP,
    SYNERGIES,
    champion_synergies,
    synergy_counts,
)

if TYPE_CHECKING:
    from monster import Monster


# Profiles in this table launch single-target projectiles. Speed is in tiles/second.
PROJECTILE_SPEEDS = {
    "2-archer": 9.0,
    "3-crossbowman": 12.0,
    "4-cleric": 6.0,
    "5-herbalist": 5.0,
    "6-frost-mage": 7.0,
    "10-arcane-mage": 6.0,
}

HIT_EFFECT_DURATION = 0.26
SKILL_EFFECT_DURATION = 0.62
SKILL_CAST_DURATION = 0.46
SKILL_IMPACT_AREA_DURATION = 0.36
DEFENDER_STANCES = {"bastion-stance", "stone-shell", "thunder-reprisal", "rune-ward"}
DEFENDER_EFFECTS = DEFENDER_STANCES | {"field-aid", "ember-burst", "gravity-pull"}


@dataclass
class Projectile:
    profile: str
    pos: tuple[float, float]
    heading: tuple[float, float]
    target: "Monster"
    source_pos: tuple[float, float]
    damage: int
    direction: str
    speed: float
    kind: str = "hit"
    launched_at: float | None = None
    skill_slot: int | None = None

    def advance(self, elapsed: float) -> bool:
        """Move toward the locked target and report whether the shot arrived."""
        dx = self.target.pos[0] - self.pos[0]
        dy = self.target.pos[1] - self.pos[1]
        distance = hypot(dx, dy)
        if distance:
            self.heading = (dx / distance, dy / distance)
        step = self.speed * elapsed
        if distance <= step:
            self.pos = tuple(self.target.pos)
            return True
        x, y = self.pos
        vx, vy = self.heading
        self.pos = (x + vx * step, y + vy * step)
        return False


@dataclass(frozen=True)
class HitEffect:
    profile: str
    pos: tuple[float, float]
    started_at: float
    duration: float
    direction: str
    kind: str = "hit"
    skill_slot: int | None = None
    on_player: bool = False
    visual_delay: float = 0.0
    follow_up: bool = False
    target: "Monster | None" = field(default=None, compare=False, repr=False)
    damage: int = field(default=0, compare=False)
    source_pos: tuple[int, int] | None = field(default=None, compare=False)
    armor_hits_left: int | None = field(default=None, compare=False)


@dataclass(frozen=True)
class SkillImpactArea:
    skill_id: str
    started_at: float
    duration: float
    cells: frozenset[tuple[int, int]] = frozenset()
    center: tuple[float, float] | None = None
    radius: float = 0.0
    direction: str = "down"


@dataclass(frozen=True)
class SkillAura:
    profile: str
    pos: tuple[int, int]
    kinds: tuple[str, ...]
    first_skill_kinds: tuple[str, ...] = ()
    radius: float = 0.0
    stacks: int = 0
    windup: float = 0.0


@dataclass(frozen=True)
class SkillMotionCue:
    skill_id: str
    mode: str
    progress: float
    alternate: bool = False
    release_phase: float | None = None


@dataclass
class _SkillPlayback:
    skill: CharacterSkill
    started_at: float
    reaction_at: float | None = None
    strike_index: int = 0
    double_cast: bool = False


@dataclass
class Regeneration:
    caster: "Player"
    ally: "Player"
    heal: int
    next_tick: float
    ends_at: float
    skill_slot: int


class PlayerCombat:
    """Resolve player hits and projectile travel on the same clock as the sprites."""

    def __init__(self, *, cave_patterns=None, boss_phases=None, forest_patterns=None):
        self._cave_patterns = cave_patterns
        self._boss_phases = boss_phases
        self._forest_patterns = forest_patterns
        self.projectiles: list[Projectile] = []
        self.effects: list[HitEffect] = []
        self.impact_areas: list[SkillImpactArea] = []
        self.synergy_skills_used: set[str] = set()
        self._regeneration: dict[int, Regeneration] = {}
        self._support_credit: dict[int, float] = {}
        self._last_time: float | None = None
        self._hit_cycles: dict[int, int] = {}
        self._skill_playback: dict[int, _SkillPlayback] = {}
        self._guards = GuardCombat(self._hit, self._show_skill_effect, self._show_combo_slash,
                                  self._show_impact_area)

    def clear(self):
        self.projectiles.clear()
        self.effects.clear()
        self.impact_areas.clear()
        self.synergy_skills_used.clear()
        self._regeneration.clear()
        self._support_credit.clear()
        self._hit_cycles.clear()
        self._skill_playback.clear()
        self._guards.clear()
        self._last_time = None
        if self._cave_patterns is not None:
            self._cave_patterns.clear()
        if self._boss_phases is not None:
            self._boss_phases.clear()
        if self._forest_patterns is not None:
            self._forest_patterns.clear()

    def forget_character_skills(self, character):
        """Remove active skills associated with a retreat."""
        character.clear_defender_stance()
        self._guards.forget(character)
        self._skill_playback.pop(id(character), None)
        self._regeneration = {identity: remedy for identity, remedy in self._regeneration.items()
                              if remedy.caster is not character and remedy.ally is not character}

    def _show_combo_slash(self, character, now: float, strike_index: int) -> None:
        playback = self._skill_playback.get(id(character))
        if playback is not None and playback.skill.effect == "white-storm":
            playback.reaction_at = now
            playback.strike_index = strike_index

    def skill_motion(self, character: Player, now: float) -> SkillMotionCue | None:
        """Select a presentation pose without changing the attack clock or unit position."""
        playback = self._skill_playback.get(id(character))
        if playback is None or not character.deployed or character.hp <= 0 or now < playback.started_at:
            return None

        skill = playback.skill
        elapsed = now - playback.started_at
        if playback.reaction_at is not None:
            combo = skill.effect == "white-storm"
            duration = SLASH_INTERVAL if combo else 0.42
            if combo and playback.strike_index == skill.hit_count - 1:
                duration += 0.06  # Let the finishing cut follow through after the final hit.
            progress = (now - playback.reaction_at) / duration
            if 0 <= progress < 1:
                return SkillMotionCue(skill.id, "attack", progress, bool(playback.strike_index % 2), 0.12)

        # White Storm is driven by its resolved slashes, including when a target dies early.
        if skill.effect == "white-storm":
            return None

        style = skill_motion_style(skill.id)
        duration = skill_cast_duration(style)
        if elapsed < duration:
            return SkillMotionCue(skill.id, "cast", elapsed / duration, playback.double_cast)

        guard = self._guards.aura(character, now)
        guard_active = guard is not None and guard[0] == skill.effect
        if skill.effect == "thunder-forms":
            guard_active = guard_active and guard[2] >= FORM_COUNT
        enhanced = guard_active or (skill.effect == "buff" and elapsed < skill.duration)
        if character.state == "attack":
            if enhanced:
                cycles = character.attack_cycles(now)
                return SkillMotionCue(skill.id, "attack", cycles % 1, bool(int(cycles) % 2))
            return None

        defender = character.defender_aura(now)
        if enhanced or (defender is not None and defender[0] == skill.effect):
            return SkillMotionCue(skill.id, "stance", (elapsed % 1.2) / 1.2)
        return None

    def skill_auras(self, characters, now: float) -> list[SkillAura]:
        """Derive display markers from the same buffs and recovery that affect combat."""
        allies = {id(ally): ally for ally in characters if ally.deployed and ally.hp > 0}
        auras = []
        for identity, ally in allies.items():
            kinds = ally.skill_buff_kinds(now)
            remedy = self._regeneration.get(identity)
            if (remedy is not None and id(remedy.caster) in allies and now < remedy.ends_at
                    and ally.can_receive_healing(source=remedy.caster)):
                kinds += ("regen",)
            radius, stacks = 0.0, 0
            stance = ally.defender_aura(now) or self._guards.aura(ally, now)
            if stance is not None:
                kind, radius, stacks = stance
                kinds += (kind,)
            if kinds:
                first_skill_kinds = ally.skill_buff_kinds(now, first_skill_only=True)
                windup = 0.0
                if "dawn-cleave" in kinds and ally.state == "attack":
                    phase = ally.attack_cycles(now) % 1
                    if phase < ally.attack_hit_phase:
                        windup = max(0.0, 2 * phase / ally.attack_hit_phase - 1)
                auras.append(SkillAura(ally.profile, tuple(ally.pos), kinds, first_skill_kinds, radius, stacks, windup))
        return auras

    def use_character_skill(self, character, slot: int, allies, monsters, now: float, *, ground_cells=None) -> bool:
        skill = character_skill(character.profile, slot)
        if (skill is None or not character.deployed or character.hp <= 0
                or not character.is_skill_unlocked(slot) or character.mp < skill.mp_cost):
            return False
        roster = {id(ally): ally for ally in allies if ally.deployed and ally.hp > 0}
        for ally in roster.values():
            ally.expire_defender_stance(now)
        forms = self._guards.aura(character, now) if skill.effect == "thunder-forms" else None
        if (id(character) not in roster
                or not self._resolve_skill(character, skill, roster, monsters, now, slot=slot,
                                           ground_cells=ground_cells)):
            return False
        character.mp -= skill.mp_cost
        if slot == 2 and skill_motion_style(skill.id) is not None:
            first_slash = now if skill.effect == "white-storm" else None
            self._skill_playback[id(character)] = _SkillPlayback(
                skill, now, reaction_at=first_slash, double_cast=forms is not None and forms[2] >= FORM_COUNT,
            )
        if skill.effect != "buff":
            self._show_skill_effect(character, character, "cast", now, duration=SKILL_CAST_DURATION,
                                    skill_slot=slot)
        if self._last_time is None:
            self._last_time = now
        return True

    def _resolve_skill(self, character, skill, roster, monsters, now, *, slot: int, ground_cells=None):
        if skill.effect == "buff":
            applied = character.apply_skill_buff(
                now, skill.duration, damage_bonus=skill.damage_bonus,
                attack_speed_multiplier=skill.speed_multiplier, damage_reduction=skill.damage_reduction,
                first_skill=slot == 1,
            )
            if applied:
                self._show_skill_effect(character, character, "buff", now, skill_slot=slot)
            return applied

        if skill.effect in DEFENDER_EFFECTS:
            return self._resolve_defender_skill(character, skill, roster, monsters, now, ground_cells, slot=slot)
        if skill.effect in GUARD_EFFECTS:
            return self._guards.cast(character, skill, tuple(monsters), now, ground_cells)

        if skill.effect in ("heal", "regen"):
            cells = character.attack_cells()
            wounded = [ally for ally in roster.values()
                       if ally.hp < ally.maxHp and tuple(ally.pos) in cells
                       and ally.can_receive_healing(source=character)]
            if not wounded:
                return False
            wounded.sort(key=lambda ally: ally.hp / ally.maxHp)
            for ally in wounded[:skill.target_limit]:
                if skill.effect == "regen":
                    current = self._regeneration.get(id(ally))
                    first_tick = min(now + 1, current.next_tick) if current and now <= current.ends_at else now + 1
                    self._regeneration[id(ally)] = Regeneration(character, ally, skill.heal, first_tick,
                                                                now + skill.duration, slot)
                else:
                    ally.restore_hp(skill.heal, source=character)
                self._show_skill_effect(character, ally, "heal", now, skill_slot=slot, link_source=True)
            return True

        active = {id(monster): monster for monster in monsters if monster.hp > 0 and not monster.reachedGoal}
        targets = ([monster for monster in active.values()
                    if monster.blockedBy is character and character.can_target_altitude(monster)]
                   if skill.effect == "bash" else character.targets_in_range(active.values()))
        x, y = character.pos
        targets.sort(key=lambda target: (target.pos[0] - x)**2 + (target.pos[1] - y)**2)
        targets = targets[:skill.target_limit]
        if not targets:
            return False

        attack_power = max(0, character.damage) * (1 + character.skill_damage_bonus(now) / 100)
        damage = floor(attack_power * skill.damage_scale + 0.5)
        if skill.effect == "shot":
            if damage <= 0:
                return False
            for target in targets:
                self._launch_to(character, target, PROJECTILE_SPEEDS[character.profile], damage,
                                kind="skill", launched_at=now, skill_slot=slot)
            return True

        applied = False
        visual_delay = SHIELD_BASH_RELEASE * skill_cast_duration(skill.id) if skill.id == "shield-bash" else 0.0
        for target in targets:
            kind = "skill"
            status_applied = False
            if skill.effect == "slow":
                status_applied = target.apply_slow(now, skill.duration, skill.speed_multiplier)
                kind = "slow"
            elif skill.effect in ("stun", "bash") and (target.hp > damage or target.hit_armor > 0):
                status_applied = target.apply_stun(now, skill.duration)
                if status_applied:
                    kind = "stun"
            if damage > 0:
                self._hit(target, damage, character.profile, character.direction, now, kind=kind, skill_slot=slot,
                          visual_delay=visual_delay, source_pos=character.pos)
            elif status_applied:
                self._show_skill_effect(character, target, kind, now, skill_slot=slot,
                                        visual_delay=visual_delay, link_source=True)
            applied = applied or damage > 0 or status_applied
        return applied

    def _resolve_defender_skill(self, character, skill, roster, monsters, now, ground_cells, *, slot):
        effect = skill.effect
        if effect in DEFENDER_STANCES:
            if not character.apply_defender_stance(skill, now):
                return False
            self._show_skill_effect(character, character, effect, now, skill_slot=slot)
            return True

        if effect == "field-aid":
            healed = False
            for ally in roster.values():
                if dist(character.pos, ally.pos) <= skill.radius and ally.restore_hp(skill.heal, source=character):
                    self._show_skill_effect(character, ally, effect, now, skill_slot=slot, link_source=True)
                    healed = True
            return healed

        nearby = {id(enemy): enemy for enemy in monsters
                  if enemy.hp > 0 and not enemy.reachedGoal and character.can_target_altitude(enemy)
                  and dist(character.pos, enemy.pos) <= skill.radius}
        if effect == "gravity-pull":
            moved = [enemy.pull_toward(character.pos, now, distance=skill.displacement, ground_cells=ground_cells)
                     for enemy in nearby.values()]
            if not any(moved):
                return False
        else:  # Ember burst
            if not nearby or character.hp <= skill.hp_cost:
                return False
            character.hp -= skill.hp_cost
            for enemy in nearby.values():
                self._hit(enemy, skill.damage, character.profile, character.direction, now, kind="skill",
                          skill_slot=slot, source_pos=character.pos)
            self._show_impact_area(character, skill.id, now, center=tuple(character.pos), radius=skill.radius)
        self._show_skill_effect(character, character, effect, now, skill_slot=slot)
        return True

    def _update_regeneration(self, allies, now: float):
        active = {}
        for identity, remedy in self._regeneration.items():
            if (identity not in allies or id(remedy.caster) not in allies
                    or not remedy.ally.can_receive_healing(source=remedy.caster)):
                continue
            due = floor(min(now, remedy.ends_at) - remedy.next_tick + 1e-9) + 1
            if due > 0:
                remedy.next_tick += due
                if remedy.ally.restore_hp(due * remedy.heal, source=remedy.caster):
                    self._show_skill_effect(remedy.caster, remedy.ally, "heal", now, skill_slot=remedy.skill_slot)
            if now < remedy.ends_at:
                active[identity] = remedy
        self._regeneration = active

    def use_synergy_skill(self, key: str, characters, monsters, now: float) -> bool:
        """Spend a job's battle skill only if it affects at least one target."""
        trait = SYNERGIES.get(key)
        if trait is None or key in self.synergy_skills_used:
            return False
        allies = list({id(character): character for character in characters
                       if character.deployed and character.hp > 0}.values())
        if synergy_counts(allies)[key] < SKILL_THRESHOLD:
            return False

        if key == "support":
            changed = False
            for ally in allies:
                if ally.restore_hp(SUPPORT_SKILL_HP):
                    changed = True
                if ally.mp < ally.maxMp:
                    ally.mp = min(ally.mp + SUPPORT_SKILL_MP, ally.maxMp)
                    changed = True
            if not changed:
                return False
        else:
            members = [ally for ally in allies if ally.profile in trait.profiles]
            enemies = {id(monster): monster for monster in monsters if monster.hp > 0 and not monster.reachedGoal}
            if key == "tactics":
                sources = dict.fromkeys(enemies, members[0])
            else:
                sources = {}
                for member in members:
                    for target in member.targets_in_range(enemies.values()):
                        sources.setdefault(id(target), member)
            targets = [enemy for identity, enemy in enemies.items() if identity in sources][:trait.skill_target_limit]
            if not targets:
                return False
            for target in targets:
                source = sources[id(target)]
                self._hit(target, trait.skill_damage, source.profile, source.direction, now, source_pos=source.pos)

        self.synergy_skills_used.add(key)
        return True

    def _update_support(self, allies, elapsed: float, active: bool):
        if not active:
            self._support_credit.clear()
            return
        credit = {}
        for ally in allies:
            identity = id(ally)
            previous = self._support_credit.get(identity)
            if previous is not None and ally.hp < ally.maxHp and ally.can_receive_healing():
                recovery = previous + SUPPORT_HP_PER_SECOND * elapsed
                recovered = floor(recovery + 1e-9)
                ally.restore_hp(recovered)
                credit[identity] = max(0.0, recovery - recovered) if ally.hp < ally.maxHp else 0.0
            else:
                credit[identity] = 0.0
        self._support_credit = credit

    def _show_skill_effect(self, character, target, kind: str, now: float, *,
                           duration=SKILL_EFFECT_DURATION, skill_slot=None, visual_delay=0.0, link_source=False):
        self.effects.append(HitEffect(character.profile, tuple(target.pos), now, duration,
                                      character.direction, kind, skill_slot, target.race == "people",
                                      visual_delay=visual_delay, target=target if target.race == "monster" else None,
                                      source_pos=tuple(character.pos) if link_source and target is not character else None))

    def _show_impact_area(self, character, skill_id, now, *, cells=frozenset(), center=None, radius=0.0,
                          visual_delay=0.0):
        self.impact_areas.append(SkillImpactArea(skill_id, now + visual_delay, SKILL_IMPACT_AREA_DURATION,
                                                 cells, center, radius, character.direction))

    def _hit(self, target: "Monster", damage: int, profile: str, direction: str, now: float, *,
             kind="hit", skill_slot=None, visual_delay=0.0, follow_up=False, source_pos=None):
        previous_hp = target.hp
        previous_armor = target.hit_armor
        if damage > 0 and previous_hp > 0 and not target.reachedGoal:
            if self._cave_patterns is not None:
                multiplier = self._cave_patterns.damage_multiplier(target, source_pos, now)
                damage = max(1, round(damage * multiplier))
                if multiplier < 1:
                    self._cave_patterns.note_guard(target, source_pos, now)
            if self._boss_phases is not None:
                damage = self._boss_phases.before_damage(target, damage, now)
        armor_hits_left = None
        if damage > 0 and previous_hp > 0 and not target.reachedGoal and target.hit_armor:
            target.hit_armor -= 1
            armor_hits_left = target.hit_armor
        else:
            target.hp = max(0, previous_hp - damage)
        if self._boss_phases is not None and not target.reachedGoal:
            self._boss_phases.after_damage(target, previous_hp, previous_armor, now)
        if self._forest_patterns is not None:
            self._forest_patterns.after_damage(target, previous_hp, now)
        duration = HIT_EFFECT_DURATION if kind == "hit" else SKILL_EFFECT_DURATION
        duration = max(duration, visual_delay + THUNDER_IMPACT_SECONDS)
        self.effects.append(HitEffect(profile, tuple(target.pos), now, duration, direction, kind, skill_slot,
                                      visual_delay=visual_delay, follow_up=follow_up, target=target,
                                      damage=previous_hp - target.hp, armor_hits_left=armor_hits_left))

    def _advance_projectiles(self, monsters, elapsed: float, now: float):
        active_targets = {id(monster) for monster in monsters if monster.hp > 0 and not monster.reachedGoal}
        flying = []
        for projectile in self.projectiles:
            target = projectile.target
            if id(target) not in active_targets or target.hp <= 0:
                continue
            travel_time = elapsed
            if projectile.launched_at is not None:
                travel_time = min(elapsed, max(0.0, now - projectile.launched_at))
            if travel_time <= 0 or not projectile.advance(travel_time):
                flying.append(projectile)
            else:
                self._hit(target, projectile.damage, projectile.profile, projectile.direction, now,
                          kind=projectile.kind, skill_slot=projectile.skill_slot, source_pos=projectile.source_pos)
        self.projectiles[:] = flying

    def _launch(self, character, targets, speed: float, damage: int, *, skill_slot=None):
        x, y = character.pos
        target = min(targets, key=lambda unit: (unit.pos[0] - x)**2 + (unit.pos[1] - y)**2)
        self._launch_to(character, target, speed, damage, skill_slot=skill_slot)

    def _launch_to(self, character, target, speed: float, damage: int, *,
                   kind="hit", launched_at=None, skill_slot=None):
        x, y = character.pos
        dx, dy = target.pos[0] - x, target.pos[1] - y
        distance = hypot(dx, dy)
        heading = (dx / distance, dy / distance) if distance else (0.0, 0.0)
        self.projectiles.append(Projectile(
            profile=character.profile, pos=(x, y), heading=heading, target=target,
            source_pos=(x, y), damage=damage,
            direction=character.direction, speed=speed, kind=kind, launched_at=launched_at, skill_slot=skill_slot,
        ))

    def _resolve_defender_impacts(self, characters, monsters, now: float):
        for character in characters:
            character.expire_defender_stance(now)
            for impact in character.take_defender_impacts():
                playback = self._skill_playback.get(id(character))
                if impact.kind == "stone-break":
                    if playback is not None and playback.skill.effect == "stone-shell":
                        playback.reaction_at = now
                    self._show_skill_effect(character, character, impact.kind, now, skill_slot=2)
                    continue
                attacker = impact.attacker
                if (attacker.hp > 0 and not attacker.reachedGoal and character.can_target_altitude(attacker)
                        and any(attacker is target for target in monsters)):
                    if playback is not None and playback.skill.effect == impact.kind:
                        playback.reaction_at = now
                    self._hit(attacker, impact.damage, character.profile, character.direction, now, kind=impact.kind,
                              skill_slot=2, source_pos=character.pos)

    def _attack_skill_slot(self, character, now: float) -> int | None:
        playback = self._skill_playback.get(id(character))
        if (playback is not None and playback.skill.id == "sword-dance"
                and 0 <= now - playback.started_at < playback.skill.duration):
            return 2
        if any(kind in ("power", "haste") for kind in character.skill_buff_kinds(now, first_skill_only=True)):
            return 1
        return None

    def update(self, characters, monsters, now: float):
        characters, monsters = tuple(characters), tuple(monsters)
        if self._last_time is not None and now < self._last_time:
            self.clear()
            for character in characters:
                character.clear_defender_stance()
        elapsed = 0.0 if self._last_time is None else now - self._last_time
        self._last_time = now
        self.effects[:] = [effect for effect in self.effects if now - effect.started_at < effect.duration]
        self.impact_areas[:] = [area for area in self.impact_areas if now - area.started_at < area.duration]
        self._resolve_defender_impacts(characters, monsters, now)
        self._advance_projectiles(monsters, elapsed, now)
        allies = {id(character): character for character in characters if character.deployed and character.hp > 0}
        self._skill_playback = {identity: playback for identity, playback in self._skill_playback.items()
                                if identity in allies}
        guard_combos = {identity for identity, member in allies.items() if self._guards.combo_active(member)}
        self._guards.update(allies, monsters, now, self.use_character_skill)
        counts = synergy_counts(allies.values())
        self._update_support(allies.values(), elapsed, counts["support"] >= PASSIVE_THRESHOLD)
        self._update_regeneration(allies, now)

        for character in characters:
            identity = id(character)
            if not character.deployed or character.hp <= 0:
                self._hit_cycles.pop(identity, None)
                continue
            if character.state != "attack":
                # Idle also covers reset_animation() on a retreat and redeploy.
                self._hit_cycles.pop(identity, None)
            if identity in guard_combos:
                # The combo plays the attack pose even when practice basic attacks are paused.
                state = Player.update_state(character, monsters, now=now)
            else:
                state = character.update_state(monsters, now=now)
            if state != "attack":
                self._hit_cycles.pop(identity, None)
                continue

            hit_cycle = floor(character.attack_cycles(now) - character.attack_hit_phase + 1e-9)
            if hit_cycle <= self._hit_cycles.get(identity, -1):
                continue
            self._hit_cycles[identity] = hit_cycle
            if identity in guard_combos:
                continue
            # A slow frame only resolves the latest hit, rather than replaying missed cycles.
            targets = character.targets_in_range(monsters)
            speed = PROJECTILE_SPEEDS.get(character.profile)
            bonus = sum(SYNERGIES[key].damage_bonus for key in champion_synergies(character.profile)
                        if counts[key] >= PASSIVE_THRESHOLD)
            bonus += character.skill_damage_bonus(now)
            damage = (max(0, character.damage) * (100 + bonus) + 50) // 100
            guard_hit = bool(targets) and self._guards.hit(character, targets, monsters, damage, now)
            if targets and character.profile == "19-chainbreaker":
                kind = "surge-rake" if guard_hit else "claw-rake"
                self._show_skill_effect(character, character, kind, now, duration=.30 / character.attackSpeed)
            if guard_hit:
                continue
            skill_slot = self._attack_skill_slot(character, now)
            if speed is not None:
                self._launch(character, targets, speed, damage, skill_slot=skill_slot)
            else:
                for target in targets:
                    self._hit(target, damage, character.profile, character.direction, now,
                              skill_slot=skill_slot, source_pos=character.pos)
