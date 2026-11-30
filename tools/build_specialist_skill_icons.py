"""Draw specialist ability emblems on the existing 32-pixel HUD grid."""

from build_caster_skill_icons import build_icons, INK, IVORY, star


def shamare(d, slot, dark, mid, light):
    if slot == 1:  # a spool unwinding into a knot
        d.line([(7, 24), (12, 25), (20, 20), (25, 20), (25, 23)], fill=light)
        d.polygon([(8, 9), (18, 6), (23, 17), (13, 21)], fill=mid, outline=dark)
        for x, y in ((11, 11), (12, 14), (13, 17)):
            d.line((x, y, x+7, y-2), fill=light)
        d.line((7, 10, 19, 6), fill=IVORY, width=2)
        d.line((12, 22, 25, 17), fill=dark, width=3)
    else:  # stitched curse doll, needle and trailing red thread
        d.polygon([(9, 6), (14, 8), (19, 7), (23, 5), (22, 13), (19, 16),
                   (23, 18), (21, 20), (18, 18), (19, 25), (16, 24), (14, 20),
                   (12, 25), (9, 24), (11, 17), (7, 18), (6, 16), (10, 13)], fill=mid, outline=dark)
        d.line((10, 10, 13, 13), fill=INK)
        d.line((10, 13, 13, 10), fill=INK)
        d.point((18, 11), fill=IVORY)
        d.line((15, 19, 25, 10), fill=light)
        d.line([(24, 10), (26, 9), (26, 14), (22, 18)], fill=dark)


def ascalon(d, slot, dark, mid, light):
    if slot == 1:
        for x, y in ((7, 15), (12, 18)):
            d.polygon([(x, y+8), (x+3, y), (x+14, y-10), (x+9, y-1)], fill=mid)
            d.line((x+2, y+4, x+13, y-9), fill=light)
            d.line((x, y+5, x+5, y+8), fill=dark, width=2)
    else:  # spreading black bramble from a red seed
        for path in ([(16, 22), (13, 16), (7, 13), (5, 8)], [(14, 18), (17, 10), (14, 5)],
                     [(16, 22), (21, 17), (25, 16), (27, 11)], [(14, 23), (10, 23), (6, 26)]):
            d.line(path, fill=dark, width=3)
            d.line(path, fill=mid)
        for x, y in ((10, 14), (16, 11), (23, 16), (9, 24)):
            d.polygon([(x, y), (x-3, y), (x-3, y-4)], fill=mid)
        d.polygon([(12, 22), (16, 17), (19, 21), (16, 26)], fill=light)
        d.line((15, 22, 17, 20), fill=IVORY)


def gladiia(d, slot, dark, mid, light):
    if slot == 1:
        d.line((7, 25, 21, 11), fill=mid, width=3)
        d.polygon([(14, 13), (25, 5), (21, 17), (18, 14), (14, 16)], fill=light)
        d.line((18, 13, 24, 6), fill=IVORY)
        d.line([(10, 20), (7, 19), (6, 15)], fill=dark, width=2)
    else:
        d.line([(4, 12), (9, 8), (19, 6), (25, 9), (26, 13), (22, 17),
                (13, 19), (8, 17), (8, 14), (13, 11), (20, 11), (22, 13),
                (18, 15), (14, 15)], fill=mid, width=3)
        d.line([(5, 12), (10, 9), (18, 8)], fill=light, width=2)
        d.line([(9, 20), (16, 22), (23, 19), (18, 24), (14, 25)], fill=dark, width=2)
        d.line([(14, 12), (19, 12), (20, 13)], fill=IVORY)


def weedy(d, slot, dark, mid, light):
    if slot == 1:  # a pressure gauge
        d.ellipse((5, 6, 25, 25), fill=dark, outline=mid, width=2)
        d.arc((8, 9, 22, 22), 184, 325, fill=light, width=2)
        d.line((14, 18, 21, 11), fill=IVORY, width=2)
        d.rectangle((13, 17, 16, 20), fill=mid)
        d.line((10, 24, 21, 24), fill=mid)
    else:
        d.polygon([(5, 18), (11, 11), (16, 15), (9, 22), (12, 25), (9, 27), (5, 24)], fill=dark, outline=mid)
        d.line((10, 10, 17, 16), fill=light, width=3)
        d.polygon([(13, 11), (17, 7), (21, 7), (25, 4), (22, 11), (18, 14), (16, 14)], fill=mid)
        d.line((15, 12, 23, 6), fill=IVORY, width=2)
        d.line((21, 16, 26, 12), fill=light)
        d.line((8, 11, 12, 6), fill=mid)


def angelina(d, slot, dark, mid, light):
    if slot == 1:  # weightless feather and slipstream
        d.polygon([(7, 23), (10, 15), (14, 10), (24, 6), (23, 12), (19, 13),
                   (21, 14), (17, 18), (14, 17), (14, 20)], fill=mid, outline=dark)
        d.line((6, 25, 21, 10), fill=light)
        d.arc((10, 15, 26, 25), 12, 113, fill=mid, width=2)
    else:
        d.arc((4, 16, 27, 24), 5, 192, fill=dark, width=2)
        d.arc((6, 14, 25, 20), 0, 185, fill=mid, width=2)
        for x, y, size in ((14, 6, 7), (6, 12, 3), (22, 10, 3)):
            d.polygon([(x, y), (x+size, y+2), (x+size-2, y+size), (x-1, y+size-1)], fill=mid)
            d.line((x, y, x+size-2, y+1), fill=light)
        d.line((14, 17, 14, 21), fill=IVORY)
        d.line((17, 24, 17, 26), fill=mid)


def dorothy(d, slot, dark, mid, light):
    if slot == 1:  # transmitter with two sound waves
        d.polygon([(8, 15), (13, 12), (19, 20), (14, 24)], fill=mid, outline=dark)
        d.line((9, 16, 13, 13), fill=light)
        d.line((14, 13, 17, 9), fill=IVORY, width=2)
        d.arc((12, 6, 23, 17), 238, 350, fill=mid)
        d.arc((10, 3, 27, 19), 248, 351, fill=light)
        d.line((7, 23, 10, 21), fill=dark, width=2)
    else:
        d.polygon([(5, 19), (10, 14), (22, 14), (27, 19), (23, 23), (9, 23)], fill=dark, outline=mid)
        d.polygon([(8, 18), (12, 15), (21, 15), (24, 18), (19, 20), (12, 20)], fill=mid)
        d.line([(11, 18), (15, 16), (20, 17)], fill=light)
        d.arc((9, 5, 22, 13), 22, 157, fill=light, width=2)
        d.arc((5, 3, 26, 16), 22, 158, fill=mid)
        star(d, 16, 9, IVORY)


def ling(d, slot, dark, mid, light):
    if slot == 1:  # calligraphy brush
        d.line((8, 22, 24, 6), fill=dark, width=4)
        d.line((12, 18, 24, 6), fill=light, width=2)
        d.polygon([(8, 16), (14, 20), (12, 24), (5, 26), (7, 22)], fill=mid)
        d.line((9, 17, 13, 20), fill=IVORY)
        d.line([(11, 26), (19, 25), (24, 21)], fill=dark, width=2)
    else:  # a coiled, antlered ink dragon
        d.line([(8, 22), (12, 25), (20, 24), (23, 20), (21, 16), (16, 16),
                (12, 18), (8, 17), (8, 13), (12, 10), (16, 10)], fill=mid, width=4)
        d.line([(11, 24), (17, 24), (20, 22)], fill=light)
        d.polygon([(12, 10), (9, 5), (15, 8), (17, 4), (18, 8), (24, 10),
                   (26, 13), (21, 14), (16, 12), (13, 14)], fill=mid, outline=dark)
        d.line((19, 10, 21, 10), fill=IVORY)
        d.line([(24, 14), (27, 16), (26, 18)], fill=light)


SPECIALISTS = [
    ("31-shamare", "curse-doll", shamare, ("#653b59", "#bb8394", "#fbc8b4")),
    ("32-ascalon", "shadow-corrosion", ascalon, ("#58384e", "#bb5264", "#ffc084")),
    ("33-gladiia", "tidal-vortex", gladiia, ("#32556d", "#65a6b6", "#c6ecdc")),
    ("34-weedy", "nitrogen-cannon", weedy, ("#385b61", "#64a799", "#d1e9ac")),
    ("35-angelina", "antigravity-field", angelina, ("#674064", "#bf778e", "#ffe0b2")),
    ("36-dorothy", "resonance-trap", dorothy, ("#75503f", "#d29757", "#ffe2a7")),
    ("37-ling", "dragon-confluence", ling, ("#37526b", "#67aea9", "#d5ead5")),
]


if __name__ == "__main__":
    build_icons(SPECIALISTS)
