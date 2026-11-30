"""Mix the seven healers' recorded equipment sounds with their spell texture."""

from pathlib import Path

from character_sound_recipes_early import _clip, AIR, CORD, GLASS, LIQUID, STEEL, WOOD


# Each set has its own air spectrum, resonance and rhythm. The foley mixer supplies the contact.
MATERIALS = {
    "38-perfumer": ((700, 4500), 283, (.026, .103), AIR),
    "39-ptilopsis": ((440, 3100), 336, (.012, .058), WOOD),
    "40-warfarin": ((310, 2200), 214, (.042, .094), LIQUID),
    "41-shining": ((470, 3950), 187, (.056, .117), STEEL),
    "42-lumen": ((260, 3200), 318, (.035, .132), GLASS),
    "43-nightingale": ((820, 4700), 305, (.061, .096), CORD),
    "44-reed-flame": ((180, 3750), 148, (.018, .075), WOOD),
}


def generate(destination):
    for profile, ((low, high), pitch, (early, late), body) in MATERIALS.items():
        for index, (cue, duration, attack, decay, peak) in enumerate((
            ("basic-heal", 195, .012, .027, .32),
            ("skill1", 235, .007, .036, .36),
            ("skill2", 315, .024, .059, .43),
        )):
            _clip(destination, f"{profile}-{cue}", duration, int(profile[:2])*100 + index, peak, (
                (0, low, high, attack, decay, .93),
                (early, low*.77, high*.70, .008, decay*.65, .58),
                (late, low*.93, high*.55, .010, decay*.59, .26 + index*.13),
            ), (
                (early, pitch, pitch*(.78+index*.12), .012, decay, .23, .028, body),
            ))
    _clip(destination, "44-reed-flame-launch", 165, 4470, .31,
          ((0, 330, 4400, .015, .036, 1.0), (.038, 370, 2900, .006, .024, .42)),
          ((.007, 181, 261, .011, .026, .26, .018, AIR),))
    _clip(destination, "44-reed-flame-hit", 140, 4471, .39,
          ((0, 160, 2800, .002, .027, 1.0), (.013, 920, 4500, .004, .032, .83)),
          ((.001, 257, 124, .002, .029, .39, .014, WOOD),))
    _clip(destination, "44-reed-flame-skill2-burst", 344, 4472, .46,
          ((0, 110, 2300, .003, .074, .90), (.041, 920, 3800, .014, .048, .71)),
          ((.007, 139, 82, .003, .060, .51, .037, WOOD),))
    _clip(destination, "44-reed-flame-skill2-burn", 192, 4473, .31,
          ((0, 350, 3100, .009, .039, .82), (.052, 840, 4200, .002, .016, .67)),
          ((.021, 119, 91, .006, .027, .24, .024, WOOD),))
    _clip(destination, "42-lumen-skill2-cleanse", 278, 4272, .39,
          ((0, 330, 4100, .015, .041, .78), (.091, 440, 2700, .013, .038, .56)),
          ((.021, 218, 326, .009, .058, .35, .032, GLASS),))


if __name__ == "__main__":
    generate(Path(__file__).resolve().parents[1] / "game/asset/audio/combat")
