"""Original impact and skill cues for the six advanced guards."""

from combat_sound_render import Sound, write_sound


def hammer_hit():
    sound = Sound(.139, 18340)
    sound.noise(0, 900, 4200, .0007, .005, .69)
    sound.noise(.003, 100, 1000, .0012, .019, 1.12)
    sound.tone(.002, 151, 49, .001, .036, 1.15, glide=.012, harmonics=(1, .31, .11))
    sound.noise(.005, 440, 1480, .001, .014, .46)
    sound.tone(.006, 472, 284, .001, .011, .24, glide=.009)
    sound.noise(.023, 190, 1550, .002, .023, .28)
    return sound, .42


def hammer_tempo():
    sound = Sound(.174, 18341)
    sound.noise(0, 860, 3500, .001, .011, .65)
    sound.tone(.002, 326, 186, .001, .019, .68, glide=.01, harmonics=(1, .32))
    sound.noise(.040, 700, 2900, .002, .011, .54)
    sound.tone(.042, 458, 218, .001, .013, .62, glide=.008, harmonics=(1, .21))
    sound.noise(.044, 970, 3400, .001, .007, .33)
    sound.noise(.072, 170, 1380, .001, .016, .62)
    sound.tone(.073, 167, 82, .001, .023, .48, glide=.010)
    return sound, .44


def hammer_wheel():
    sound = Sound(.275, 18342)
    sound.noise(0, 260, 1470, .006, .028, .55)
    sound.noise(.012, 1100, 4950, .001, .012, .83)
    sound.tone(.014, 171, 42, .002, .052, 1.30, glide=.018, harmonics=(1, .26, .15))
    sound.noise(.015, 86, 1850, .002, .035, 1.17)
    sound.tone(.019, 441, 356, .003, .046, .46, glide=.039)
    sound.noise(.021, 720, 2350, .001, .022, .37)
    sound.noise(.058, 600, 2180, .025, .047, .52)
    sound.noise(.111, 320, 1860, .008, .027, .40)
    return sound, .54


def twin_blade_hit():
    sound = Sound(.15, 19369)
    sound.noise(0, 680, 3900, .007, .02, .91)
    sound.noise(.018, 280, 1750, .001, .014, .84)
    sound.noise(.053, 1180, 4680, .005, .017, .61)
    return sound, .36


def blade_readiness():
    sound = Sound(.166, 19341)
    for start, low, level in ((0, 860, .56), (.018, 1030, .42), (.037, 1170, .67)):
        sound.noise(start, low, 4850, .001, .008, level)
        sound.noise(start + .001, 310, 1800, .001, .010, level * .56)
    sound.noise(.052, 940, 4300, .004, .023, .73)
    sound.tone(.053, 378, 155, .001, .020, .56, glide=.012, harmonics=(1, .25))
    return sound, .40


def sword_rain_wave():
    sound = Sound(.245, 19370)
    sound.noise(0, 540, 3100, .004, .024, .93)
    for start, rate in ((.004, 1240), (.025, 970), (.053, 690)):
        sound.noise(start, rate, 6200, .001, .013, .68)
        sound.tone(start, rate, rate * .71, .002, .026, .29, harmonics=(1, .16))
    sound.noise(.038, 160, 1310, .002, .036, .80)
    return sound, .48


def reaper_hit():
    sound = Sound(.109, 20340)
    sound.noise(0, 2000, 7530, .0006, .007, .94)
    sound.noise(.001, 180, 3560, .001, .017, .91)
    sound.tone(.001, 180, 59, .001, .020, .90, glide=.010, harmonics=(1, .27, .14))
    sound.tone(.018, 822, 581, .002, .015, .19, glide=.014)
    sound.noise(.027, 350, 1430, .003, .016, .26)
    return sound, .43


def reaper_tempo():
    sound = Sound(.180, 20341)
    sound.noise(0, 840, 5100, .001, .010, .81)
    sound.tone(.002, 388, 228, .001, .012, .59, glide=.010, harmonics=(1, .24))
    sound.noise(.021, 190, 1650, .006, .023, .78)
    sound.tone(.039, 210, 123, .002, .019, .61, glide=.008)
    sound.noise(.055, 1760, 4900, .001, .017, .62)
    sound.tone(.057, 697, 622, .001, .035, .29)
    return sound, .41


def reaper_judgment():
    sound = Sound(.284, 20342)
    sound.noise(0, 1770, 6600, .001, .012, 1.03)
    sound.noise(.003, 220, 3420, .002, .030, 1.04)
    sound.tone(.002, 135, 38, .001, .057, 1.28, glide=.023, harmonics=(1, .28, .19))
    sound.noise(.044, 480, 2530, .006, .026, .65)
    sound.tone(.052, 305, 179, .004, .048, .42, glide=.032)
    sound.noise(.083, 1260, 3900, .002, .011, .32)
    sound.noise(.105, 570, 1600, .008, .037, .31)
    return sound, .53


def flame_hit():
    sound = Sound(.135, 21340)
    sound.noise(0, 810, 4360, .004, .015, .83)
    sound.noise(.008, 260, 1440, .002, .019, .92)
    sound.tone(.009, 328, 105, .002, .024, .88, glide=.014, harmonics=(1, .29))
    sound.noise(.019, 1960, 6270, .006, .024, .54)
    sound.noise(.035, 2780, 7020, .0008, .008, .35)
    sound.noise(.049, 1480, 5510, .001, .009, .24)
    return sound, .41


def flame_focus():
    sound = Sound(.188, 21341)
    sound.noise(0, 1460, 6820, .0008, .008, .75)
    sound.noise(.007, 390, 2400, .006, .040, .86)
    sound.tone(.008, 125, 246, .005, .039, .69, glide=.028, harmonics=(1, .29, .12))
    for start, strength in ((.019, .49), (.039, .55), (.067, .39), (.080, .25)):
        sound.noise(start, 1730, 6020, .001, .009, strength)
    sound.tone(.048, 428, 364, .006, .035, .29)
    return sound, .42


def flame_twilight():
    sound = Sound(.312, 21342)
    sound.noise(0, 310, 2160, .007, .030, .71)
    sound.noise(.012, 890, 5340, .001, .022, .99)
    sound.tone(.015, 189, 44, .001, .060, 1.27, glide=.022, harmonics=(1, .35, .13))
    sound.noise(.016, 140, 1800, .002, .036, .90)
    sound.tone(.034, 316, 205, .006, .047, .55, glide=.042)
    sound.noise(.055, 780, 2880, .018, .053, .54)
    for start in (.033, .067, .091, .110, .138):
        sound.noise(start, 2180, 6810, .001, .010, .30)
    return sound, .55


def dawn_hit():
    sound = Sound(.112, 22340)
    sound.noise(0, 1500, 6800, .007, .014, .91)
    sound.noise(.008, 400, 2920, .001, .012, .89)
    sound.tone(.009, 419, 144, .001, .019, .62, glide=.013, harmonics=(1, .23))
    sound.noise(.011, 930, 3790, .001, .013, .43)
    sound.noise(.016, 2000, 5830, .002, .011, .28)
    return sound, .37


def dawn_focus():
    sound = Sound(.195, 22341)
    sound.noise(0, 1320, 5650, .003, .015, .79)
    sound.tone(.003, 355, 196, .001, .019, .50, glide=.010)
    sound.noise(.008, 640, 2380, .001, .016, .58)
    sound.noise(.037, 860, 3520, .006, .018, .52)
    sound.noise(.053, 1130, 4650, .004, .020, .57)
    sound.noise(.071, 1540, 5580, .007, .015, .34)
    sound.noise(.059, 1800, 5540, .013, .020, .30)
    return sound, .40


def dawn_wing():
    sound = Sound(.276, 22342)
    sound.noise(0, 1020, 4410, .010, .020, .86)
    sound.noise(.014, 420, 2280, .001, .019, .92)
    sound.tone(.015, 241, 73, .001, .036, .95, glide=.017, harmonics=(1, .26, .06))
    sound.noise(.028, 1770, 6240, .015, .031, .70)
    sound.noise(.033, 700, 2670, .004, .025, .62)
    sound.noise(.069, 930, 3680, .012, .036, .54)
    sound.noise(.072, 1100, 4260, .008, .022, .39)
    sound.noise(.102, 602, 2450, .011, .026, .25)
    return sound, .51


def fist_hit():
    sound = Sound(.100, 23340)
    sound.noise(0, 610, 2900, .0008, .008, .90)
    sound.noise(.001, 120, 1010, .001, .014, 1.02)
    sound.tone(.001, 213, 67, .001, .031, 1.16, glide=.012, harmonics=(1, .26, .09))
    sound.tone(.004, 463, 221, .001, .013, .32, glide=.008)
    sound.noise(.014, 780, 2000, .002, .013, .24)
    return sound, .43


def fist_tempo():
    sound = Sound(.161, 23341)
    for start, pitch, level in ((0, 264, .80), (.025, 217, .65), (.052, 184, .87)):
        sound.noise(start, 360, 2840, .001, .009, level)
        sound.tone(start, pitch, pitch * .41, .001, .015, level, glide=.009, harmonics=(1, .20))
    sound.noise(.062, 960, 3500, .004, .021, .40)
    return sound, .44


def thunder_jab():
    sound = Sound(.130, 23342)
    sound.noise(0, 670, 4160, .0007, .009, 1.12)
    sound.noise(0, 132, 1380, .001, .016, .97)
    sound.tone(0, 258, 61, .001, .037, 1.12, glide=.010, harmonics=(1, .27, .12))
    sound.noise(.014, 1530, 5900, .001, .011, .48)
    sound.tone(.018, 676, 390, .002, .019, .23, glide=.014)
    return sound, .50


def thunder_uppercut():
    sound = Sound(.214, 23343)
    sound.noise(0, 350, 2750, .0008, .016, 1.24)
    sound.tone(0, 204, 43, .001, .052, 1.43, glide=.018, harmonics=(1, .32, .16))
    sound.noise(.002, 1380, 6250, .001, .014, .82)
    sound.tone(.006, 439, 123, .002, .029, .58, glide=.022, harmonics=(1, .18))
    sound.noise(.030, 170, 782, .004, .039, .56)
    sound.noise(.053, 1140, 4510, .005, .027, .30)
    return sound, .55


RECIPES = {
    "18-sun-hammer": (hammer_hit, hammer_tempo, hammer_wheel),
    "19-chainbreaker": (twin_blade_hit, blade_readiness, sword_rain_wave),
    "20-ash-reaper": (reaper_hit, reaper_tempo, reaper_judgment),
    "21-flameblade": (flame_hit, flame_focus, flame_twilight),
    "22-dawnblade": (dawn_hit, dawn_focus, dawn_wing),
    "23-thunder-fist": (fist_hit, fist_tempo, thunder_jab, thunder_uppercut),
}


def generate(destination):
    for profile, recipes in RECIPES.items():
        suffixes = ("hit", "skill1", "skill2", "skill2-follow-up")[:len(recipes)]
        for suffix, recipe in zip(suffixes, recipes, strict=True):
            sound, peak = recipe()
            write_sound(destination, f"{profile}-{suffix}", sound, peak)
