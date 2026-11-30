from dataclasses import dataclass, field
from math import dist, floor, hypot
from typing import TYPE_CHECKING

from caster_combat import CASTER_EFFECTS, CasterCombat
from character import ATTACK_HIT_FRAMES as ATTACK_HIT_FRAMES
from character import PURE_MEDICS, RANGED_SPECIALISTS, SPECIALIST_BASE_STATS, Player
from character_skills import MEDIC_SIGNATURES, CharacterSkill, character_skill
from guard_combat import FORM_COUNT, GUARD_EFFECTS, SLASH_INTERVAL, GuardCombat
from medic_combat import MULTI_HEALERS, MedicCombat
from skill_motion import SHIELD_BASH_RELEASE, THUNDER_IMPACT_SECONDS, skill_cast_duration, skill_motion_style
from specialist_combat import SPECIALIST_EFFECTS, SPECIALIST_HITS, SpecialistCombat
from specialist_devices import DEVICE_EFFECTS, SpecialistDevices
from sniper_combat import SNIPER_EFFECTS, SniperCombat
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
    "24-ripple-mage": 7.0,
    "25-dream-mage": 6.0,
    "26-oracle-mage": 6.5,
    "27-cinder-mage": 9.5,
    "28-tempest-mage": 9.0,
    "29-beacon-mage": 8.5,
    "30-elegy-mage": 8.0,
    "31-shamare": 6.5,
    "35-angelina": 7.5,
    "36-dorothy": 9.0,
    "37-ling": 7.0,
    "44-reed-flame": 7.5,
    "46-april": 12.0,
    "47-pozemka": 11.0,
    "48-fiammetta": 7.0,
    "50-rosmontis": 8.5,
    "51-typhon": 11.0,
}

HIT_EFFECT_DURATION = 0.26
HALF_HEALTH_IMMUNITY_SECONDS = 1.2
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
    target: "Monster | Player"
    source_pos: tuple[float, float]
    damage: int
    direction: str
    speed: float
    kind: str = "hit"
    launched_at: float | None = None
    skill_slot: int | None = None
    source: "Player | Monster | None" = None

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
    source_pos: tuple[float, float] | None = field(default=None, compare=False)
    armor_hits_left: int | None = field(default=None, compare=False)
    source_monster: "Monster | None" = field(default=None, compare=False, repr=False)


@dataclass(frozen=True)
class SkillImpactArea:
    skill_id: str
    started_at: float
    duration: float
    cells: frozenset[tuple[int, int]] = frozenset()
    center: tuple[float, float] | None = None
    radius: float = 0.0
    direction: str = "down"
    owner: Player | None = field(default=None, compare=False, repr=False)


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

    def __init__(self, *, cave_patterns=None, boss_phases=None, forest_patterns=None, castle_patterns=None,
                 boss_profiles=(), half_health_profiles=(), gain_deployment_cost=None):
        self._gain_deployment_cost = gain_deployment_cost
        self._cave_patterns = cave_patterns
        self._boss_phases = boss_phases
        self._forest_patterns = forest_patterns
        self._castle_patterns = castle_patterns
        self._boss_profiles = frozenset(boss_profiles)
        self._half_health_profiles = frozenset(half_health_profiles)
        self.projectiles: list[Projectile] = []
        self.hostile_projectiles: list[Projectile] = []
        self.effects: list[HitEffect] = []
        self.impact_areas: list[SkillImpactArea] = []
        self.synergy_skills_used: set[str] = set()
        self._regeneration: dict[int, Regeneration] = {}
        self._support_credit: dict[int, float] = {}
        self._last_time: float | None = None
        self._hit_cycles: dict[int, int] = {}
        self._skill_playback: dict[int, _SkillPlayback] = {}
        self._guards = GuardCombat(self._hit, self._show_skill_effect, self._show_strike_motion,
                                  self._show_impact_area)
        self._casters = CasterCombat(self._hit, self._show_skill_effect, self._show_impact_area,
                                    self._boss_profiles | self._half_health_profiles, self._launch_to,
                                    self._show_dispel)
        boss_profiles = self._boss_profiles | self._half_health_profiles
        self._specialists = SpecialistCombat(self._hit, self._show_impact_area, self._show_skill_effect,
                                            self._show_strike_motion, boss_profiles)
        self.devices = SpecialistDevices(self._hit, self._show_impact_area, self._show_device_placement)
        self.snipers = SniperCombat(self._hit, self._launch_to, self._show_impact_area,
                                   self._show_strike_motion, self.devices)
        self._medics = MedicCombat(self._hit, self._show_skill_effect, self._show_impact_area, self._show_strike_motion)

    def clear(self):
        self.projectiles.clear()
        self.hostile_projectiles.clear()
        self.effects.clear()
        self.impact_areas.clear()
        self.synergy_skills_used.clear()
        self._regeneration.clear()
        self._support_credit.clear()
        self._hit_cycles.clear()
        self._skill_playback.clear()
        self._guards.clear()
        self._casters.clear()
        self._specialists.clear()
        self._medics.clear()
        self.devices.clear()
        self.snipers.clear()
        self._last_time = None
        if self._cave_patterns is not None:
            self._cave_patterns.clear()
        if self._boss_phases is not None:
            self._boss_phases.clear()
        if self._forest_patterns is not None:
            self._forest_patterns.clear()
        if self._castle_patterns is not None:
            self._castle_patterns.clear()

    def forget_character_skills(self, character):
        """Remove active skills associated with a retreat."""
        character.clear_defender_stance()
        self._guards.forget(character)
        self._casters.forget(character)
        self._specialists.forget(character)
        self._medics.forget(character)
        self.snipers.forget(character, self._last_time or 0.0)
        if character.profile == "44-reed-flame":
            self.projectiles[:] = [shot for shot in self.projectiles if shot.source is not character]
        self.devices.forget(character)
        self.impact_areas[:] = [area for area in self.impact_areas if area.owner is not character]
        self.hostile_projectiles[:] = [shot for shot in self.hostile_projectiles if shot.target is not character]
        self._skill_playback.pop(id(character), None)
        self._regeneration = {identity: remedy for identity, remedy in self._regeneration.items()
                              if remedy.caster is not character and remedy.ally is not character}

    def _show_strike_motion(self, character, now: float, strike_index: int) -> None:
        playback = self._skill_playback.get(id(character))
        if playback is not None:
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
        enhanced = (guard_active or self._specialists.channeling(character) or self._medics.channeling(character, now)
                    or (skill.effect == "buff" and elapsed < skill.duration))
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

    def use_character_skill(self, character, slot: int, allies, monsters, now: float, *, ground_cells=None,
                            target_cell=None) -> bool:
        skill = character_skill(character.profile, slot)
        if (skill and skill.effect == "fixed-barrage" and self.snipers.barraging(character)
                and character.deployed and character.hp > 0 and character.is_skill_unlocked(slot)):
            self.snipers.stop_barrage(character)
            self._skill_playback.pop(id(character), None)
            return True
        if (skill is None or not character.deployed or character.hp <= 0
                or not character.is_skill_unlocked(slot) or character.mp < skill.mp_cost):
            return False
        roster = {id(ally): ally for ally in allies if ally.deployed and ally.hp > 0}
        for ally in roster.values():
            ally.expire_defender_stance(now)
        forms = self._guards.aura(character, now) if skill.effect == "thunder-forms" else None
        if (id(character) not in roster
                or not self._resolve_skill(character, skill, roster, monsters, now, slot=slot,
                                           ground_cells=ground_cells, target_cell=target_cell)):
            return False
        character.mp -= skill.mp_cost
        if skill.deployment_gain and self._gain_deployment_cost is not None:
            self._gain_deployment_cost(skill.deployment_gain)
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

    def _resolve_skill(self, character, skill, roster, monsters, now, *, slot: int, ground_cells=None,
                       target_cell=None):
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
        if skill.effect in SNIPER_EFFECTS:
            return self.snipers.cast(character, skill, roster, tuple(monsters), now, ground_cells)
        if skill is MEDIC_SIGNATURES.get(character.profile):
            return self._medics.cast(character, skill, roster, now)
        if skill.effect in GUARD_EFFECTS:
            return self._guards.cast(character, skill, tuple(monsters), now, ground_cells)
        if skill.effect in CASTER_EFFECTS:
            return self._casters.cast(character, skill, tuple(monsters), now, ground_cells)
        if skill.effect in SPECIALIST_EFFECTS:
            return self._specialists.cast(character, skill, tuple(monsters), now, ground_cells)
        if skill.effect in DEVICE_EFFECTS:
            return self.devices.cast(character, skill, target_cell, roster, tuple(monsters), now, ground_cells)

        if skill.effect in ("heal", "regen"):
            wounded = character.wounded_allies_in_range(roster.values())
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
                    ally.restore_hp(skill.heal, source=character, direct=True)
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

        attack_power = character.attack_power * (1 + character.skill_damage_bonus(now) / 100)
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
                    character.relic_stun_aftermath(target, now + skill.duration)
            if damage > 0:
                self._hit(target, damage, character.profile, character.direction, now, kind=kind, skill_slot=slot,
                          visual_delay=visual_delay, source_pos=character.pos, source=character, skill_damage=True)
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
                if (dist(character.pos, ally.pos) <= skill.radius
                        and ally.restore_hp(skill.heal, source=character, direct=True)):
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
                          skill_slot=slot, source_pos=character.pos, source=character, skill_damage=True)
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
                           duration=SKILL_EFFECT_DURATION, skill_slot=None, visual_delay=0.0, link_source=False,
                           source_pos=None):
        if source_pos is None and link_source and target is not character:
            source_pos = tuple(character.pos)
        self.effects.append(HitEffect(character.profile, tuple(target.pos), now, duration,
                                      character.direction, kind, skill_slot, target.race == "people",
                                      visual_delay=visual_delay, target=target if target.race == "monster" else None,
                                      source_pos=source_pos))

    def _show_impact_area(self, character, skill_id, now, *, cells=frozenset(), center=None, radius=0.0,
                          visual_delay=0.0, duration=SKILL_IMPACT_AREA_DURATION, sustained=False):
        self.impact_areas.append(SkillImpactArea(skill_id, now + visual_delay, duration, cells, center, radius,
                                                 character.direction, character if sustained else None))

    def _show_dispel(self, caster, point, now):
        self.effects.append(HitEffect(caster.profile, tuple(point), now, .46, caster.direction,
                                      "elegy-dispel", 2, source_pos=tuple(caster.pos)))

    def _show_device_placement(self, caster, cell, now):
        self.effects.append(HitEffect(caster.profile, tuple(cell), now, .32, caster.direction,
                                      "device-placement", 1 if caster.profile == "47-pozemka" else 2,
                                      source_pos=tuple(caster.pos)))

    def launch_hostile(self, monster, target, now):
        start = tuple(monster.pos)
        distance = dist(start, target.pos)
        heading = tuple((b - a) / distance for a, b in zip(start, target.pos)) if distance else (0.0, 0.0)
        self.hostile_projectiles.append(Projectile(monster.profile, start, heading, target, start, monster.damage,
                                                 monster.direction, monster.projectile_speed, launched_at=now,
                                                 source=monster))

    def advance_hostile(self, start, end, position_at, move):
        return self._casters.advance_hostile(start, end, position_at, move)

    def _advance_hostile_projectiles(self, characters, elapsed, now):
        flying = []
        for shot in self.hostile_projectiles:
            if not shot.target.deployed or shot.target.hp <= 0:
                continue

            def move(travel, wall_time):
                if not shot.advance(travel):
                    return False
                shot.source.hit_player(shot.target, characters, wall_time)
                return True

            start = max(shot.launched_at, now - elapsed)
            if not self.advance_hostile(start, now, lambda _: shot.pos, move):
                flying.append(shot)
        self.hostile_projectiles[:] = flying

    def _hit(self, target: "Monster", damage: int, profile: str, direction: str, now: float, *,
             kind="hit", skill_slot=None, visual_delay=0.0, follow_up=False, source_pos=None, source=None,
             skill_damage=False, source_monster=None):
        if target.is_half_health_invulnerable(now):
            return
        previous_hp = target.hp
        previous_armor = target.hit_armor
        landed = damage > 0 and previous_hp > 0 and not target.reachedGoal
        if landed:
            doll = getattr(target, "curse_doll", None)
            if doll is not None and doll.affects(target, now):
                damage = max(1, round(damage * 1.30))
            if source is not None:
                bonus = source.relic_damage_bonus(skill_damage=skill_damage, boss=target.profile in self._boss_profiles)
                if bonus:
                    damage = (damage * (100 + bonus) + 50) // 100
            if self._cave_patterns is not None:
                multiplier = self._cave_patterns.damage_multiplier(target, source_pos, now)
                damage = max(1, round(damage * multiplier))
                if multiplier < 1:
                    self._cave_patterns.note_guard(target, source_pos, now)
            unmodified = damage
            if self._boss_phases is not None:
                damage = self._boss_phases.before_damage(target, damage, now)
            if self._castle_patterns is not None:
                damage = max(damage, self._castle_patterns.before_damage(target, unmodified, now))
        armor_hits_left = None
        if landed and target.hit_armor:
            target.hit_armor -= 1
            armor_hits_left = target.hit_armor
        else:
            target.hp = max(0, previous_hp - damage)
        if landed and target.profile in self._half_health_profiles and target.half_health_started_at is None:
            threshold = (target.maxHp + 1) // 2
            if previous_hp > threshold >= target.hp:
                target.hp = threshold
                target.half_health_started_at = now
                target.half_health_invulnerable_until = now + HALF_HEALTH_IMMUNITY_SECONDS
        if self._boss_phases is not None and not target.reachedGoal:
            self._boss_phases.after_damage(target, previous_hp, previous_armor, now)
        if landed and self._castle_patterns is not None:
            self._castle_patterns.record_hit(target, now, dealt=previous_hp - target.hp,
                                             source=source, source_pos=source_pos, profile=profile)
            if armor_hits_left is not None:
                armor_hits_left = target.hit_armor if target.hit_armor < armor_hits_left else armor_hits_left
        if landed and source is not None and not skill_damage:
            source.relic_hit_slow(target, now)
        duration = HIT_EFFECT_DURATION if kind == "hit" else SKILL_EFFECT_DURATION
        duration = max(duration, visual_delay + THUNDER_IMPACT_SECONDS)
        direct_strike = kind == "hit" and (profile == "20-ash-reaper" or
                                          profile in SPECIALIST_BASE_STATS and profile not in RANGED_SPECIALISTS)
        show_source = (profile == "45-pinecone" or direct_strike or kind in SPECIALIST_HITS
                       or kind in ("oracle-hit", "cinder-hit", "tempest-hit", "tempest-bounce",
                                   "beacon-hit", "elegy-hit", "life-flame", "life-burst"))
        link = tuple(source_pos) if source_pos is not None and show_source else None
        self.effects.append(HitEffect(profile, tuple(target.pos), now, duration, direction, kind, skill_slot,
                                      visual_delay=visual_delay, follow_up=follow_up, target=target,
                                      damage=previous_hp - target.hp, armor_hits_left=armor_hits_left,
                                      source_pos=link, source_monster=source_monster))

    def _advance_projectiles(self, monsters, elapsed: float, now: float, allies=None):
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
                hp_before = target.hp
                self._hit(target, projectile.damage, projectile.profile, projectile.direction, now,
                          kind=projectile.kind, skill_slot=projectile.skill_slot,
                          source_pos=projectile.source_pos, source=projectile.source,
                          skill_damage=projectile.kind in ("skill", "beacon-hit", "crossfire-burst",
                                                          "tactical-walls", "typewriter-bolt"))
                if allies and projectile.profile == "44-reed-flame" and projectile.kind == "hit":
                    self._medics.offensive_heal(projectile.source, allies, hp_before - target.hp, now,
                                                projectile.skill_slot)
                if projectile.profile == "26-oracle-mage" and projectile.kind == "hit":
                    for neighbor in monsters:
                        if (neighbor is not target and id(neighbor) in active_targets and neighbor.hp > 0
                                and dist(neighbor.pos, projectile.pos) <= 1.0):
                            self._hit(neighbor, max(1, projectile.damage // 2), projectile.profile,
                                      projectile.direction, now, source_pos=projectile.source_pos,
                                      source=projectile.source, skill_slot=projectile.skill_slot)
                if projectile.profile in ("48-fiammetta", "50-rosmontis") and projectile.kind == "hit":
                    for neighbor in monsters:
                        if (neighbor is not target and id(neighbor) in active_targets and neighbor.hp > 0
                                and projectile.source.can_target_altitude(neighbor)
                                and dist(neighbor.pos, projectile.pos) <= .85):
                            self._hit(neighbor, max(1, round(projectile.damage * .6)), projectile.profile,
                                      projectile.direction, now, source_pos=projectile.source_pos,
                                      source=projectile.source, skill_slot=projectile.skill_slot)
        self.projectiles[:] = flying

    def _launch(self, character, targets, speed: float, damage: int, *, skill_slot=None):
        x, y = character.pos
        target = min(targets, key=lambda unit: (unit.pos[0] - x)**2 + (unit.pos[1] - y)**2)
        self._launch_to(character, target, speed, damage, skill_slot=skill_slot)

    def _launch_to(self, character, target, speed: float, damage: int, *,
                   kind="hit", launched_at=None, skill_slot=None, origin=None):
        x, y = character.pos if origin is None else origin
        dx, dy = target.pos[0] - x, target.pos[1] - y
        distance = hypot(dx, dy)
        heading = (dx / distance, dy / distance) if distance else (0.0, 0.0)
        self.projectiles.append(Projectile(
            profile=character.profile, pos=(x, y), heading=heading, target=target,
            source_pos=(x, y), damage=damage,
            direction=character.direction, speed=speed, kind=kind, launched_at=launched_at, skill_slot=skill_slot,
            source=character,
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
                              skill_slot=2, source_pos=character.pos, source=character, skill_damage=True)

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
        self.impact_areas[:] = [area for area in self.impact_areas if now - area.started_at < area.duration
                                and (area.owner is None or (area.owner.deployed and area.owner.hp > 0))]
        allies = {id(character): character for character in characters if character.deployed and character.hp > 0}
        self.devices.update(allies, monsters, now)
        self._resolve_defender_impacts(characters, monsters, now)
        self._advance_hostile_projectiles(characters, elapsed, now)
        self._advance_projectiles(monsters, elapsed, now, allies)
        allies = {identity: ally for identity, ally in allies.items() if ally.hp > 0 and ally.deployed}
        self._skill_playback = {identity: playback for identity, playback in self._skill_playback.items()
                                if identity in allies}
        guard_combos = {identity for identity, member in allies.items() if self._guards.combo_active(member)}
        self._guards.update(allies, monsters, now, self.use_character_skill)
        self._casters.update(allies, monsters, now)
        self._specialists.update(allies, monsters, now)
        self._medics.update(allies, monsters, now)
        counts = synergy_counts(allies.values())
        self.snipers.update(allies, monsters, now, counts["ranged"] >= PASSIVE_THRESHOLD)
        self._update_support(allies.values(), elapsed, counts["support"] >= PASSIVE_THRESHOLD)
        self._update_regeneration(allies, now)
        for ally in allies.values():
            ally.update_relic_regeneration(now)

        for character in characters:
            identity = id(character)
            if not character.deployed or character.hp <= 0:
                self._hit_cycles.pop(identity, None)
                continue
            if character.state != "attack":
                # Idle also covers reset_animation() on a retreat and redeploy.
                self._hit_cycles.pop(identity, None)
            if (self._casters.channeling(character) or self._specialists.channeling(character)
                    or self._medics.channeling(character, now) or self.snipers.channeling(character)):
                character.update_state((), now=now)
                self._hit_cycles.pop(identity, None)
                continue
            if identity in guard_combos:
                # The combo plays the attack pose even when practice basic attacks are paused.
                state = Player.update_state(character, monsters, now=now)
            else:
                targets = (*monsters, *allies.values()) if character.basicHeal else monsters
                state = character.update_state(targets, now=now)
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
            if character.basicHeal:
                wounded = character.wounded_allies_in_range(allies.values())
                if wounded:
                    wounded.sort(key=lambda ally: ally.hp / ally.maxHp)
                    limit = 3 if character.profile in MULTI_HEALERS else 1
                    amount = round(character.basicHeal * (1 + character.plasma_bonus(now) / 100))
                    for target in wounded[:limit]:
                        if target.restore_hp(amount, source=character, direct=True):
                            self._show_skill_effect(character, target, "heal", now, duration=HIT_EFFECT_DURATION,
                                                    skill_slot=self._attack_skill_slot(character, now), link_source=True)
                    continue
                if character.profile in PURE_MEDICS:
                    continue
            targets = character.targets_in_range(monsters)
            if not targets:
                continue
            speed = PROJECTILE_SPEEDS.get(character.profile)
            bonus = sum(SYNERGIES[key].damage_bonus for key in champion_synergies(character.profile)
                        if counts[key] >= PASSIVE_THRESHOLD)
            bonus += character.skill_damage_bonus(now)
            damage = floor(character.attack_power * (100 + bonus) / 100 + 0.5)
            if self.snipers.basic(character, targets, damage, now):
                continue
            guard_hit = bool(targets) and self._guards.hit(character, targets, monsters, damage, now)
            if guard_hit:
                continue
            skill_slot = self._attack_skill_slot(character, now)
            if character.profile == "27-cinder-mage":
                for target in targets:
                    self._launch_to(character, target, speed, damage, skill_slot=skill_slot)
            elif character.profile == "33-gladiia":
                target = max(targets, key=lambda enemy: dist(character.pos, enemy.pos))
                self._hit(target, damage, character.profile, character.direction, now,
                          skill_slot=skill_slot, source_pos=character.pos, source=character)
            elif speed is not None:
                if character.profile == "46-april":
                    targets = [target for target in targets if target.airborne] or targets
                self._launch(character, targets, speed, damage, skill_slot=skill_slot)
            else:
                for target in targets:
                    self._hit(target, damage, character.profile, character.direction, now,
                              skill_slot=skill_slot, source_pos=character.pos, source=character)
        self._specialists.spread_deaths(monsters, now)
        self._medics.spread_deaths(allies, monsters, now)
