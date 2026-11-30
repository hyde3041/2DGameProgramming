"""Sample a boss's authored signature poses on the attack and phase clocks."""

from math import dist
from typing import NamedTuple


class BossPose(NamedTuple):
    frame: int | None
    point: tuple[float, float] | None = None
    flight: float | None = None
    opacity: float = 1.0
    facing: str | None = None
    sheet: str = "boss_skill"
    glow: float = 0.0


def _charge_pose(path, fallback_facing, progress, frame, opacity=1.0):
    segments = tuple(zip(path, path[1:]))
    length = sum(dist(start, end) for start, end in segments)
    remaining = progress * length
    point, facing = path[0], fallback_facing
    for start, end in segments:
        step = dist(start, end)
        if step == 0:
            continue
        if end[0] != start[0]:
            facing = "right" if end[0] > start[0] else "left"
        amount = min(1, remaining / step)
        point = tuple(a + (b - a) * amount for a, b in zip(start, end, strict=True))
        remaining -= step
        if remaining <= 0:
            break
    return BossPose(frame, point, opacity=opacity, facing=facing)


def _antler_charge_pose(event, now, index, *, opacity=1.0):
    age = now - event.impact_at
    if age < -.34:
        ready = 1 if now - event.started_at < .4 else 2
        return _charge_pose(event.paths[index], event.monster.direction, 0, ready, opacity)
    progress = min(1.0, (age + .34) / .34)
    frame = 3 if age < -.14 else 4 if age < .13 else 5
    return _charge_pose(event.paths[index], event.monster.direction, progress, frame, opacity)


def antler_echo_pose(event, now):
    if event.kind != "antler-charge" or len(event.paths) < 2:
        return None
    age = now - event.impact_at
    if age >= .3:
        return None
    opacity = .58 if age < 0 else .58 * (1 - age / .3)
    return _antler_charge_pose(event, now, 1, opacity=opacity)


def _castle_pose(event, now):
    age = now - event.impact_at
    facing = getattr(event, "facing", None)
    if event.kind == "castle-shield-break":
        return BossPose(6 if age < .35 else 7, sheet="castle_cast") if age < .54 else None
    if event.kind == "castle-shield-renew":
        return BossPose(7 if age < .20 else 2 if age < .58 else 5,
                        sheet="castle_cast", glow=.58)
    if event.kind == "castle-seal-break":
        if age >= .85:
            return None
        return BossPose(6 if age < .60 else 7, facing=facing,
                        sheet="castle_cast", glow=max(0.0, .32 - age))

    if age < 0:
        progress = (now - event.started_at) / (event.impact_at - event.started_at)
        if event.kind == "castle-poison":
            frame = 0 if progress < .16 else 1
        else:
            frame = 1 if progress < .18 else 2
        return BossPose(frame, facing=facing, sheet="castle_cast", glow=.34 + .61 * progress)

    if event.kind == "castle-fireball":
        # Both volleys sample the same swing, each at its own launch time.
        releases = {ball.starts_at for ball in event.fireballs}
        if any(0 < start - now <= .18 for start in releases):
            return BossPose(2, facing=facing, sheet="castle_cast", glow=.95)
        age = now - max((start for start in releases if start <= now), default=event.impact_at)
    if age >= .61:
        return None
    if event.kind == "castle-poison":
        frame = 1 if age < .14 else 4 if age < .31 else 5
    else:
        frame = 3 if age < .16 else 4 if age < .36 else 5
    return BossPose(frame, facing=facing, sheet="castle_cast", glow=max(.20, 1 - age * 1.38))


def boss_pose(event, now, *, detached=False):
    """Return a frame from the six-key sprite atlas, or resume locomotion."""
    age = now - event.impact_at
    if event.kind in ("drill", "bat", "lamp") and age < 0:
        charge = (now - event.started_at) / (event.impact_at - event.started_at)
        if event.kind == "bat":
            if charge < .3:
                return BossPose(1)
            if charge < .65:
                return BossPose(2)
            dive = (charge - .65) / .35
            point = tuple(start + (end - start) * dive
                          for start, end in zip(event.origin, event.target, strict=True))
            return BossPose(3, point, 1 - dive)
        return BossPose(min(2, int(charge * 3)))
    if event.kind == "drill":
        return BossPose(3 if age < .18 else 4 if age < .9 else 5)
    if event.kind == "lamp":
        return BossPose(3 if age < .18 else 4 if age < .48 else 5)
    if event.kind == "bat":
        remaining = event.ends_at - now
        if remaining < .24:
            return BossPose(5, flight=1 - remaining / .24)
        return BossPose(4) if age < .38 or event.monster.state != "attack" else None
    if event.kind in ("castle-poison", "castle-fireball", "castle-seal", "castle-seal-break",
                      "castle-shield-break", "castle-shield-renew"):
        return _castle_pose(event, now)
    if event.kind == "centipede-sweep":
        if age < 0:
            charge = (now - event.started_at) / (event.impact_at - event.started_at)
            frame = 0 if charge < .20 else 3 if charge < .70 else 5
        else:
            frame = 8 if age < .17 else 11 if age < .36 else 14
        return BossPose(frame, sheet="attack")
    if event.kind == "centipede-guard" and age < .18:
        x, y = event.monster.pos
        side = -1 if event.target[0] < event.origin[0] else 1
        return BossPose(None, (x - side * .09 * (1 - age / .18), y))
    if event.kind == "forest-split" and age < .32:
        progress = age / .32
        return BossPose(None, event.origin, -.2 * progress, 1 - progress)
    if event.kind == "antler-charge":
        return _antler_charge_pose(event, now, 0)
    if event.kind == "warden-fist-break" and age < .26:
        return BossPose(None, event.origin, opacity=1 - age / .26)
    if event.kind in ("forest-root-lash", "warden-slam", "warden-detach", "warden-fist-smash", "spore-cloud"):
        if age >= .65:
            return None
        if age < 0:
            charge = (now - event.started_at) / (event.impact_at - event.started_at)
            frame = min(2, int(3 * charge))
        else:
            frame = 3 if age < .19 else 4 if age < .42 else 5
        if event.kind == "warden-fist-smash":
            return BossPose((0, 3, 6, 8, 11, 15)[frame], sheet="attack")
        if detached and event.kind in ("warden-detach", "warden-slam"):
            return BossPose((0, 3, 6, 8, 11, 15)[frame], sheet="detached_attack")
        return BossPose(frame)
    return None
