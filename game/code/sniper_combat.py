"""Ranged skills resolved on the battle clock, in the same tile space as their artwork."""

from dataclasses import dataclass, field
from math import ceil, cos, dist, floor, pi, sin, tau

from character import Player
from monster import Monster
from synergy import SYNERGIES


BARRAGE_RADIUS = 1.35
BARRAGE_CORE_RADIUS = .55
BLADE_CONTACT = .30
REST_RADIUS = .96
DIRECTION = {"up": (0, 1), "down": (0, -1), "right": (1, 0), "left": (-1, 0)}
SNIPER_EFFECTS = frozenset(("nail-burst", "overpressure-burst", "flexible-camouflage", "crossfire-burst",
                            "fixed-barrage", "crescent-orbit", "tactical-walls", "hunting-mark"))


def barrage_center(pos, direction):
    dx, dy = DIRECTION[direction]
    return pos[0] + 3 * dx, pos[1] + 3 * dy


def power(owner, now):
    return owner.attack_power * (1 + owner.skill_damage_bonus(now) / 100)


@dataclass
class Salvo:
    owner: Player
    kind: str
    origin: tuple[float, float]
    target: Monster | None
    center: tuple[float, float]
    started: float
    lands: float
    damage: float

    @property
    def aim(self):
        return tuple(self.target.pos) if self.target is not None else self.center


@dataclass
class Channel:
    owner: Player
    kind: str
    next_shot: float
    target: Monster | None = None
    shots: int = 0
    end: float = float("inf")


@dataclass
class Orbit:
    owner: Player
    last_time: float
    expanded_at: float = float("-inf")
    inside: set = field(default_factory=set)
    previous_positions: dict = field(default_factory=dict)


class SniperCombat:
    def __init__(self, hit, launch, area, strike_motion, devices):
        self._hit = hit
        self._launch = launch
        self._area = area
        self._strike_motion = strike_motion
        self.devices = devices
        self._channels = {}
        self._orbits = {}
        self.salvos = []

    def clear(self):
        self._channels.clear()
        self._orbits.clear()
        self.salvos.clear()

    def forget(self, caster, now):
        self._channels.pop(id(caster), None)
        self._orbits.pop(id(caster), None)
        self.salvos[:] = [shot for shot in self.salvos if shot.owner is not caster or shot.started <= now]

    def barraging(self, caster):
        state = self._channels.get(id(caster))
        return state is not None and state.kind == "fixed-barrage"

    def stop_barrage(self, caster):
        self._channels.pop(id(caster), None)

    def channeling(self, caster):
        channel = self._channels.get(id(caster))
        return channel is not None and channel.kind in ("hunting-mark", "fixed-barrage", "tactical-walls")

    def marked(self, caster):
        channel = self._channels.get(id(caster))
        return channel.target if channel is not None and channel.kind == "hunting-mark" else None

    def _damage(self, owner, target, damage, now, kind, slot, *, origin=None):
        if target.hp > 0 and not target.reachedGoal:
            self._hit(target, max(1, round(damage)), owner.profile, owner.direction, now,
                      kind=kind, skill_slot=slot, source_pos=owner.pos if origin is None else origin,
                      source=owner, skill_damage=slot is not None)

    def _scatter(self, caster, targets, damage, now, kind, slot, *, close_damage=None):
        for target in targets:
            close = close_damage is not None and dist(caster.pos, target.pos) <= 1.5
            self._damage(caster, target, close_damage if close else damage, now, kind, slot)

    def basic(self, caster, targets, damage, now):
        if caster.profile == "45-pinecone":
            self._scatter(caster, targets, damage, now, "scatter-hit", None)
            return True
        return caster.profile == "49-precis"  # Physical blade contact resolves in update().

    def cast(self, caster, skill, allies, monsters, now, ground):
        kind = skill.effect
        identity = id(caster)
        if kind in ("nail-burst", "overpressure-burst"):
            targets = caster.targets_in_range(monsters)
            if not targets:
                return False
            self._area(caster, kind, now, cells=frozenset(caster.attack_cells()))
            strength = power(caster, now)
            enhanced = kind == "overpressure-burst"
            self._scatter(caster, targets, strength * skill.damage_scale, now, kind, 2 if enhanced else 1,
                          close_damage=strength * 3.5 if enhanced else None)
            return True
        if kind == "flexible-camouflage":
            caster.enable_camouflage(now, skill.duration, skill.damage_bonus)
            return True
        if kind == "crescent-orbit":
            orbit = self._orbits.setdefault(identity, Orbit(caster, now))
            if now < orbit.expanded_at + skill.duration:
                return False
            orbit.expanded_at = now
            return True
        if identity in self._channels:
            return False
        if kind == "fixed-barrage":
            if ground is not None and barrage_center(caster.pos, caster.direction) not in ground:
                return False
            channel = Channel(caster, kind, now + .15)
        elif kind == "hunting-mark":
            target = max(caster.targets_in_range(monsters), key=lambda monster: (monster.maxHp, monster.hp), default=None)
            if target is None:
                return False
            channel = Channel(caster, kind, now + .15, target=target)
        elif kind == "tactical-walls":
            if not self.devices.deploy_walls(caster, skill, allies.values(), monsters, ground, now):
                return False
            channel = Channel(caster, kind, now + .32, end=now + skill.duration)
        elif kind == "crossfire-burst":
            if not any(self._targets_at(caster, origin, monsters) for origin in self._sources(caster)):
                return False
            channel = Channel(caster, kind, now)
        else:
            return False
        self._channels[identity] = channel
        return True

    def _sources(self, caster):
        yield tuple(caster.pos)
        for device in self.devices.items:
            if device.owner is caster and device.sprite == "typewriter" and device.deployed:
                yield device.pos

    def _targets_at(self, owner, origin, monsters):
        cells = owner.attack_cells(pos=origin)
        return [monster for monster in monsters if monster.hp > 0 and not monster.reachedGoal
                and owner.can_target_altitude(monster)
                and (floor(monster.pos[0] + .5), floor(monster.pos[1] + .5)) in cells]

    def _bolt(self, owner, origin, monsters, damage, at, kind, slot):
        targets = self._targets_at(owner, origin, monsters)
        target = min(targets, key=lambda monster: dist(origin, monster.pos), default=None)
        if target is not None:
            self._launch(owner, target, 12, max(1, round(damage)), origin=origin, kind=kind,
                         launched_at=at, skill_slot=slot)
        return target

    def _fire_channel(self, channel, monsters, at):
        owner = channel.owner
        strength = power(owner, at)
        if channel.kind == "crossfire-burst":
            for origin in self._sources(owner):
                self._bolt(owner, origin, monsters, strength * .92, at, channel.kind, 2)
            channel.next_shot += .14
            finished = channel.shots + 1 >= 3
        elif channel.kind == "fixed-barrage":
            center = barrage_center(owner.pos, owner.direction)
            self.salvos.append(Salvo(owner, channel.kind, tuple(owner.pos), None, center, at, at + .45, strength))
            channel.next_shot += 1.35
            finished = False
        elif channel.kind == "tactical-walls":
            targets = [monster for monster in owner.targets_in_range(monsters)
                       if monster.blockedBy is not None and monster.blockedBy.deployed and monster.blockedBy.hp > 0]
            for target in sorted(targets, key=lambda monster: dist(monster.pos, owner.pos))[:2]:
                self._launch(owner, target, 9, max(1, round(strength * 1.65)), kind=channel.kind, launched_at=at,
                             skill_slot=2)
            channel.next_shot += .86
            finished = False
        else:  # Each arrow in a volley independently tracks a victim near the mark.
            nearby = [monster for monster in monsters if monster.hp > 0 and not monster.reachedGoal
                      and dist(monster.pos, channel.target.pos) <= 1.15]
            nearby.sort(key=lambda monster: (monster is not channel.target, dist(monster.pos, channel.target.pos)))
            for i in range(3):
                target = nearby[(3 * channel.shots + i) % len(nearby)]
                start = at + .06 * i
                self.salvos.append(Salvo(owner, channel.kind, tuple(owner.pos), target, tuple(target.pos), start,
                                         start + .46, max(1, round(strength * .80))))
            channel.next_shot += .78
            finished = channel.shots + 1 >= 4
        self._strike_motion(owner, at, channel.shots)
        channel.shots += 1
        return finished

    def blades(self, caster, now):
        if caster.profile != "49-precis" or not caster.deployed or caster.hp <= 0:
            return ()
        orbit = self._orbits.get(id(caster))
        phase = 0.0 if orbit is None else (now - orbit.expanded_at) / 2.4
        radius = REST_RADIUS
        if 0 < phase < 1:
            radius += (2.45 - REST_RADIUS) * sin(pi * phase)
        angle = now * tau / 2.1
        x, y = caster.pos
        return tuple((x + radius * cos(angle + i * tau / 3), y + radius * sin(angle + i * tau / 3)) for i in range(3))

    def _sweep(self, caster, monsters, now, ranged_synergy):
        orbit = self._orbits.setdefault(id(caster), Orbit(caster, now))
        start = min(now, max(orbit.last_time, now - 2.4))
        # Substeps resolve entry into a moving blade's silhouette, including between display frames.
        steps = max(1, ceil((now - start) / .025))
        previous = orbit.previous_positions
        for step in range(1, steps + 1):
            fraction = step / steps
            at = start + (now - start) * fraction
            tips = self.blades(caster, at)
            inside = set()
            expanded = orbit.expanded_at <= at < orbit.expanded_at + 2.4
            for monster in monsters:
                if monster.hp <= 0 or monster.reachedGoal:
                    continue
                identity = id(monster)
                px, py = previous.get(identity, monster.pos)
                pos = (px + (monster.pos[0] - px) * fraction, py + (monster.pos[1] - py) * fraction)
                for i, tip in enumerate(tips):
                    if dist(tip, pos) > BLADE_CONTACT:
                        continue
                    key = (identity, i)
                    inside.add(key)
                    if key not in orbit.inside:
                        kind = "crescent-orbit" if expanded else "orbit-blade"
                        damage = power(caster, at)
                        if ranged_synergy and not expanded:
                            damage += caster.attack_power * SYNERGIES["ranged"].damage_bonus / 100
                        self._damage(caster, monster, damage * (1.30 if expanded else .70), at, kind,
                                     2 if expanded else None)
            orbit.inside = inside
        orbit.previous_positions = {id(monster): tuple(monster.pos) for monster in monsters
                                    if monster.hp > 0 and not monster.reachedGoal}
        orbit.last_time = now

    def update(self, allies, monsters, now, ranged_synergy=False):
        active = {id(monster) for monster in monsters if monster.hp > 0 and not monster.reachedGoal}
        for identity in tuple(self._orbits):
            if identity not in allies:
                del self._orbits[identity]
        for caster in allies.values():
            if caster.profile == "49-precis":
                self._sweep(caster, monsters, now, ranged_synergy)
        for device in self.devices.items:
            if device.sprite == "typewriter" and device.deployed and device.next_attack <= now:
                target = self._bolt(device.owner, device.pos, monsters, power(device.owner, now) * .75,
                                    now, "typewriter-bolt", 1)
                if target is not None:
                    device.next_attack = now + 1.05
                    device.last_attack = now
                    device.facing = 1 if target.pos[0] >= device.pos[0] else -1
        for identity, channel in tuple(self._channels.items()):
            if (identity not in allies or now >= channel.end or channel.target is not None and
                    (id(channel.target) not in active or channel.target.hp <= 0)):
                del self._channels[identity]
                continue
            if channel.kind == "fixed-barrage" and channel.next_shot < now - 1.35:
                channel.next_shot = now
            while channel.next_shot <= now:
                release = channel.next_shot
                if self._fire_channel(channel, monsters, release):
                    if channel.kind == "hunting-mark":
                        channel.next_shot = float("inf")
                        channel.end = release + .58
                    else:
                        del self._channels[identity]
                    break
        flying = []
        for shot in self.salvos:
            if id(shot.owner) not in allies and shot.started > now:
                continue
            if shot.lands > now:
                flying.append(shot)
            elif shot.kind == "fixed-barrage":
                self._area(shot.owner, shot.kind, shot.lands, center=shot.center, radius=BARRAGE_RADIUS)
                for monster in monsters:
                    distance = dist(monster.pos, shot.center)
                    if distance <= BARRAGE_RADIUS:
                        self._damage(shot.owner, monster, shot.damage * (2.05 if distance <= BARRAGE_CORE_RADIUS else 1.25),
                                     shot.lands, shot.kind, 2, origin=shot.origin)
            elif id(shot.target) in active:
                self._damage(shot.owner, shot.target, shot.damage, shot.lands, shot.kind, 2, origin=shot.origin)
        self.salvos[:] = flying
