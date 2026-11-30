"""Tile-targeted summons, resonance traps and curse dolls on the battle clock."""

from dataclasses import dataclass
from math import dist, floor, inf

from character import Player
from character_skills import CharacterSkill


DEVICE_EFFECTS = frozenset(("curse-doll", "resonance-trap", "dragon-confluence", "typewriter"))
DEVICE_LABELS = {"curse-doll": "저주 인형", "resonance-trap": "공명 덫", "dragon-confluence": "소환룡",
                 "typewriter": "타자기"}
TRAP_LIMIT = 3
DRAGON_LIMIT = 3
TRAP_FUSE = .38
TRAP_ARMING = .28


def tile_of(pos):
    return tuple(floor(axis + .5) for axis in pos)


def trap_cells(pos):
    x, y = pos
    return frozenset({(x + offset, y) for offset in range(-2, 3)}
                     | {(x, y + offset) for offset in range(-2, 3)})


@dataclass(eq=False)
class TacticalDevice:
    owner: Player
    skill: CharacterSkill
    pos: tuple
    created: float
    expires: float = inf
    live: bool = True
    detonate_at: float = inf
    body: Player | None = None
    greater: bool = False
    next_attack: float = 0
    next_pulse: float = inf
    aura_until: float = 0
    last_attack: float = -inf
    facing: int = 1

    @property
    def deployed(self):
        return (self.live and self.owner.deployed and self.owner.hp > 0
                and (self.body is None or self.body.hp > 0 and self.body.deployed))

    @property
    def sprite(self):
        if self.skill.effect in ("typewriter", "tactical-walls"):
            return "typewriter" if self.skill.effect == "typewriter" else "tactical-wall"
        if self.body is not None:
            return "greater-dragon" if self.greater else "dragon"
        return "doll" if self.skill.effect == "curse-doll" else "trap"

    def affects(self, monster, now):
        return self.deployed and self.created <= now < self.expires and dist(monster.pos, self.pos) <= self.skill.radius

    def dismiss(self):
        self.live = False
        if self.body is not None:
            self.body.deployed = False


class SpecialistDevices:
    def __init__(self, hit, show_area, show_placement):
        self._hit = hit
        self._show_area = show_area
        self._show_placement = show_placement
        self.items = []

    def clear(self):
        for device in self.items:
            device.dismiss()
        self.items.clear()

    def forget(self, owner):
        for device in self.items:
            if device.owner is owner:
                device.dismiss()
        self.items[:] = [device for device in self.items if device.live]

    def blockers(self):
        return [device.body for device in self.items if device.body is not None and device.deployed]

    def _merge_target(self, owner, cell):
        nearby = (device for device in self.items if device.deployed and device.owner is owner
                  and device.body is not None and not device.greater and dist(device.pos, cell) <= 1)
        return min(nearby, key=lambda device: (dist(device.pos, cell), device.pos), default=None)

    def placement_issue(self, owner, skill, cell, allies, ground_cells):
        if cell is None or ground_cells is None or cell not in ground_cells:
            return "고지대 칸을 선택하세요" if skill.effect == "typewriter" else "지상 칸을 선택하세요"
        if any(ally.deployed and ally.hp > 0 and tuple(ally.pos) == cell for ally in allies):
            return "아군이 배치된 칸입니다"
        devices = [device for device in self.items if device.deployed]
        merge = self._merge_target(owner, cell) if skill.effect == "dragon-confluence" else None
        if any(device.pos == cell and device is not merge for device in devices):
            return "이미 설치물이 있는 칸입니다"
        owned = [device for device in devices if device.owner is owner and device.skill.effect == skill.effect]
        if skill.effect == "resonance-trap" and len(owned) >= TRAP_LIMIT:
            return "공명 덫은 세 개까지 설치할 수 있습니다"
        if skill.effect == "dragon-confluence" and not merge and len(owned) >= DRAGON_LIMIT:
            return "소환룡은 세 마리까지 배치할 수 있습니다"
        return None

    def preview_center(self, owner, skill, cell):
        merge = self._merge_target(owner, cell) if skill.effect == "dragon-confluence" else None
        return merge.pos if merge is not None else cell

    def cast(self, caster, skill, cell, roster, monsters, now, ground_cells):
        if self.placement_issue(caster, skill, cell, roster.values(), ground_cells):
            return False
        device = TacticalDevice(caster, skill, cell, now)
        if skill.effect == "curse-doll":
            self.forget(caster)
            device.expires = now + skill.duration
            self.items.append(device)
            self._assign_curses(monsters, now)
            self._show_area(caster, skill.id, now, center=cell, radius=skill.radius, duration=.6)
        elif skill.effect == "typewriter":
            self.forget(caster)
            device.expires = now + skill.duration
            device.next_attack = now + .32
            self.items.append(device)
        elif skill.effect == "resonance-trap":
            self.items.append(device)
        elif skill.effect == "dragon-confluence":
            merge = self._merge_target(caster, cell)
            if merge is None:
                hp = round(caster.maxHp * 1.15)
                device.body = Player(profile="dragon", pos=list(cell), hp=hp, damage=0, attackSpeed=1,
                                     cost=0, deployed=True, canStop=1, maxMp=0, mpRegen=0)
                device.next_attack = now + .25
                self.items.append(device)
            else:
                # Keep the blocker object so the enemies it is holding remain engaged.
                cell = merge.pos
                merge.greater = True
                merge.body.profile = "greater-dragon"
                merge.body.canStop = 2
                extra_hp = round(caster.maxHp * 1.10)
                merge.body.maxHp += extra_hp
                merge.body.hp += extra_hp
            for dragon in self.items:
                if dragon.owner is caster and dragon.body is not None and dragon.deployed:
                    dragon.aura_until = now + skill.duration
                    dragon.next_pulse = min(dragon.next_pulse, now + .25)
        else:
            return False
        self._show_placement(caster, cell, now)
        return True

    def deploy_walls(self, caster, skill, allies, monsters, ground, now):
        """Drop up to two blockers on in-range ground, nearest enemy routes first."""
        if ground is None:
            return False
        occupied = {tuple(ally.pos) for ally in allies if ally.deployed and ally.hp > 0}
        occupied.update(d.pos for d in self.items if d.deployed)
        cells = caster.attack_cells().intersection(ground) - occupied
        if not cells:
            return False
        foes = [m for m in monsters if m.hp > 0 and not m.reachedGoal and not m.airborne]
        route = {tuple(cell) for m in foes for cell in m.route[m.routeIndex:]}
        cells = sorted(cells, key=lambda cell: (
            min((dist(cell, m.pos) for m in foes), default=0), cell not in route, -dist(caster.pos, cell), cell))
        self.forget(caster)
        for cell in cells[:2]:
            wall = TacticalDevice(caster, skill, cell, now, expires=now + skill.duration)
            wall.body = Player(profile="tactical-wall", pos=list(cell), hp=caster.maxHp, damage=0,
                               attackSpeed=1, cost=0, deployed=True, canStop=2, maxMp=0, mpRegen=0)
            self.items.append(wall)
            self._show_area(caster, skill.id, now, center=cell, radius=.9, duration=.4)
            for monster in foes:
                if dist(cell, monster.pos) <= .9 and not monster.is_half_health_invulnerable(now):
                    monster.apply_stun(now, .45)
        return True

    def _assign_curses(self, monsters, now):
        dolls = [device for device in self.items if device.skill.effect == "curse-doll" and device.deployed]
        if not dolls:
            return
        for monster in monsters:
            monster.curse_doll = min(dolls, key=lambda doll: dist(doll.pos, monster.pos))

    def _strike(self, device, target, scale, now, kind):
        caster = device.owner
        power = caster.attack_power * (1 + caster.skill_damage_bonus(now) / 100)
        damage = max(1, round(power * scale))
        self._hit(target, damage, caster.profile, caster.direction, now, kind=kind, skill_slot=2,
                  source_pos=device.pos, source=caster, skill_damage=True)

    def update(self, allies, monsters, now):
        for device in self.items:
            if not device.deployed or id(device.owner) not in allies or now >= device.expires:
                device.dismiss()
        self.items[:] = [device for device in self.items if device.live]
        if not self.items:
            return
        monsters = [monster for monster in monsters if monster.hp > 0 and not monster.reachedGoal]
        self._assign_curses(monsters, now)
        ground = [monster for monster in monsters if not monster.airborne]
        traps = [device for device in self.items if device.skill.effect == "resonance-trap"]
        for trap in traps:
            if (now >= trap.created + TRAP_ARMING and trap.detonate_at == inf
                    and any(tile_of(monster.pos) == trap.pos for monster in ground)):
                trap.detonate_at = now + TRAP_FUSE
        # A chained trap gets its own fuse, even when several devices cover the same tile.
        for trap in sorted(traps, key=lambda device: device.detonate_at):
            if now < trap.detonate_at:
                continue
            cells = trap_cells(trap.pos)
            self._show_area(trap.owner, trap.skill.id, now, cells=cells, duration=.55)
            for monster in ground:
                if monster.hp > 0 and tile_of(monster.pos) in cells:
                    self._strike(trap, monster, trap.skill.damage_scale, now, "resonance-hit")
                    if monster.hp > 0 and not monster.is_half_health_invulnerable(now):
                        monster.apply_slow(now, trap.skill.duration, trap.skill.speed_multiplier)
            trap.dismiss()
            for other in traps:
                if other.live and other.pos in cells:
                    other.detonate_at = min(other.detonate_at, now + TRAP_FUSE)
        for dragon in self.items:
            if dragon.skill.effect != "dragon-confluence" or not dragon.deployed:
                continue
            skill = dragon.skill
            if dragon.next_pulse <= now:
                while dragon.next_pulse <= min(now, dragon.aura_until):
                    at = dragon.next_pulse
                    dragon.next_pulse += 1
                    self._show_area(dragon.owner, skill.id, at, center=dragon.pos, radius=skill.radius, duration=.42)
                    for monster in ground:
                        if monster.hp > 0 and dist(monster.pos, dragon.pos) <= skill.radius:
                            self._strike(dragon, monster, skill.damage_scale, at, "dragon-pulse")
                if dragon.next_pulse > dragon.aura_until:
                    dragon.next_pulse = inf
            if now >= dragon.next_attack:
                reach = 1.45 if dragon.greater else 1.05
                targets = [monster for monster in ground if monster.hp > 0 and dist(monster.pos, dragon.pos) <= reach]
                if targets:
                    target = min(targets, key=lambda m: (m.blockedBy is not dragon.body, dist(m.pos, dragon.pos)))
                    dragon.next_attack = now + (1.15 if dragon.greater else 1.0)
                    dragon.last_attack = now
                    dragon.facing = 1 if target.pos[0] >= dragon.pos[0] else -1
                    self._strike(dragon, target, 1.60 if dragon.greater else .85, now, "dragon-bite")
        self.items[:] = [device for device in self.items if device.live]
