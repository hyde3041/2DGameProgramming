"""Presentation keyframes for each champion's second skill."""

from dataclasses import dataclass
from math import radians, sin, tau

from character_skills import (
    CASTER_PULSE_INTERVALS, CASTER_RELEASE, CHARACTER_SKILLS, ECHO_INTERVAL, ECHO_PULSE_COUNT, ECHO_WINDUP, MEDIC_RELEASE,
    SWORD_RAIN_SECONDS, SWORD_RAIN_WINDUP, SWORD_RAIN_INTERVAL,
)


@dataclass(frozen=True, slots=True)
class SkillPose:
    action: str
    frame: float
    offset_x: int
    offset_y: int
    angle: float


@dataclass(frozen=True, slots=True)
class _Motion:
    seconds: float
    cast: tuple
    attack: tuple = ()
    stance: tuple = ()


# Keyframes are (phase, atlas progress, reach, elevation, lean in degrees).
# Atlas progress .5 is the impact pose. None selects the neutral idle frame.
# Reach/elevation are in native 160px sprite pixels, measured at the feet.
_READY = (0.0, None, 0, 0, 0)
_RETURN = (1.0, None, 0, 0, 0)

THUNDER_CAST_SECONDS = .52
THUNDER_SINGLE_RELEASE = .40
THUNDER_COMBO_RELEASES = (.36, .63)
THUNDER_FOLLOW_THROUGH = .48  # Fraction from the first basic hit to the end of the cycle.
THUNDER_IMPACT_SECONDS = .24
DAWN_CAST_RELEASE = .58
SWORD_DANCE_CAST_RELEASES = (.34, .64)
SWORD_DANCE_FOLLOW_THROUGH = .78
SHIELD_BASH_RELEASE = .37
ECHO_CAST_RELEASE = ECHO_WINDUP / ECHO_INTERVAL

_MOTIONS = {
    "sword-dance": _Motion(.58, (_READY, (.20, .25, -2, 0, -5), (SWORD_DANCE_CAST_RELEASES[0], .69, 4, 1, 7),
                                 (.49, .21, -1, 0, 4), (SWORD_DANCE_CAST_RELEASES[1], .81, 7, 0, 8),
                                 (.84, .94, 1, 0, 2), _RETURN),
                          attack=(_READY, (.34, .26, -3, 0, -6), (.50, .50, 5, 1, 7),
                                  (.65, .77, 6, 0, 5), (.77, .30, -2, 0, -3),
                                  (.50 + SWORD_DANCE_FOLLOW_THROUGH / 2, .83, 3, 0, 4), _RETURN),
                          stance=((0.0, .22, 0, 0, -2),)),
    "shield-bash": _Motion(.55, (_READY, (.22, .34, -4, 0, -5), (SHIELD_BASH_RELEASE, .50, 9, -2, 11),
                                 (.55, .64, 8, -2, 10), (.72, .88, 3, -1, 3), _RETURN)),
    "split-arrows": _Motion(.48, ((0.0, .50, 1, 1, 4), (.16, .59, 2, 1, 5),
                                  (.40, .75, 0, 0, 2), (.78, .93, 0, 0, 0), _RETURN)),
    "weak-point": _Motion(.51, ((0.0, .50, 0, 1, -3), (.15, .57, -7, 3, -10),
                                (.40, .72, -4, 1, -5), (.78, .95, 0, 0, 0), _RETURN)),
    "sanctuary": _Motion(.72, (_READY, (.22, .30, 0, 1, -5), (.47, .43, 0, 5, -1),
                               (.67, .58, 0, 4, 3), (.84, .84, 0, 1, 0), _RETURN)),
    "regeneration-potion": _Motion(.57, (_READY, (.23, .33, -2, 0, -7), (.40, .52, 5, 3, 10),
                                         (.63, .71, 2, 1, 4), _RETURN)),
    "frozen-prison": _Motion(.74, (_READY, (.26, .31, -3, 2, -8), (.48, .39, -3, 5, -9),
                                   (.60, .50, 3, -2, 8), (.77, .69, 2, -1, 5), _RETURN)),
    "paralysis-needle": _Motion(.49, (_READY, (.19, .32, -5, -1, -8), (.37, .50, 10, 0, 12),
                                      (.55, .78, 6, 0, 8), (.71, .89, -2, 0, -4), _RETURN)),
    # White Storm supplies one pulse per live strike instead of one long windup.
    "white-storm": _Motion(1.02, (_READY, (.16, .34, -3, 0, -5), (.36, .50, 9, 1, 10),
                                  (.62, .69, 8, 1, 7), (.83, .87, 3, 0, 3), _RETURN),
                           attack=((0.0, .28, -1, 0, -6), (.50, .71, 11, 1, 13),
                                   (.70, .81, 9, 1, 10), (.86, .93, 4, 0, 5), _RETURN)),
    "field-aid": _Motion(.62, (_READY, (.23, .29, 0, -1, -2), (.42, .51, 3, 1, 5),
                               (.69, .70, 2, 1, 3), _RETURN)),
    "bastion-stance": _Motion(.63, (_READY, (.26, .30, -2, 2, -7), (.51, .59, 2, -2, 8),
                                    (.78, .34, 1, -1, 4), (1.0, .33, 0, 0, 3)),
                              stance=((0.0, .33, 0, 0, 3),)),
    "ember-burst": _Motion(.66, (_READY, (.25, .26, -3, -1, -8), (.42, .39, -2, -2, -7),
                                  (.56, .55, 4, 5, 11), (.71, .77, 1, 2, 5), _RETURN)),
    "gravity-pull": _Motion(.72, (_READY, (.20, .39, 5, 2, 9), (.40, .53, 7, 1, 10),
                                   (.58, .70, -7, 1, -11), (.78, .88, -4, 0, -7), _RETURN)),
    "stone-shell": _Motion(.61, (_READY, (.30, .40, -2, 2, -3), (.56, .54, 0, -2, 4),
                                  (.80, .43, -1, -1, 3), (1.0, .32, 0, 0, 2)),
                            attack=((0.0, .32, 0, 0, 2), (.50, .55, -5, -2, -9),
                                    (.73, .72, -3, 1, -5), _RETURN),
                            stance=((0.0, .32, 0, 0, 2),)),
    "thunder-reprisal": _Motion(.60, (_READY, (.26, .39, -4, 2, -7), (.48, .56, 5, 3, 9),
                                       (.70, .40, 0, 0, 0), (1.0, .29, 0, 0, -2)),
                                attack=(_READY, (.33, .38, -4, 0, -9), (.50, .58, 10, 2, 12),
                                        (.72, .77, 8, 1, 10), (.88, .93, 3, 0, 4), _RETURN),
                                stance=((0.0, .29, 0, 0, -2),)),
    "rune-ward": _Motion(.73, (_READY, (.23, .29, -1, 2, -5), (.45, .40, 1, 5, -2),
                               (.64, .54, 2, 2, 4), (.82, .39, 0, 0, 1),
                               (1.0, .31, 0, 0, 0)),
                         stance=((0.0, .31, 0, 0, 0),)),
    "sun-wheel": _Motion(.66, (_READY, (.23, .34, -3, 3, -9), (.46, .48, 5, 3, 10),
                               (.61, .68, 7, -2, 10), (.80, .92, 2, 0, 5), _RETURN),
                         attack=(_READY, (.25, .26, -4, 1, -8), (.43, .37, -2, 3, -8),
                                 (.50, .50, 7, -2, 11), (.72, .76, 8, -2, 12),
                                 (.85, .91, 4, -1, 6), _RETURN),
                         stance=((0.0, .24, 0, 0, -3),)),
    "sword-rain": _Motion(SWORD_RAIN_SECONDS, (
        _READY, (.20, .33, -2, 3, -8), (SWORD_RAIN_WINDUP / SWORD_RAIN_SECONDS, .5, 3, 2, 4),
        (.57, .35, 0, 4, -4), ((SWORD_RAIN_WINDUP + SWORD_RAIN_INTERVAL) / SWORD_RAIN_SECONDS, .70, 4, 1, 7),
        _RETURN)),
    "ash-judgment": _Motion(.65, (_READY, (.22, .30, -3, 0, -8), (.40, .41, -3, 3, -6),
                                   (.55, .62, 6, 2, 9), (.78, .83, 1, 0, 4), _RETURN),
                            attack=(_READY, (.26, .19, -3, 0, -6), (.39, .40, -4, 2, -6),
                                    (.50, .50, 8, 1, 11), (.67, .65, 10, 0, 10),
                                    (.86, .87, 3, 0, 4), _RETURN),
                            stance=((0.0, .29, 0, 0, -3),)),
    "flame-twilight": _Motion(.84, (_READY, (.20, .24, -2, 2, -6), (.40, .39, -3, 5, -9),
                                     (.61, .57, 4, 6, 7), (.80, .87, 6, 1, 8), _RETURN),
                              attack=(_READY, (.27, .23, -3, 0, -7), (.43, .38, -4, 4, -10),
                                      (.50, .50, 4, 5, 7), (.68, .77, 10, 0, 12),
                                      (.88, .91, 4, -1, 5), _RETURN),
                              stance=((0.0, .31, 0, 0, -4),)),
    "dawn-cleave": _Motion(.75, (_READY, (.22, .28, -2, 0, -6), (.43, .37, -6, 0, -11),
                                  (DAWN_CAST_RELEASE, .52, 10, 1, 13), (.79, .82, 8, 0, 10), _RETURN),
                           attack=(_READY, (.26, .23, -4, 0, -7), (.43, .34, -7, 0, -13),
                                   (.50, .50, 9, 1, 13), (.74, .84, 10, 0, 11),
                                   (.91, .96, 4, 0, 4), _RETURN),
                           stance=((0.0, .33, 0, 0, -5),)),
    "thunder-forms": _Motion(THUNDER_CAST_SECONDS, (_READY, (.18, .31, -4, 0, -9),
                                    (THUNDER_COMBO_RELEASES[0], .53, 8, 3, 12),
                                    (.48, .31, -2, 1, -6), (THUNDER_COMBO_RELEASES[1], .50, 10, 5, 11),
                                    (.78, .89, 4, 0, 5), _RETURN),
                             attack=(_READY, (.26, .27, -3, 0, -8), (.50, .50, 7, 1, 11),
                                     (.61, .31, -3, 1, -7), (.50 + THUNDER_FOLLOW_THROUGH / 2, .50, 10, 5, 11),
                                     (.86, .89, 3, 0, 4), _RETURN)),
    "echo-wave": _Motion(ECHO_INTERVAL * ECHO_PULSE_COUNT, (
        _READY, (.25, .36, -4, 3, -7), (ECHO_CAST_RELEASE, .50, 6, 4, 8),
        (.69, .65, 5, 1, 5), (.86, .85, 2, 0, 2), _RETURN,
    )),
    "dream-seed": _Motion(.53, ((0.0, .37, 0, 0, -3), (.18, .50, 3, 4, 6),
                                (.42, .64, 2, 5, 4), (.71, .84, 1, 1, 1), _RETURN)),
}

# Reach, lift and tilt of the specialist's release, measured at the foot pivot.
_PULSED_SPECIALISTS = {"shadow-corrosion", "tidal-vortex", "antigravity-field"}
for _id, _seconds, _reach, _lift, _lean in (
    ("curse-doll", .55, 4, 2, 5), ("shadow-corrosion", .58, 8, -1, 10),
    ("tidal-vortex", .69, 6, 3, 8), ("nitrogen-cannon", .63, -5, 1, -7),
    ("antigravity-field", .69, 1, 5, 5), ("resonance-trap", .52, 5, -1, 7),
    ("dragon-confluence", .76, 6, 4, 8),
):
    _release = .25 / _seconds
    _attack = ()
    if _id in _PULSED_SPECIALISTS:
        # Each repeated pulse begins on its damage event and flows into recovery.
        _attack = ((0, .5, _reach, _lift, _lean), (.50, .58, _reach, _lift, _lean),
                   (.75, .78, 2, 0, 2), _RETURN)
    _MOTIONS[_id] = _Motion(_seconds, (
        _READY, (.19, .29, -2, 1, -4), (_release, .50, _reach, _lift, _lean),
        (.64, .68, _reach*.65, _lift*.65, _lean*.65), (.84, .84, 1, 0, 1), _RETURN,
    ), attack=_attack)

# Each medic releases its tool on the first treatment tick, then repeats a shorter recovery.
for _id, _seconds, _gather, _send in (
    ("lavender-fragrance", .79, (-2,1,-4), (3,4,5)),
    ("enkephalin", .65, (-3,2,-6), (5,3,7)),
    ("unstable-plasma", .62, (-1,0,-2), (5,1,8)),
    ("creed-field", .84, (-2,-1,-3), (2,3,4)),
    ("undying-beacon", .76, (-2,1,-3), (2,5,4)),
    ("sanctuary-lantern", .87, (-2,2,-4), (3,5,5)),
    ("life-ember", .72, (-4,1,-8), (6,2,9)),
):
    _release = MEDIC_RELEASE / _seconds
    _raise = (_READY, (_release*.54,.24,*_gather), (_release,.50,*_send))
    if _id == "unstable-plasma":
        _raise = ((0,.50,*_send),)
    _follow = ((.64,.67,*_send), (.84,.83,1,0,1), _RETURN)
    _MOTIONS[_id] = _Motion(_seconds, _raise + _follow,
                            attack=((0,.50,*_send), (.5,.55,*_send), (.74,.78,2,0,2), _RETURN))

# Each cycle reaches the registered attack cel on the damage (or drone launch) tick.
# Snipers release their signature equipment on activation. Shape the follow-through
# around the weight of each weapon, keeping the first cel on its registered muzzle.
for _id, _seconds, _reach, _lift, _lean in (
    ("overpressure-burst", .48, -5, 4, -10), ("flexible-camouflage", .42, -2, -3, -4),
    ("crossfire-burst", .54, -4, 2, -7), ("fixed-barrage", .68, -8, 5, -12),
    ("crescent-orbit", .70, 4, 4, 8), ("tactical-walls", .72, 2, 6, 9),
    ("hunting-mark", .59, -5, 3, -6),
):
    _release = ((0, .50, 0, 0, 0), (.17, .57, _reach, _lift, _lean),
                (.48, .72, _reach*.66, _lift*.70, _lean*.75), (.78, .89, 0, 0, 0), _RETURN)
    _MOTIONS[_id] = _Motion(_seconds, _release, attack=_release)

_CASTER_SWINGS = {
    # windup reach, lift and lean; release reach, lift and lean
    "oracle-field":  ((-2, 4, -6), (4, 3, 7)),   # open a fan of cards
    "cinder-lane":   ((-3, 0, -4), (6, -2, 8)),  # brace the furnace
    "tempest-chain": ((-3, 5, -8), (5, 1, 9)),   # snap the conductor forward
    "beacon-swarm":  ((-1, 1, -3), (2, 4, 4)),   # lift and open the release hand
    "elegy-chorus":  ((-2, 3, -7), (4, 1, 6)),   # draw the stroke of a quill
}
for _skills in CHARACTER_SKILLS.values():
    _skill = _skills[-1]
    _skill_id = _skill.id
    if _skill_id not in _CASTER_SWINGS:
        continue
    _interval = CASTER_PULSE_INTERVALS[_skill_id]
    _release = CASTER_RELEASE / _interval
    _windup, _contact = _CASTER_SWINGS[_skill_id]
    _MOTIONS[_skill_id] = _Motion(_skill.hit_count * _interval, (
        _READY, (_release*.62, .34, *_windup), (_release, .50, *_contact),
        (_release + (1-_release)*.34, .67, *_contact), (.94, .88, 1, 0, 1), _RETURN,
    ))


def skill_motion_style(skill_id: str) -> str | None:
    """Identify a configured second skill without affecting slot-one casts."""
    return skill_id if skill_id in _MOTIONS else None


def skill_cast_duration(style: str) -> float:
    return _MOTIONS[style].seconds


def echo_cast_phase(phase: float) -> float:
    """Read the current pulse's preparation and follow-through from the cast clock."""
    return (phase * ECHO_PULSE_COUNT) % 1


def caster_cast_phase(skill_id, phase):
    """Get the current hand gesture in a sequence of counted casts."""
    return phase * _MOTIONS[skill_id].seconds / CASTER_PULSE_INTERVALS[skill_id] % 1


def _lerp(first, last, weight):
    return first + (last - first) * weight


def _sample_keys(keys, phase):
    for left, right in zip(keys, keys[1:]):
        if phase < right[0]:
            amount = (phase - left[0]) / (right[0] - left[0])
            # Ease into the hold, then release briskly without blending the artwork.
            amount *= amount * (3 - 2 * amount)
            position = tuple(_lerp(a, b, amount) for a, b in zip(left[2:], right[2:]))
            a, b = left[1], right[1]
            frame = _lerp(a, b, amount) if a is not None and b is not None else (a if amount < .5 else b)
            return frame, *position
    return keys[-1][1:]


def _align_contact(phase, hit_phase, contact):
    return (phase / hit_phase * contact if phase <= hit_phase else
            _lerp(contact, 1.0, (phase - hit_phase) / (1.0 - hit_phase)))


def sample_skill_pose(style: str, phase: float, *, mode: str = "cast", direction: str = "down",
                      hit_phase: float = .45, release_phase: float | None = None,
                      alternate: bool = False) -> SkillPose | None:
    """Sample a whole, unscaled pose for the given stage of a second skill."""
    motion = _MOTIONS.get(style)
    if motion is None:
        return None
    phase = max(0.0, min(1.0, phase))
    hit_phase = max(.001, min(.999, hit_phase))
    keys = motion.cast
    if mode == "attack":
        keys = motion.attack
        release = hit_phase if release_phase is None else max(.001, min(.999, release_phase))
        phase = _align_contact(phase, release, .50)
    elif mode == "stance":
        keys = motion.stance
    elif style == "echo-wave":
        phase = echo_cast_phase(phase)
    elif style in _CASTER_SWINGS:
        phase = caster_cast_phase(style, phase)
    elif style == "thunder-forms":
        if not alternate:
            keys = (_READY, (.20, .32, -4, 0, -9), (THUNDER_SINGLE_RELEASE, .53, 10, 3, 12),
                    (.64, .73, 8, 1, 10), (.81, .90, 4, 0, 5), _RETURN)
        alternate = False
    if not keys:
        return None

    frame, reach, lift, lean = _sample_keys(keys, phase)
    if mode == "stance":
        lean += sin(phase * tau)

    # Tilt and push in the side's own attack direction after mirroring its sprite.
    # Front/back thrust reads vertically, with a small lateral follow-through.
    if direction in ("left", "right"):
        sign = -1 if direction == "left" else 1
        if alternate:
            lift += max(0, reach) * .2
            lean *= .7
        x, y, lean = sign * reach, lift, sign * -lean
    else:
        sign = -1 if direction == "down" else 1
        hand = -sign if alternate else sign
        x, y, lean = hand * reach * .36, lift + sign * reach * .38, hand * lean * .75
    if frame is None:
        return SkillPose("idle", 0.0, round(x), round(y), radians(lean))
    # Use this champion's own impact pose for the shared contact marker.
    frame = _align_contact(frame, .5, hit_phase)
    return SkillPose("attack", frame, round(x), round(y), radians(lean))
