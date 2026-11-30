"""Original combat cues for the specialist and supporter voucher."""

from pathlib import Path

from character_sound_recipes_early import _clip, CORD, GLASS, LIQUID, STEEL, WOOD


# Noise spectrum, body resonance, interval between layers, overtones, projectile launch.
MATERIALS = {
    "31-shamare": ((460, 4300), 194, .065, CORD, True),    # soft cloth and thread
    "32-ascalon": ((630, 5500), 278, .023, STEEL, False), # drawn blades
    "33-gladiia": ((300, 3600), 202, .047, LIQUID, False), # heavy surf and spear
    "34-weedy": ((85, 2350), 125, .041, LIQUID, False),    # hydraulic impact
    "35-angelina": ((390, 4100), 386, .081, GLASS, True),  # light, suspended air
    "36-dorothy": ((920, 5500), 314, .025, STEEL, True),   # spring and latch
    "37-ling": ((145, 2870), 166, .088, WOOD, True),       # brushstroke and staff
}


def generate(destination):
    voices = (
        ("hit", 155, .001, .030, .36),
        ("launch", 146, .013, .023, .29),
        ("skill1", 236, .021, .048, .39),
        ("skill2", 363, .005, .074, .45),
    )
    for profile, ((low, high), note, gap, harmonics, has_launch) in MATERIALS.items():
        number = int(profile.split("-", 1)[0])
        for index, (kind, duration, attack, decay, peak) in enumerate(voices):
            if kind == "launch" and not has_launch:
                continue
            _clip(destination, f"{profile}-{kind}", duration, number * 100 + index, peak, (
                (0, low, high, attack, decay, .80),
                (gap * (.48 + index * .20), low * .83, high * .71, .005, decay * .68, .61),
            ), (
                (.009, note * (1.17 - index * .08), note * .61, .005, decay, .31, .022, harmonics),
            ))
    _clip(destination, "36-dorothy-skill2-arm", 160, 3691, .30,
          ((0, 700, 4200, .001, .014, .90), (.044, 940, 3900, .002, .023, .73)),
          ((.042, 377, 189, .002, .024, .22, .018, STEEL),))
    _clip(destination, "37-ling-skill2-summon", 384, 3791, .42,
          ((0, 125, 1630, .052, .089, .83), (.093, 450, 2900, .024, .061, .70)),
          ((.051, 122, 173, .021, .078, .45, .054, WOOD),))
    _clip(destination, "37-ling-skill2-bite", 141, 3792, .33,
          ((0, 240, 3120, .001, .022, .90), (.019, 580, 4040, .002, .026, .62)),
          ((.006, 273, 112, .002, .024, .44, .013, WOOD),))


if __name__ == "__main__":
    generate(Path(__file__).resolve().parents[1] / "game/asset/audio/combat")
