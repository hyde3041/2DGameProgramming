"""Recorded latches, bowstrings, sliding steel and artillery impacts for the sniper roster."""

from pathlib import Path

from character_sound_recipes_early import _clip


# Noise bands and attack rhythms are shaped around each weapon's recordings in combat_foley.
WEAPONS = {
    "45-pinecone": ((480, 4500), (.000, .012, .033)),
    "46-april": ((1120, 5600), (.000, .041)),
    "47-pozemka": ((680, 4750), (.000, .019, .057)),
    "48-fiammetta": ((100, 2200), (.000, .058, .097)),
    "49-precis": ((680, 3450), (.000, .038, .082)),
    "50-rosmontis": ((115, 1450), (.000, .028, .079)),
    "51-typhon": ((260, 2950), (.000, .048, .094)),
}
LAUNCHERS = {"46-april", "47-pozemka", "48-fiammetta", "50-rosmontis", "51-typhon"}


def generate(destination):
    for profile, ((low, high), beats) in WEAPONS.items():
        cues = [("hit", 160, .38), ("skill1", 235, .44), ("skill2", 320, .50)]
        if profile in LAUNCHERS:
            cues.append(("launch", 153, .32))
        if profile in {"47-pozemka", "48-fiammetta", "49-precis", "51-typhon"}:
            cues.append(("skill2-launch", 215, .40))
        for index, (cue, duration, peak) in enumerate(cues):
            length = (.025, .040, .060, .021, .038)[index]
            noise = tuple((at * (1 + index * .12), low, high / (1 + beat * .18),
                           .002 + .003 * beat, length, 1 / (1 + beat * .50))
                          for beat, at in enumerate(beats[:2] if cue == "launch" else beats))
            _clip(destination, profile + "-" + cue, duration, int(profile[:2])*100 + index, peak, noise, ())


if __name__ == "__main__":
    generate(Path(__file__).resolve().parents[1] / "game/asset/audio/combat")
