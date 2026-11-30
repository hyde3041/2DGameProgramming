"""An isolated practice encounter driven by the normal battle rules."""

from math import dist, isfinite

from character import MEDIC_BASE_STATS, PURE_MEDICS, Player
from character_skills import character_skill
from monster import Monster, update_monsters
from player_combat import PlayerCombat
from specialist_devices import DEVICE_EFFECTS, DEVICE_LABELS
from sniper_combat import barrage_center


LAB_GROUND_CELLS = frozenset((x, y) for x in range(7) for y in range(7))
LAB_HIGH_GROUND = frozenset(((1, 2), (1, 4), (2, 1), (4, 1), (5, 2), (5, 4), (2, 5), (4, 5)))
ORIGIN = (3, 3)
FACING_OFFSETS = {"down": (0, -1), "left": (-1, 0), "up": (0, 1), "right": (1, 0)}
OPPOSITE_FACING = {"down": "up", "left": "right", "up": "down", "right": "left"}
PRACTICE_HP = 300
PRACTICE_STEP = 1 / 60


class _PracticePlayer(Player):
    """Permit basic swings only for the active practice controls."""

    attacks_enabled = False

    def update_state(self, units, *, now=None):
        return super().update_state(units if self.attacks_enabled else (), now=now)


class _PracticeTarget(Monster):
    """Hold its position between actions and allow displacement by skills."""

    def _movement_seconds(self, start, now):
        return 0.0


def _practice_player(template, pos, direction, *, stars=1, wounded=False):
    max_hp = template.maxHp
    return _PracticePlayer(
        attackSpeed=template.attackSpeed,
        damage=template.damage,
        hp=max(1, max_hp // 3) if wounded else max_hp,
        maxHp=max_hp,
        cost=template.cost,
        maxMp=template.maxMp,
        mpRegen=template.mpRegen,
        basicHeal=template.basicHeal,
        canStop=template.canStop,
        redeployDelay=template.redeployDelay,
        allowedTiles=list(template.allowedTiles),
        profile=template.profile,
        champion_copies=stars,
        direction=direction,
        deployed=True,
        pos=list(pos),
        attackRange=[list(offset) for offset in template.attackRange],
    )


class CombatLab:
    ground_cells = LAB_GROUND_CELLS

    def __init__(self, roster):
        self._templates = {player.profile: _practice_player(player, ORIGIN, "down") for player in roster}
        if not self._templates:
            raise ValueError("The combat lab requires a nonempty roster")
        self.roster = tuple(self._templates)
        self._profile = self.roster[0]
        self._direction = "right"
        self._stars = 1
        self.target_count = 1
        self.speed = 1.0
        self.combat = PlayerCombat()
        self.reset()

    def reset(self):
        """Restore health, targets and timers for the selected test setup."""
        self.combat.clear()
        self.time = 0.0
        self.auto_attack = False
        self._single_attack = False
        self.device_slot = None
        self.player = _practice_player(self._templates[self._profile], ORIGIN, self._direction, stars=self._stars)
        cells = self._practice_cells()
        self.characters = [self.player]
        attack_cells = self.player.attack_cells()
        partner_cells = [cell for cell in cells if cell in attack_cells]
        if self._needs_partner() and partner_cells:
            # Reserve the first cell for an enemy and spread patients across the facing.
            count = self.target_count if self._profile in MEDIC_BASE_STATS else 1
            available = partner_cells[1:] or partner_cells
            if self._profile == "44-reed-flame" and count > 1:
                # Keep a second enemy beside the wounded target for a visible death burst.
                available = available[1:]
            for index, position in enumerate(available[:count]):
                cells.remove(position)
                patient = ("1-guardian", "0-swordsman", "2-archer")[index]
                template = self._templates.get(patient, self._templates[self._profile])
                ally = _practice_player(template, position, self._direction, wounded=True)
                self.characters.append(ally)
        enemy_positions = cells[:self.target_count]
        if self._profile in PURE_MEDICS:
            # The count buttons select patients. A single flanking attacker can
            # injure them without obscuring the three treatment trajectories.
            dx, dy = FACING_OFFSETS[self._direction]
            flank = (ORIGIN[0]+2*dx-2*dy, ORIGIN[1]+2*dy+2*dx)
            enemy_positions = [flank] if flank in cells else cells[:1]
        self.monsters = [self._make_target(pos) for pos in enemy_positions]
        if self._profile == "44-reed-flame":
            self.monsters[0].hp = max(1, int(self.player.damage * .60))
        for character in self.characters:
            character.reset_animation(self.time)
        if self._profile == "42-lumen" and len(self.characters) > 1:
            self.characters[-1].apply_attack_slow(self.time, 60, .60)
        self.status = "실험 준비 완료"

    def select(self, profile):
        if profile not in self._templates or profile == self._profile:
            return False
        self._profile = profile
        self.reset()
        return True

    def set_direction(self, direction):
        if direction not in FACING_OFFSETS or direction == self._direction:
            return False
        self._direction = direction
        self.reset()
        return True

    def set_stars(self, stars):
        if type(stars) is not int or stars not in (1, 2) or stars == self._stars:
            return False
        self._stars = stars
        self.reset()
        return True

    def set_target_count(self, count):
        if type(count) is not int or not 1 <= count <= 3 or count == self.target_count:
            return False
        self.target_count = count
        self.reset()
        return True

    def set_speed(self, speed):
        if speed not in (0, 0.5, 1) or speed == self.speed:
            return False
        self.speed = speed
        return True

    def basic_attack(self):
        if self.auto_attack or self._single_attack:
            return False
        aura = self.player.defender_aura(self.time)
        if aura and aura[0] == "bastion-stance":
            self.status = "방어 자세가 끝나면 기본공격을 사용할 수 있어요"
            return False
        if self._profile in PURE_MEDICS and not self.player.wounded_allies_in_range(self.characters):
            self.status = "치유 범위에 부상당한 아군이 없어요"
            return False
        if self.player.attackSpeed <= 0 or (self._profile not in PURE_MEDICS
                                            and not self.player.targets_in_range(self.monsters)):
            self.status = "공격 범위에 표적이 없어요"
            return False
        self._single_attack = True
        self.status = "기본 치유 재생" if self._profile in PURE_MEDICS else "기본공격 재생"
        self._tick()
        return True

    def toggle_auto(self):
        self.auto_attack = not self.auto_attack
        self._single_attack = False
        self.status = "기본공격 반복 중" if self.auto_attack else "기본공격 반복 종료"
        self._tick()
        return self.auto_attack

    def cancel_device(self):
        if self.device_slot is None:
            return False
        self.device_slot = None
        self.status = "설치를 취소했습니다"
        return True

    def placement_cells(self, skill):
        return LAB_HIGH_GROUND if skill.effect == "typewriter" else self.ground_cells

    def cast_skill(self, slot, *, target_cell=None):
        skill = character_skill(self.player.profile, slot)
        if skill is None:
            self.status = "아직 구현된 스킬이 없어요"
            return False
        if not self.player.is_skill_unlocked(slot):
            self.status = "각성하면 두 번째 스킬을 사용할 수 있어요"
            return False
        if skill.effect in DEVICE_EFFECTS:
            if target_cell is None:
                self.device_slot = slot
                terrain = "고지대" if skill.effect == "typewriter" else "지상"
                self.status = f"{DEVICE_LABELS[skill.effect]} · 설치할 {terrain} 칸 클릭 (Esc 취소)"
                return False
            issue = self.combat.devices.placement_issue(self.player, skill, target_cell, self.characters,
                                                      self.placement_cells(skill))
            if issue:
                self.status = issue
                return False
        self.device_slot = None

        previous_mp = self.player.mp
        self.player.mp = max(previous_mp, skill.mp_cost)
        target = self.monsters[0] if self.monsters else None
        if skill.effect == "bash":
            if target is None:
                self.player.mp = previous_mp
                self.status = "공격 범위에 표적이 없어요"
                return False
            previous_blocker = target.blockedBy
            target.blockedBy = self.player
        try:
            used = self.combat.use_character_skill(
                self.player, slot, self.characters, self.monsters, self.time, ground_cells=self.placement_cells(skill),
                target_cell=target_cell,
            )
        finally:
            if skill.effect == "bash":
                target.blockedBy = previous_blocker
        if not used:
            self.player.mp = previous_mp
            self.status = "조건을 확인하거나 초기화 후 다시 시도하세요"
            return False
        if skill.effect == "bastion-stance":
            self._single_attack = False
        self.status = f"스킬 {slot} 발동"
        self._tick()
        return True

    def receive_hit(self):
        target = self.monsters[0]
        recipients = self.characters[1:] if self._profile in MEDIC_BASE_STATS else (self.player,)
        triggered = target.try_attack(recipients, now=self.time)
        self.status = "표적이 공격을 시작했어요" if triggered else "표적이 공격할 수 있을 때 다시 눌러 주세요"
        return triggered

    def update(self, elapsed):
        if not isfinite(elapsed) or elapsed <= 0:
            return
        end = self.time + elapsed * self.speed
        while self.time < end:
            self.time = min(end, self.time + PRACTICE_STEP)
            self._tick()

    def _tick(self):
        if self._single_attack and self.player.attack_cycles(self.time) >= 1:
            self._single_attack = False
        self.player.attacks_enabled = self.auto_attack or self._single_attack
        dragons = self.combat.devices.blockers()
        if dragons or any(monster.blockedBy is not None for monster in self.monsters):
            update_monsters(self.monsters, dragons, self.time, launch_projectile=self.combat.launch_hostile)
        else:
            for monster in self.monsters:
                monster.update(self.time, allies=self.characters, launch_projectile=self.combat.launch_hostile)
        for character in self.characters:
            character.update_mp(self.time)
        self.combat.update(self.characters, self.monsters, self.time)
        for monster in self.monsters:
            if monster.hp <= 0:
                monster.hp = monster.maxHp
                monster.reset_animation(self.time)

    def _needs_partner(self):
        if self._profile in MEDIC_BASE_STATS:
            return True
        for slot in (1, 2):
            skill = character_skill(self.player.profile, slot)
            if skill is not None and skill.effect in ("heal", "regen", "field-aid", "rune-ward"):
                return True
        return False

    def _practice_cells(self):
        x, y = ORIGIN
        dx, dy = FACING_OFFSETS[self._direction]
        front = (x + dx, y + dy)
        if self._profile == "48-fiammetta":
            front = barrage_center(ORIGIN, self._direction)
        attack_cells = self.player.attack_cells()
        return sorted(
            self.ground_cells - {ORIGIN},
            key=lambda point: (point not in attack_cells, dist(point, front), point),
        )

    def _make_target(self, pos):
        monster = _PracticeTarget(
            profile="goblin-scout",
            attackSpeed=2.5,
            attackDelay=0,
            damage=16,
            hp=PRACTICE_HP,
            lethal_attacks=False,
            damage_type="arts" if self._profile == "43-nightingale" else "physical",
            projectile_speed=3.0 if self._profile in ("30-elegy-mage", "43-nightingale") else 0.0,
            direction=OPPOSITE_FACING[self._direction],
        )
        if self._profile in MEDIC_BASE_STATS:
            monster.attackRange = [[x,y] for x in range(-3,4) for y in range(-3,4) if abs(x)+abs(y)<=3]
        route = (pos, ORIGIN)
        if self.player.profile in ("24-ripple-mage", "34-weedy"):
            dx, dy = FACING_OFFSETS[self._direction]
            approach = [(pos[0] + dx * step, pos[1] + dy * step) for step in (2, 1)]
            route = (*[cell for cell in approach if cell in self.ground_cells], pos, ORIGIN)
        monster.assign_route(route[0], ORIGIN, route, self.time)
        if len(route) > 2:
            monster.pos = list(pos)
            monster.routeIndex = len(route) - 1
        return monster
