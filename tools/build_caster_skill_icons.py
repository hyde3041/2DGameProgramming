"""Draw the five specialist mages' spell icons on the HUD's native 32-pixel grid."""

from pathlib import Path

from PIL import Image, ImageDraw


DEST = Path(__file__).resolve().parents[1] / "game/asset/character/player/main"
INK = "#101a25"
IVORY = "#fff3ce"


def star(draw, x, y, color, r=2):
    draw.polygon([(x, y-r), (x+1, y-1), (x+r, y), (x+1, y+1), (x, y+r),
                  (x-1, y+1), (x-r, y), (x-1, y-1)], fill=color)


def oracle(draw, slot, shade, base, light):
    if slot == 1:
        draw.polygon([(11, 7), (23, 10), (20, 25), (8, 23)], fill=shade, outline=INK)
        draw.polygon([(8, 6), (20, 8), (17, 23), (5, 21)], fill=base, outline=INK)
        draw.polygon([(9, 8), (18, 9), (15, 21), (7, 20)], fill=shade)
        star(draw, 13, 14, IVORY, 4)
        draw.line([(20, 22), (22, 13)], fill=light)
    else:
        draw.arc((5, 5, 26, 26), 203, 40, fill=shade, width=2)
        graph = [(5, 20), (12, 12), (21, 7), (24, 18), (16, 24), (12, 12)]
        draw.line(graph, fill=base, width=2)
        for x, y in graph[:-1]:
            star(draw, x, y, light)
        star(draw, 12, 12, IVORY, 4)


def cinder(draw, slot, shade, base, light):
    if slot == 1:
        draw.polygon([(7, 16), (12, 14), (14, 6), (18, 12), (21, 8), (24, 15),
                      (21, 21), (10, 21)], fill=base)
        draw.polygon([(13, 19), (15, 14), (17, 16), (20, 12), (20, 19)], fill=light)
        draw.polygon([(5, 18), (25, 18), (22, 24), (19, 25), (11, 25), (8, 23)], fill=shade, outline=INK)
        draw.line((7, 19, 23, 19), fill=IVORY)
        draw.line((10, 22, 21, 22), fill=base)
    else:
        draw.polygon([(4, 26), (18, 8), (24, 5), (27, 7), (11, 27)], fill=shade)
        for x, y in ((8, 22), (14, 16), (20, 10)):
            draw.polygon([(x-3, y+3), (x-1, y-1), (x, y-6), (x+2, y-3),
                          (x+5, y-6), (x+5, y-1), (x+1, y+4)], fill=base)
            draw.line([(x, y+2), (x+1, y), (x+3, y-3)], fill=light, width=2)
        draw.line([(11, 27), (26, 9)], fill=IVORY)


def tempest(draw, slot, shade, base, light):
    if slot == 1:
        draw.line([(7, 25), (11, 22), (21, 9), (24, 6)], fill=light, width=3)
        for x, y in ((10, 21), (13, 17), (16, 13), (19, 9)):
            draw.line([(x-2, y-2), (x, y-3), (x+4, y+1), (x+2, y+3)], fill=base, width=2)
            draw.point((x-1, y-2), fill=IVORY)
        draw.line([(5, 17), (8, 12), (7, 11), (12, 6)], fill=light)
    else:
        draw.polygon([(5, 14), (6, 10), (10, 9), (12, 6), (17, 5), (20, 8),
                      (23, 8), (27, 13), (25, 16), (8, 16)], fill=shade)
        draw.line([(6, 12), (10, 10), (13, 7), (16, 7), (19, 9)], fill=base, width=2)
        draw.polygon([(15, 12), (22, 11), (17, 17), (21, 17), (10, 27),
                      (14, 20), (10, 20)], fill=light)
        draw.line([(16, 14), (13, 18), (16, 18)], fill=IVORY)
        draw.line([(19, 21), (22, 20), (21, 24), (26, 21)], fill=base)


def beacon(draw, slot, shade, base, light):
    def drone(x, y, span):
        draw.polygon([(x-span, y-4), (x-2, y-2), (x, y), (x+2, y-2), (x+span, y-4),
                      (x+span-2, y), (x+2, y+2), (x, y+5), (x-2, y+2), (x-span+2, y)], fill=base)
        draw.line([(x-span+1, y-3), (x-2, y)], fill=light)
        draw.polygon([(x, y-3), (x+2, y), (x, y+3), (x-2, y)], fill=shade)
        draw.point((x, y), fill=IVORY)
    if slot == 1:
        draw.arc((5, 6, 25, 26), 74, 163, fill=shade, width=2)
        draw.arc((5, 6, 25, 26), 255, 342, fill=shade, width=2)
        drone(16, 15, 10)
        draw.line((16, 22, 16, 25), fill=light)
    else:
        for x, y in ((10, 17), (23, 18), (17, 9)):
            draw.line([(x-1, y+6), (x-4, y+10)], fill=shade, width=2)
            drone(x, y, 5)


def elegy(draw, slot, shade, base, light):
    if slot == 1:
        draw.polygon([(8, 23), (11, 15), (16, 9), (24, 5), (24, 11), (21, 12), (22, 13),
                      (17, 16), (18, 17), (13, 20)], fill=base)
        draw.line([(6, 25), (17, 14), (22, 7)], fill=light)
        draw.line([(8, 26), (14, 26), (16, 23), (22, 22)], fill=shade, width=2)
    else:
        draw.polygon([(4, 11), (9, 8), (16, 10), (23, 7), (27, 9), (25, 23),
                      (20, 22), (16, 25), (10, 23), (5, 24)], fill=shade)
        draw.line([(5, 20), (10, 19), (15, 22), (16, 12)], fill=base, width=2)
        draw.line([(17, 22), (21, 20), (25, 20)], fill=light)
        draw.line([(8, 13), (12, 14)], fill=light)
        draw.line([(8, 16), (13, 17)], fill=base)
        draw.line([(20, 16), (20, 10), (24, 8), (24, 14)], fill=IVORY, width=2)
        draw.ellipse((17, 15, 20, 17), fill=IVORY)
        draw.ellipse((21, 13, 24, 15), fill=IVORY)


MAGES = [
    ("26-oracle-mage", "oracle-field", oracle, ("#605081", "#bf8dd3", "#ffd68e")),
    ("27-cinder-mage", "cinder-lane", cinder, ("#823e3e", "#e97150", "#ffc56e")),
    ("28-tempest-mage", "tempest-chain", tempest, ("#40577c", "#75a6c6", "#f6e393")),
    ("29-beacon-mage", "beacon-swarm", beacon, ("#505774", "#79cbbd", "#f8c6ce")),
    ("30-elegy-mage", "elegy-chorus", elegy, ("#564873", "#b3a2d0", "#e2e8ed")),
]


def build_icons(profiles, *, use_full_slug=False, first_skill_ids=None):
    for profile, second_skill, draw_glyph, palette in profiles:
        slug = profile.partition("-")[2] if use_full_slug else profile.split("-")[1]
        first_skill = (first_skill_ids or {}).get(profile, slug + "-focus")
        for slot, key in enumerate((first_skill, second_skill), start=1):
            image = Image.new("RGB", (32, 32), INK)
            draw = ImageDraw.Draw(image)
            frame = [(5, 1), (26, 1), (30, 5), (30, 26), (26, 30), (5, 30), (1, 26), (1, 5)]
            draw.polygon(frame, fill="#1a2934", outline=palette[0], width=2)
            draw_glyph(draw, slot, *palette)
            path = DEST / profile / "skill/icon" / (key + ".png")
            path.parent.mkdir(parents=True, exist_ok=True)
            image.resize((128, 128), Image.Resampling.NEAREST).save(path, optimize=True)


if __name__ == "__main__":
    build_icons(MAGES)
