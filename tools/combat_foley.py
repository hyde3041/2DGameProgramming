"""Layer recorded movement and contact sounds into the game's combat cues."""

from functools import lru_cache
from math import exp, tau
from pathlib import Path
from struct import unpack
import wave


_SAMPLES = Path(__file__).with_name("foley") / "samples"
_RATE = 44_100

# Contact recording, movement recording and playback speed for each weapon.
_WEAPONS = {
    0: ("punch-medium", "swish-rough", 1.04),
    1: ("wood-heavy", "swish-heavy", .91),
    2: ("cardboard-knock", "swish-flick", 1.10),
    3: ("wood-hit", "swish-rough", 1.10),
    4: ("soft-impact", "swish-light", 1.02),
    5: ("cardboard-crunch", "swish-flick", 1.09),
    6: ("cardboard-crunch", "swish-wide", 1.17),
    7: ("cardboard-dry", "swish-flick", 1.15),
    9: ("soft-impact", "swish-flick", 1.15),
    10: ("punch-heavy", "swish-wide", .98),
    11: ("wood-snap", "swish-rough", 1.05),
    12: ("wood-heavy", "swish-wide", .82),
    13: ("cardboard-thump", "swish-heavy", .92),
    14: ("soft-impact", "swish-heavy", .86),
    15: ("stone-impact", "cardboard-crunch", .82),
    16: ("wood-hit", "swish-flick", 1.07),
    17: ("wood-heavy", "swish-wide", 1.04),
    18: ("punch-heavy", "swish-heavy", .84),
    19: ("steel-scrape", "swish-light", 1.21),
    20: ("punch-heavy", "swish-rough", .97),
    21: ("soft-impact", "swish-wide", .94),
    22: ("punch-medium", "swish-wide", .97),
    23: ("punch-medium", "swish-heavy", .90),
    24: ("wood-heavy", "swish-wide", .96),
    25: ("soft-impact", "swish-light", 1.12),
    26: ("cardboard-dry", "swish-flick", 1.23),
    27: ("wood-heavy", "swish-rough", .79),
    28: ("wood-snap", "swish-wide", 1.18),
    29: ("latch", "swish-light", 1.28),
    30: ("cardboard-crunch", "swish-heavy", .89),
    31: ("cardboard-crunch", "swish-light", 1.15),
    32: ("steel-scrape", "swish-flick", 1.18),
    33: ("metal-plate", "swish-wide", 1.03),
    34: ("punch-heavy", "swish-rough", .82),
    35: ("soft-impact", "swish-wide", 1.14),
    36: ("latch", "swish-flick", 1.21),
    37: ("wood-hit", "swish-heavy", .88),
    38: ("cardboard-dry", "swish-light", .90),
    39: ("cardboard-knock", "swish-flick", 1.17),
    40: ("glass-impact", "swish-rough", .85),
    41: ("steel-scrape", "swish-wide", .76),
    42: ("latch", "swish-light", .93),
    43: ("soft-impact", "swish-flick", .79),
    44: ("cardboard-crunch", "swish-rough", 1.10),
    45: ("wood-snap", "latch", 1.24),
    46: ("cardboard-dry", "swish-light", 1.27),
    47: ("latch", "swish-flick", .98),
    48: ("punch-heavy", "swish-heavy", .74),
    49: ("steel-scrape", "swish-wide", 1.17),
    50: ("stone-impact", "metal-thud-2", .83),
    51: ("wood-heavy", "swish-rough", .89),
}

_HEAVY_CONTACTS = {
    0: "soft-impact",
    1: "punch-heavy",
    7: "cardboard-knock",
    13: "wood-heavy",
    18: "wood-heavy",
    22: "punch-heavy",
}

_METAL_EDGES = {0, 1, 9, 12, 16, 18, 20, 21, 22}
_MYSTIC_SKILLS = {6, 10, 14, 17, 24, 25, 26, 27, 28, 29, 30, 31, 35, 37}

# name, gain, playback speed, onset, length, low-pass cutoff. Short cuts of
# recorded materials give each sustained spell a recognizable physical accent.
_SKILL_ACCENTS = {
    "19-chainbreaker-skill2": (("metal-light", .44, .91, .014, .09, 3600),
                               ("swish-wide", .37, 1.24, .039, .13, 3100)),
    "26-oracle-mage-skill2": (("cardboard-dry", .45, 1.4, .028, .045, 3800),
                              ("swish-flick", .36, .97, .074, .09, 3500)),
    "27-cinder-mage-skill2": (("swish-heavy", .63, .64, .030, .23, 2100),
                              ("cardboard-crunch", .48, .76, .072, .14, 3900)),
    "28-tempest-mage-skill2": (("wood-snap", .62, 1.33, .013, .045, 4900),
                               ("wood-snap", .41, 1.18, .046, .042, 4200),
                               ("metal-thud-2", .33, .70, .061, .12, 1600)),
    "29-beacon-mage-skill2-launch": (("swish-light", .53, 1.28, .018, .086, 3600),
                                     ("swish-flick", .39, 1.50, .051, .072, 3900)),
    "29-beacon-mage-skill2": (("soft-impact", .67, .86, .005, .10, 2700),
                              ("metal-light", .18, 1.07, .042, .07, 3100)),
    "30-elegy-mage-skill2": (("steel-scrape", .31, .80, .020, .15, 2700),
                             ("cardboard-dry", .40, 1.22, .092, .07, 3100)),
    "30-elegy-mage-dispel": (("swish-light", .68, .68, .006, .18, 2400),
                             ("cardboard-knock", .33, 1.22, .112, .06, 2150)),
    "31-shamare-skill2": (("cardboard-crunch", .64, .78, .021, .11, 2500),
                          ("wood-snap", .29, 1.41, .087, .05, 3100)),
    "32-ascalon-skill2": (("steel-scrape", .41, .70, .010, .18, 2900),
                          ("swish-rough", .67, .73, .093, .20, 1950)),
    "33-gladiia-skill2": (("swish-heavy", .67, .67, .015, .20, 2100),
                          ("metal-light", .35, 1.22, .115, .07, 3400)),
    "34-weedy-skill2": (("metal-thud-2", .68, .62, .005, .14, 1450),
                        ("swish-wide", .78, .64, .055, .21, 3000)),
    "35-angelina-skill2": (("swish-light", .60, .73, .016, .18, 3200),
                           ("glass-impact", .23, .86, .076, .09, 2600)),
    "36-dorothy-skill2": (("latch", .64, 1.41, .004, .04, 4500),
                          ("cardboard-thump", .80, .75, .063, .12, 2100)),
    "37-ling-skill2": (("wood-heavy", .70, .60, .032, .19, 1750),
                       ("swish-heavy", .85, .72, .083, .21, 2100)),
}

_HEALS = {
    "4-cleric-basic-heal", "4-cleric-skill1", "4-cleric-skill2",
    "5-herbalist-basic-heal", "5-herbalist-skill1", "5-herbalist-skill2",
    "11-field-medic-skill2",
}


def _mix_base(accents, level):
    gain = level / max(map(abs, accents))
    return [sample * gain for sample in accents]


@lru_cache
def _recording(name):
    with wave.open(str(_SAMPLES / f"{name}.wav"), "rb") as source:
        if (source.getnchannels(), source.getsampwidth(), source.getframerate()) != (1, 2, _RATE):
            raise ValueError(f"{name} must be a 44.1 kHz mono PCM16 recording")
        count = source.getnframes()
        values = unpack(f"<{count}h", source.readframes(count))
    peak = max(map(abs, values))
    return tuple(value / peak for value in values)


def _layer(track, name, level, speed, *, at=0.0, limit=.12, lowpass=4800):
    recording = _recording(name)
    start = round(at * _RATE)
    count = min(round(limit * _RATE), len(track) - start, int((len(recording) - 1) / speed))
    fade = round(.008 * _RATE)
    smoothing = 1 - exp(-tau * lowpass / _RATE)
    filtered = 0.0
    for frame in range(count):
        position = frame * speed
        index = int(position)
        left, right = recording[index], recording[index + 1]
        sample = left + (right - left) * (position - index)
        filtered += smoothing * (sample - filtered)
        track[start + frame] += filtered * level * min(1.0, (count - frame) / fade)


def mix_character_foley(key, texture, resonance):
    """Use real recordings and unpitched textures for ordinary weapons and launches."""
    number = int(key.split("-", 1)[0])
    contact, motion, speed = _WEAPONS[number]
    skill = "-skill" in key
    track = _mix_base(texture, .12 if skill else .09)
    for name, gain, rate, onset, duration, cutoff in _SKILL_ACCENTS.get(key, ()):
        _layer(track, name, gain, rate, at=onset, limit=duration, lowpass=cutoff)

    if key == "25-dream-mage-skill2-seed":
        _layer(track, "swish-light", .68, .78, limit=.17, lowpass=2550)
        _layer(track, "glass-impact", .24, .80, at=.034, limit=.062, lowpass=2700)
        return track

    if number >= 45:
        # Keep the metal, wood, and stone transients at the front of the mix.
        launch = key.endswith("-launch")
        strong = key.endswith("skill2")
        _layer(track, motion if launch else contact, .79, speed,
               limit=.15 if strong else .09, lowpass=4300 if launch else 3400)
        _layer(track, contact if launch else motion, .39, speed*.87, at=.021, limit=.075, lowpass=2400)
        if strong:
            _layer(track, contact, .30, speed*.73, at=.074, limit=.12, lowpass=2200)
        return track

    if number >= 38:
        # The package, vial, scabbard and lantern each retain their own recorded contact.
        strong = key.endswith(("skill2", "-burst", "-cleanse"))
        moving = key.endswith(("basic-heal", "-launch")) or strong
        _layer(track, motion, .54 if moving else .27, speed, limit=.19 if strong else .10,
               lowpass=2900 if moving else 2200)
        _layer(track, contact, .30 if moving else .56, speed * (1.12 if moving else .87),
               at=.024 if moving else .004, limit=.073, lowpass=2300)
        if strong:
            _layer(track, motion, .31, speed * .71, at=.089, limit=.15, lowpass=1750)
        for frame, sample in enumerate(_mix_base(resonance, .045)):
            track[frame] += sample
        return track

    if key.endswith("-launch"):
        if number == 2:
            _layer(track, "wood-snap", .64, 1.14, limit=.040, lowpass=3600)
            if skill:
                _layer(track, "cardboard-knock", .24, 1.36, at=.010, limit=.033, lowpass=3000)
                _layer(track, "wood-snap", .30, 1.23, at=.029, limit=.035, lowpass=3500)
        elif number == 3:
            _layer(track, "wood-hit", .67, 1.16, limit=.049, lowpass=3500)
            _layer(track, "latch", .10, 1.12, at=.004, limit=.03, lowpass=2150)
            if skill:
                _layer(track, "wood-snap", .28, 1.20, at=.020, limit=.038, lowpass=3400)
        else:
            _layer(track, contact, .31, speed * 1.06, limit=.049, lowpass=2300)
        _layer(track, motion, .60, speed * 1.07, limit=.093)
        return track

    if key in _HEALS:
        _layer(track, motion, .69, speed * .80, limit=.16, lowpass=3100)
        _layer(track, "swish-wide", .32, speed * .69, at=.019, limit=.14, lowpass=1550)
        _layer(track, "cardboard-crunch", .19, 1.51, at=.021, limit=.042, lowpass=2500)
        return track

    if skill and number in _MYSTIC_SKILLS:
        # A small resonance belongs to the spell, under the recorded attack.
        for frame, sample in enumerate(_mix_base(resonance, .035)):
            track[frame] += sample

    if key.endswith("-follow-up"):
        contact, motion, speed = "punch-heavy", "swish-wide", .79
    elif number == 23 and key.endswith("-skill2"):
        speed = 1.24

    strong = key.endswith(("-skill2", "-follow-up"))
    if strong:
        contact = _HEAVY_CONTACTS.get(number, contact)
    movement_level = .61 if strong else .53 if skill else .42
    _layer(track, contact, .76, speed * (.94 if strong else 1),
           at=.007 if strong else .003, limit=.12 if strong else .085, lowpass=3300)
    _layer(track, motion, movement_level, speed * (.96 if strong else 1.07), limit=.14)
    if number in _METAL_EDGES:
        _layer(track, "metal-thud-3", .11, speed, at=.009, limit=.044, lowpass=2250)
    if key == "6-frost-mage-skill2":
        _layer(track, "glass-impact", .12, 1.05, at=.016, limit=.049, lowpass=2600)
    if key == "24-ripple-mage-skill2":
        _layer(track, "swish-wide", .49, .79, at=.036, limit=.20, lowpass=2900)
    if key == "25-dream-mage-skill2":
        _layer(track, "glass-impact", .26, .94, at=.017, limit=.08, lowpass=3000)
        _layer(track, "swish-flick", .28, 1.07, at=.048, limit=.10, lowpass=2300)
    if number == 7:
        _layer(track, "punch-medium", .40, 1.18, at=.004, limit=.062, lowpass=2550)
    return track


def mix_action_foley(action, accents):
    track = _mix_base(accents, .045)
    if action == "ui-click":
        _layer(track, "soft-impact", .67, 1.15, limit=.034, lowpass=2800)
    elif action == "reward-pickup":
        _layer(track, "swish-light", .24, 1.10, limit=.115, lowpass=2650)
        _layer(track, "soft-impact", .22, .96, at=.027, limit=.073, lowpass=1600)
        _layer(track, "metal-light", .63, 1.32, at=.036, limit=.096, lowpass=4100)
        _layer(track, "metal-light", .34, 1.47, at=.083, limit=.092, lowpass=3500)
    elif action == "deploy":
        _layer(track, "wood-hit", .63, 1.00, at=.012, limit=.092, lowpass=2900)
        _layer(track, "cardboard-thump", .36, 1.03, at=.044, limit=.077, lowpass=2200)
        _layer(track, "swish-rough", .46, .96, limit=.13, lowpass=4200)
    elif action == "retreat":
        _layer(track, "swish-light", .72, .83, limit=.18, lowpass=4700)
        _layer(track, "cardboard-dry", .42, .93, at=.048, limit=.06, lowpass=3200)
        _layer(track, "swish-wide", .39, .71, at=.139, limit=.18, lowpass=2900)
    elif action == "defense-lost":
        _layer(track, "punch-heavy", .88, .79, limit=.19, lowpass=2200)
        _layer(track, "stone-impact", .48, .90, at=.028, limit=.12, lowpass=3000)
        _layer(track, "wood-heavy", .58, .68, at=.177, limit=.24, lowpass=1700)
    return track
