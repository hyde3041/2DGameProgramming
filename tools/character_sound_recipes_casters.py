"""Recorded movement, material impacts, and quiet resonances for expedition casters."""

from pathlib import Path

from character_sound_recipes_early import _clip


WOOD = (1, .22, .06)
FIBER = (1, .08, .03)


def generate_expedition(destination):
    # Noise bands, natural resonance and time between successive gestures.
    materials = {
        "26-oracle-mage": ((720, 5200), 432, .036),  # riffling cards
        "27-cinder-mage": ((110, 2300), 153, .069),  # low furnace breath
        "28-tempest-mage": ((850, 6100), 283, .022), # closely spaced snaps
        "29-beacon-mage": ((430, 4050), 532, .041),  # moth-wing flutter
        "30-elegy-mage": ((290, 3190), 240, .055),   # reed and paper
    }
    # Launch, contact, focus, and awakened strike have different transients and envelopes.
    voices = (("launch", .14, .29, .009, .025, .83),
              ("hit", .16, .36, .001, .031, 1.20),
              ("skill1", .26, .39, .023, .045, .78),
              ("skill2", .35, .46, .004, .064, 1.08))
    for profile, ((low, high), note, gap) in materials.items():
        index = int(profile.split("-", 1)[0])
        for i, (kind, seconds, peak, attack, decay, pitch) in enumerate(voices):
            _clip(destination, f"{profile}-{kind}", round(seconds * 1000), index*100+i, peak, (
                (0, low, high, attack, decay, .83),
                (gap*(.65+i*.19), low*1.29, high*.82, .003, decay*.78, .53),
            ), (
                (.008, note*pitch, note*.59, .004, decay*.86, .33, .025, FIBER),
            ))
    _clip(destination, "29-beacon-mage-skill2-launch", 175, 2914, .33, (
        (0, 880, 4500, .012, .023, .72), (.030, 940, 5720, .005, .022, .63),
        (.056, 650, 3970, .007, .027, .42),
    ), ((.020, 552, 294, .003, .034, .35, .017, FIBER),))
    _clip(destination, "30-elegy-mage-dispel", 260, 3015, .39, (
        (0, 260, 2780, .037, .036, .77), (.109, 370, 3200, .002, .031, .62),
    ), ((.082, 215, 126, .003, .052, .34, .027, WOOD),))


def generate(destination):
    generate_expedition(destination)
    ripple = "24-ripple-mage"
    dream = "25-dream-mage"
    _clip(destination, f"{ripple}-launch", 130, 2401, .29, (
        (0, 220, 2600, .006, .028, .68), (.013, 750, 4300, .003, .021, .37),
    ), (
        (.010, 377, 185, .003, .029, .51, .019, WOOD),
    ))
    _clip(destination, f"{ripple}-hit", 138, 2402, .35, (
        (0, 170, 3150, .001, .031, .80), (.022, 450, 1800, .006, .024, .47),
    ), (
        (.003, 245, 106, .002, .031, .54, .016, WOOD),
    ))
    _clip(destination, f"{ripple}-skill1", 245, 2403, .40, (
        (0, 195, 1820, .023, .043, .66), (.055, 490, 3550, .002, .034, .57),
    ), (
        (.028, 304, 202, .008, .052, .52, .040, WOOD),
    ))
    _clip(destination, f"{ripple}-skill2", 320, 2404, .44, (
        (0, 125, 2150, .009, .052, .88), (.049, 255, 3150, .006, .044, .51),
        (.102, 420, 2700, .020, .039, .29),
    ), (
        (.003, 233, 87, .006, .064, .57, .032, WOOD),
    ))
    _clip(destination, f"{dream}-launch", 129, 2501, .28, (
        (0, 490, 4250, .008, .022, .57), (.025, 880, 5100, .005, .019, .33),
    ), (
        (.018, 645, 418, .003, .024, .40, .020, FIBER),
    ))
    _clip(destination, f"{dream}-hit", 131, 2502, .34, (
        (0, 310, 3850, .001, .021, .76), (.016, 1210, 4760, .002, .014, .39),
    ), (
        (.009, 492, 217, .001, .028, .46, .012, FIBER),
    ))
    _clip(destination, f"{dream}-skill1", 216, 2503, .38, (
        (0, 370, 2850, .027, .034, .72), (.057, 780, 4950, .004, .024, .37),
    ), (
        (.035, 503, 296, .009, .043, .59, .027, FIBER),
    ))
    _clip(destination, f"{dream}-skill2-seed", 205, 2504, .33, (
        (0, 320, 3280, .020, .042, .64), (.048, 930, 4190, .004, .027, .36),
    ), (
        (.027, 571, 377, .007, .046, .44, .030, FIBER),
    ))
    _clip(destination, f"{dream}-skill2", 309, 2505, .44, (
        (0, 206, 3650, .002, .037, .91), (.033, 840, 4990, .005, .041, .49),
        (.099, 500, 4070, .013, .042, .30),
    ), (
        (.008, 364, 158, .002, .056, .55, .022, FIBER),
    ))


if __name__ == "__main__":
    generate(Path(__file__).resolve().parents[1] / "game/asset/audio/combat")
