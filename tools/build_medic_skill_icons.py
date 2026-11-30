"""Draw the healer skill emblems on the same 32-pixel grid as the other classes."""

from build_caster_skill_icons import build_icons, INK, IVORY


def perfumer(d, slot, shade, base, light):
    if slot == 1:
        d.polygon([(6, 22), (8, 17), (14, 13), (15, 8), (19, 7), (21, 10),
                   (18, 14), (18, 20), (13, 25), (8, 25)], fill=shade, outline=light)
        d.line([(8, 21), (12, 21), (16, 17)], fill=base, width=3)
        d.line([(16, 8), (21, 12)], fill=IVORY, width=2)
        d.line([(20, 8), (24, 5), (26, 5)], fill=light)
    else:
        for x, y, rise in [(9, 24, 10), (14, 25, 17), (20, 23, 11)]:
            d.line([(x, y), (x + 1, y - rise // 2), (x + 3, y - rise)], fill="#9cc18a")
            for off in range(0, rise - 3, 4):
                d.polygon([(x + 2, y-rise+off+3), (x-1, y-rise+off+1),
                           (x-1, y-rise+off-1), (x+2, y-rise+off)], fill=base)
                d.line([(x + 3, y-rise+off+2), (x + 5, y-rise+off)], fill=light, width=2)


def ptilopsis(d, slot, shade, base, light):
    if slot == 1:
        d.rounded_rectangle((5, 8, 26, 23), radius=3, fill=shade, outline=base)
        d.line([(7, 17), (11, 17), (13, 12), (16, 20), (19, 14), (21, 16), (25, 16)],
               fill=light, width=2)
        d.line([(10, 25), (21, 25)], fill=base)
    else:
        for flipped in (False, True):
            points = [(5, 7), (10, 9), (15, 15), (15, 23), (12, 20),
                      (8, 21), (10, 17), (6, 17), (8, 14), (5, 12)]
            d.polygon([(31-x if flipped else x, y) for x, y in points], fill=base, outline=shade)
            d.line([(25 if flipped else 6, 9), (18 if flipped else 13, 15)], fill=light)
        d.polygon([(16, 11), (19, 15), (16, 24), (13, 15)], fill=light)


def warfarin(d, slot, shade, base, light):
    if slot == 1:
        d.polygon([(9, 8), (19, 8), (18, 12), (18, 20), (15, 24),
                   (12, 24), (9, 20)], fill=shade, outline=IVORY)
        d.rectangle((10, 6, 19, 8), fill=base)
        d.line([(11, 15), (16, 15), (15, 20), (13, 22), (11, 20)], fill=base, width=2)
        d.line([(22, 12), (24, 10), (24, 17), (20, 21)], fill=light)
    else:
        d.line([(5, 18), (5, 11), (8, 8), (16, 8), (22, 13), (25, 13), (25, 6)],
               fill=shade, width=3)
        d.polygon([(16, 6), (19, 13), (22, 17), (22, 21), (18, 25),
                   (13, 25), (9, 21), (9, 17), (14, 11)], fill=base, outline=light)
        d.line([(13, 19), (15, 15), (15, 20), (19, 17)], fill=IVORY)


def shining(d, slot, shade, base, light):
    if slot == 1:
        d.polygon([(9, 25), (10, 18), (20, 7), (24, 6), (23, 10), (13, 22)],
                  fill=base, outline=light)
        d.line([(8, 15), (17, 23)], fill=shade, width=3)
        d.line([(9, 15), (16, 21)], fill=IVORY)
        d.line([(12, 21), (8, 25)], fill=light, width=2)
    else:
        d.polygon([(5, 10), (10, 10), (16, 6), (22, 10), (26, 10),
                   (24, 19), (20, 23), (16, 26), (10, 22), (7, 18)],
                  fill=shade, outline=light)
        d.line([(9, 13), (16, 10), (23, 13)], fill=base, width=2)
        d.line([(16, 11), (16, 22)], fill=IVORY, width=2)
        d.line([(12, 15), (20, 15)], fill=light)


def lumen(d, slot, shade, base, light):
    if slot == 1:
        d.ellipse((6, 6, 24, 24), fill=base, outline=light)
        d.ellipse((11, 11, 19, 19), fill=INK, outline=shade)
        for xy in [(8, 8, 11, 11), (19, 8, 22, 11), (8, 19, 11, 22), (19, 19, 22, 22)]:
            d.rectangle(xy, fill=IVORY)
        d.line([(21, 22), (23, 25), (26, 25)], fill=light, width=2)
    else:
        d.arc((12, 5, 20, 13), 180, 360, fill=light, width=2)
        d.polygon([(9, 12), (12, 9), (20, 9), (23, 12), (20, 14),
                   (20, 21), (23, 24), (9, 24), (12, 21), (12, 14)], fill=shade, outline=base)
        d.rectangle((14, 14, 18, 20), fill=light)
        d.line([(16, 16), (16, 20)], fill=IVORY, width=2)
        for xy in [(5, 15, 8, 14), (24, 14, 27, 15), (5, 21, 8, 19), (24, 19, 27, 21)]:
            d.line(xy, fill=light)


def nightingale(d, slot, shade, base, light):
    if slot == 1:
        d.polygon([(7, 23), (8, 16), (12, 11), (20, 6), (24, 6), (23, 12),
                   (19, 17), (15, 17), (14, 21), (9, 22)], fill=base, outline=light)
        d.line([(6, 25), (20, 10)], fill=shade, width=2)
        d.line([(13, 17), (18, 16)], fill=light)
    else:
        d.arc((6, 8, 23, 25), 180, 360, fill=base, width=2)
        for x in (7, 11, 16):
            d.line([(x, 16), (x, 24)], fill=base)
        d.line([(6, 24), (19, 24)], fill=light, width=2)
        d.polygon([(12, 14), (16, 15), (15, 9), (19, 12), (22, 9), (25, 9),
                   (27, 11), (24, 12), (22, 15), (18, 17), (14, 17)], fill=IVORY)
        d.point((24, 10), fill=INK)


def reed(d, slot, shade, base, light):
    if slot == 1:
        d.line([(8, 25), (14, 18), (18, 13), (22, 6)], fill=shade, width=3)
        d.line([(14, 18), (9, 15), (8, 11)], fill=base, width=2)
        d.polygon([(17, 15), (15, 12), (17, 7), (18, 10), (22, 5), (22, 11)],
                  fill=base, outline=light)
        d.line([(18, 13), (20, 10)], fill=IVORY)
        d.line([(14, 19), (19, 18), (22, 15)], fill=light)
    else:
        d.polygon([(5, 21), (9, 21), (7, 16), (12, 17), (10, 12), (14, 13),
                   (15, 6), (18, 10), (23, 5), (22, 12), (26, 15), (22, 17),
                   (18, 16), (15, 19), (17, 22), (23, 20), (20, 25), (12, 26)],
                  fill=base, outline=shade)
        d.line([(10, 22), (13, 20), (13, 16), (16, 13), (19, 12)], fill=light, width=2)
        d.point((21, 13), fill=IVORY)


MEDICS = [
    ("38-perfumer", "lavender-fragrance", perfumer, ("#675376", "#b789d0", "#f0d2f4")),
    ("39-ptilopsis", "enkephalin", ptilopsis, ("#42657a", "#91bbc2", "#d7f4dc")),
    ("40-warfarin", "unstable-plasma", warfarin, ("#753e53", "#d46171", "#ffbeb2")),
    ("41-shining", "creed-field", shining, ("#77614d", "#c4a370", "#f6e7bd")),
    ("42-lumen", "undying-beacon", lumen, ("#475d70", "#82aab4", "#ffc66c")),
    ("43-nightingale", "sanctuary-lantern", nightingale, ("#685c82", "#b9a4c9", "#f1dca2")),
    ("44-reed-flame", "life-ember", reed, ("#843e45", "#e27d51", "#ffd883")),
]


if __name__ == "__main__":
    build_icons(MEDICS, use_full_slug=True)
