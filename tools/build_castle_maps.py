"""Paint the castle's original chambers over the shared battle projection."""

from pathlib import Path
from random import Random

from PIL import Image, ImageDraw

from build_forest_maps import make_layout as project_layout
from build_stylized_pixel_maps import draw_upright_gate, gate_icon, paint_line, paint_polygon, point, terrain_line
from import_rogue4_maps import write_json


ROOT = Path(__file__).resolve().parents[1]
SIZE = (800, 600)
MAPS = (
    ("붉은 성문", "battle", (
        "__H_R_H__",
        "_HH...HH_",
        "T...H....",
        "_H...HH.B",
        "_H......_",
        "__GHH.HH_",
        "__T_...T_",
    )),
    ("흑철 회랑", "battle", (
        "__GGH_GG__",
        "R....P.H__",
        "_HHH.P....",
        "__P..P_H.B",
        "_H.....H._",
        "R...H.....",
        "__HHGGHH__",
    )),
    ("마왕의 옥좌", "boss", (
        "__H_R_H__",
        "_HH...HH_",
        "_H.....H_",
        "T...H...T",
        "_......H_",
        "_H.....H_",
        "T_H.B.H_T",
    )),
    ("근위병 숙소", "battle", (
        "_T_HHH_T_",
        "_H.....H_",
        "R...G...R",
        "_HH...HH_",
        "_..P.P.._",
        "_H.....H_",
        "__H.B.H__",
    )),
    ("잿불 제련소", "battle", (
        "__HHH_HHH__",
        "R....H...B_",
        "_H...G...H_",
        "_.......HH_",
        "_H...G...H_",
        "R....H...B_",
        "__THH_HHT__",
    )),
    ("봉인의 지하묘", "battle", (
        "_HH_R_HH_",
        "_H.....H_",
        "_..H.H.._",
        "_H.P.P.H_",
        "_H.....H_",
        "R...G..._",
        "_HH...HH_",
        "__T.B.T__",
    )),
    ("월광 첨탑", "battle", (
        "___B__B___",
        "__H....H__",
        "_H..HH..H_",
        "R...GG...R",
        "_H..HH..H_",
        "__H....H__",
        "___H..H___",
        "____R.____",
    )),
)
FLOORS = (
    (("#5a5360", "#5d5561", "#605766"), "#796e7a", ("#776571", "#7c6b75"), "#a0888c", "#4b3b49"),
    (("#4d515e", "#505463", "#535667"), "#6d7182", ("#666579", "#6d6c7e"), "#9591a1", "#393949"),
    (("#56515e", "#595360", "#5d5565"), "#766e80", ("#726778", "#786b80"), "#9b899e", "#483b50"),
    (("#57505d", "#5a5260", "#5e5561"), "#776973", ("#756772", "#7a6a76"), "#9c8790", "#493847"),
    (("#625353", "#655756", "#695956"), "#806e6b", ("#7c6664", "#816b66"), "#a98c78", "#523c43"),
    (("#4e5059", "#52535b", "#55565d"), "#666976", ("#646979", "#696d7c"), "#8b939e", "#393c50"),
    (("#525164", "#555468", "#59566c"), "#747387", ("#686b82", "#707189"), "#989bb0", "#3c3d54"),
)
INK = "#22212d"


def arch_points(x, base, width, height):
    return ((x - width, base), (x - width, base - height * .60),
            (x - width * .82, base - height * .77), (x - width * .43, base - height * .89),
            (x, base - height), (x + width * .43, base - height * .89),
            (x + width * .82, base - height * .77), (x + width, base - height * .60), (x + width, base))


def arch(pen, x, base, width, height, fill, frame, inner):
    paint_polygon(pen, arch_points(x, base, width + 5, height + 4), "#151722")
    paint_polygon(pen, arch_points(x, base, width + 3, height + 2), frame)
    paint_polygon(pen, arch_points(x, base, width, height), fill)
    paint_line(pen, arch_points(x, base, width + 2, height + 1), inner)


def banner(pen, x, y, span, length):
    points = ((x - span, y), (x + span, y), (x + span, y + length - 8),
              (x, y + length), (x - span, y + length - 8))
    paint_polygon(pen, points, "#6c2939")
    paint_polygon(pen, ((x + 2, y), (x + span, y), (x + span, y + length - 8),
                        (x + 2, y + length - 1)), "#492535")
    paint_line(pen, ((x - span + 2, y + 1), (x - span + 2, y + length - 9),
                     (x, y + length - 2), (x + span - 2, y + length - 9)), "#8f4e50")
    pen.line((x - span - 3, y - 2, x + span + 3, y - 2), fill="#a17758", width=2)
    pen.point((x - span - 4, y - 2), "#d29d68")
    pen.point((x + span + 4, y - 2), "#d29d68")
    cy = y + round(length * .46)
    paint_polygon(pen, ((x, cy - 8), (x + 6, cy - 3), (x + 4, cy + 4), (x, cy + 8),
                        (x - 4, cy + 4), (x - 6, cy - 3)), "#9d6859")
    paint_polygon(pen, ((x, cy - 5), (x + 3, cy), (x, cy + 5), (x - 3, cy)), "#572b39")


def column(pen, x, base, width, height):
    top = base - height
    pen.rectangle((x - width - 2, top, x + width + 2, base), fill="#191a27")
    pen.rectangle((x - width, top, x + width, base - 5), fill="#30323f")
    paint_polygon(pen, ((x - width, top), (x + 1, top), (x + 1, base - 5),
                        (x - width, base - 5)), "#3b3846")
    pen.line((x - width + 2, top, x - width + 2, base - 6), fill="#514654")
    pen.line((x + width - 2, top, x + width - 2, base - 6), fill="#252633")
    for y in range(top + 8, base - 6, 11):
        pen.line((x - width, y, x + width, y), fill="#242532")
        pen.line((x - width, y + 1, x + 1, y + 1), fill="#3e3b47")
    pen.rectangle((x - width - 3, base - 8, x + width + 3, base - 4), fill="#4a404b")
    pen.rectangle((x - width - 4, base - 4, x + width + 4, base), fill="#34333f")
    pen.line((x - width - 4, base - 4, x + width + 4, base - 4), fill="#514853")


def flame(pen, x, y, scale):
    def pts(points):
        return [(x + round(dx * scale), y + round(dy * scale)) for dx, dy in points]

    paint_polygon(pen, pts(((-9, 2), (-7, -6), (-3, -9), (-3, -16), (3, -13), (6, -17),
                            (6, -10), (10, -5), (8, 2), (4, 4), (-4, 4))), "#873632")
    paint_polygon(pen, pts(((-6, 2), (-5, -4), (-1, -7), (0, -11), (4, -7), (6, -9),
                            (7, -3), (4, 3))), "#db6740")
    paint_polygon(pen, pts(((-3, 2), (-3, -2), (1, -6), (2, -9), (3, -2), (5, -1), (3, 3))), "#ffae59")
    paint_polygon(pen, pts(((0, 2), (0, -2), (2, -4), (3, 1), (2, 2))), "#f8d889")
    for dx, dy in ((-8, -14), (4, -21), (11, -8)):
        px, py = pts(((dx, dy),))[0]
        pen.rectangle((px, py, px + int(scale), py + int(scale)), fill="#c2764f")


def brazier(pen, x, base, scale=1.0):
    def coords(points):
        return [(x + round(dx * scale), base + round(dy * scale)) for dx, dy in points]

    paint_polygon(pen, coords(((-13, 1), (-9, -4), (6, -6), (14, -2), (15, 4), (-7, 5))), "#232332")
    paint_polygon(pen, coords(((-7, 0), (-3, -7), (-3, -14), (3, -14), (3, -7), (7, 0))), "#63505a")
    paint_line(pen, coords(((1, -13), (1, -5), (5, -1))), "#8a6560")
    paint_polygon(pen, coords(((-11, -18), (11, -18), (7, -12), (0, -9), (-8, -13))), "#4a414d")
    paint_line(pen, coords(((-10, -18), (9, -18))), "#a1756a")
    flame(pen, x, base - round(19 * scale), scale)


def skyline(pen):
    for x, width, height, top in ((159, 11, 25, 56), (169, 8, 31, 55), (186, 9, 17, 61),
                                  (196, 12, 34, 57), (210, 7, 18, 55), (220, 13, 27, 62),
                                  (234, 10, 21, 61), (242, 10, 29, 56)):
        pen.rectangle((x, top, x + width, top + height), fill="#321f30")
        paint_polygon(pen, ((x - 2, top), (x + width / 2, top - width * 1.35),
                            (x + width + 2, top)), "#321f30")
        pen.rectangle((x + width // 2, top + 4, x + width // 2 + 1, top + 8), fill="#88504b")


def red_gate(pen):
    opening = arch_points(200, 80, 52, 82)
    arch(pen, 200, 80, 52, 82, "#573141", "#514049", "#785259")
    for y, left, right in ((29, 183, 220), (40, 169, 232), (50, 157, 246), (61, 151, 249)):
        pen.line((left, y, right, y), fill="#673845", width=2)
    skyline(pen)
    for x in range(151, 252, 8):
        start = round(max(5, abs(x - 200) * .65 - 2))
        pen.line((x, start, x, 77), fill="#28202c", width=2)
        pen.point((x + 2, start + 7), "#75464d")
    for y in (21, 64, 71, 78):
        width = 51 if y >= 45 else 30
        pen.line((200 - width, y, 200 + width, y), fill="#2b2230", width=3)
    paint_line(pen, opening[:5], "#73515a")
    for x in (116, 284):
        column(pen, x, 89, 9, 93)
        banner(pen, x, 12, 10, 55)


def hall(pen):
    for x in (95, 147, 200, 253, 305):
        arch(pen, x, 71, 15, 56, "#2b2534", "#3c3748", "#57434f")
        paint_polygon(pen, ((x - 9, 66), (x - 9, 40), (x, 26), (x + 9, 40), (x + 9, 66)), "#502e40")
        paint_polygon(pen, ((x - 4, 62), (x - 4, 45), (x, 35), (x + 4, 45), (x + 4, 62)), "#7e3e46")
        pen.line((x, 30, x, 68), fill="#2c2736")
        pen.line((x - 9, 51, x + 9, 51), fill="#392836")
        pen.line((x - 9, 57, x + 9, 57), fill="#392836")
    for x in (67, 122, 174, 226, 278, 333):
        column(pen, x, 84, 7, 89)


def throne(pen):
    arch(pen, 200, 81, 55, 79, "#342536", "#43394a", "#6f4b5a")
    for x in (125, 275):
        column(pen, x, 82, 10, 91)
        banner(pen, x, 12, 12, 57)
    for offset, color in ((0, "#352835"), (4, "#59404c"), (8, "#413343")):
        y = 73 + offset
        paint_polygon(pen, ((168 - offset, y), (231 + offset, y),
                            (238 + offset, y + 4), (160 - offset, y + 4)), color)
        pen.line((163 - offset, y + 3, 235 + offset, y + 3), fill="#744b58")
    chair = ((179, 73), (179, 44), (173, 32), (170, 18), (180, 25), (185, 37), (186, 22),
             (194, 30), (200, 17), (206, 30), (214, 22), (215, 37), (220, 25), (230, 18),
             (227, 32), (221, 44), (221, 73))
    paint_polygon(pen, chair, "#251c29")
    paint_line(pen, chair, "#92615e")
    high = ((184, 61), (184, 45), (181, 35), (189, 44), (191, 35), (197, 42), (200, 35),
            (203, 42), (210, 35), (211, 44), (219, 35), (216, 45), (216, 61))
    paint_polygon(pen, high, "#7f3448")
    paint_polygon(pen, ((189, 59), (189, 45), (200, 43), (211, 45), (211, 59)), "#92394c")
    paint_line(pen, ((189, 56), (197, 48), (203, 48), (211, 56)), "#ad515d")
    paint_polygon(pen, ((181, 66), (188, 57), (212, 57), (219, 66), (212, 70), (188, 70)), "#ad4e59")
    paint_polygon(pen, ((183, 68), (217, 68), (215, 74), (185, 74)), "#552b3e")
    for x in (179, 221):
        pen.rectangle((x - 2, 61, x + 2, 74), fill="#713a48", outline="#9b665f")


def barracks(pen):
    arch(pen, 200, 82, 34, 71, "#2c2433", "#4a3a46", "#674956")
    for x in (113, 285):
        column(pen, x - 39, 82, 6, 90)
        column(pen, x + 39, 82, 6, 90)
        pen.rectangle((x - 33, 30, x + 33, 74), fill="#372932", outline="#6e4d48", width=2)
        for y in (35, 56, 68):
            pen.line((x - 30, y, x + 30, y), fill="#573844", width=2)
        for shift in (-21, 0, 21):
            px = x + shift
            pen.line((px - 1, 37, px - 1, 64), fill="#1e202d", width=3)
            pen.line((px, 37, px, 64), fill="#918488")
            paint_polygon(pen, ((px - 5, 42), (px, 35), (px + 5, 42), (px + 3, 44), (px, 42),
                                (px - 3, 44)), "#8e6f77")
        pen.rectangle((x - 36, 74, x + 36, 78), fill="#4a383b", outline="#725051")
    banner(pen, 200, 14, 10, 42)


def forge(pen):
    arch(pen, 200, 82, 49, 74, "#492b36", "#66544e", "#957061")
    for x in (150, 250):
        column(pen, x, 85, 8, 84)
    pen.rectangle((163, 65, 237, 83), fill="#563e43", outline="#775950")
    pen.rectangle((170, 55, 230, 70), fill="#6f443a", outline="#9c6650")
    pen.line((171, 61, 229, 61), fill="#b17a55", width=2)
    for x, scale in ((179, .97), (200, 1.44), (221, 1.03)):
        flame(pen, x, 59, scale)
    for x in (91, 116, 284, 309):
        for y in range(3, 58, 7):
            pen.rounded_rectangle((x - 2, y, x + 2, y + 8), radius=1, outline="#765e58")
            pen.line((x, y + 2, x, y + 5), fill="#29242d")
        paint_polygon(pen, ((x - 7, 54), (x + 7, 54), (x + 5, 67), (x - 5, 67)), "#39313b")
        pen.line((x - 4, 58, x + 4, 58), fill="#835b51")


def crypt(pen):
    for x in (97, 148, 200, 252, 303):
        arch(pen, x, 81, 17, 67, "#22202e", "#454452", "#615d66")
        paint_polygon(pen, ((x - 9, 32), (x, 25), (x + 9, 32), (x + 7, 74), (x - 7, 74)), "#3d404e")
        paint_line(pen, ((x - 7, 73), (x - 8, 33), (x, 27), (x + 7, 33)), "#696b7d")
        paint_line(pen, ((x - 4, 36), (x, 41), (x + 4, 36), (x, 49), (x, 57)), "#8c777d")
        pen.line((x - 4, 61, x + 4, 61), fill="#58596a")
        pen.line((x - 5, 67, x + 5, 67), fill="#58596a")
    for x in (70, 122, 174, 226, 278, 330):
        column(pen, x, 87, 5, 90)


def spire(pen):
    arch(pen, 200, 84, 46, 89, "#34384d", "#574a61", "#807087")
    for x in (133, 267):
        column(pen, x, 86, 8, 94)
        arch(pen, x - 31 if x < 200 else x + 31, 67, 13, 55, "#38425a", "#4f4c63", "#716984")
    pen.ellipse((188, 19, 213, 43), fill="#8c91a7")
    pen.ellipse((196, 16, 215, 38), fill="#34384d")
    for x, y in ((172, 41), (224, 29), (209, 51), (183, 54)):
        pen.point((x, y), "#a2a4b6")
    for x in (169, 185, 200, 215, 231):
        pen.line((x, 60, x, 82), fill="#514657", width=2)
    pen.line((157, 59, 243, 59), fill="#807087", width=2)
    pen.line((158, 83, 242, 83), fill="#5e5063", width=2)


def backdrop(number):
    canvas = Image.new("RGB", (400, 300), "#252632")
    pen = ImageDraw.Draw(canvas)
    rng = Random(573 + number)
    for color, silhouette in (
        ("#302c39", ((19, 55), (377, 55), (398, 256), (359, 276), (40, 276), (0, 245))),
        ("#38313e", ((66, 77), (333, 77), (368, 257), (334, 272), (57, 272), (31, 252))),
        ("#292530", ((0, 239), (41, 255), (98, 273), (299, 273), (356, 251), (400, 235), (400, 300), (0, 300))),
        ("#22212d", ((0, 0), (400, 0), (400, 66), (360, 81), (40, 81), (0, 66))),
        ("#301f2f", ((0, 0), (84, 0), (43, 75), (20, 202), (0, 241))),
        ("#302531", ((316, 0), (400, 0), (400, 241), (380, 202), (356, 75))),
    ):
        paint_polygon(pen, silhouette, color)
    for y in range(4, 71, 9):
        pen.line((3, y, 397, y), fill="#2d2936")
        for x in range(0 if (y // 9) % 2 else 11, 400, 22):
            pen.line((x, y, x, y + 7), fill="#272531")
            if rng.randrange(3) == 0:
                pen.line((x + 5, y + 2, x + 15, y + 2), fill="#36303b")
    for y in (87, 98, 112, 127, 145, 166, 191, 221, 255, 281):
        pen.line((0, y, 399, y), fill="#35303e" if y < 140 else "#3e3441")
    for x in range(15, 398, 29):
        paint_line(pen, ((200 + (x - 200) * .62, 76), (x, 299)), "#38303b")
    for x in (23, 377):
        column(pen, x, 113, 16, 121)
        column(pen, x + (4 if x < 200 else -4), 198, 12, 95)
        column(pen, x + (3 if x < 200 else -3), 274, 15, 82)
    (red_gate, hall, throne, barracks, forge, crypt, spire)[number](pen)
    for x, y, scale in ((48, 122, 1.1), (352, 122, 1.1), (23, 239, 1.17), (377, 239, 1.17)):
        paint_polygon(pen, ((x - 18, y - 9), (x - 13, y - 26), (x, y - 37), (x + 15, y - 29),
                            (x + 21, y - 10), (x + 16, y + 2), (x - 16, y + 6)), "#4c2e37")
        brazier(pen, x, y, scale)
    return canvas.resize(SIZE, Image.Resampling.NEAREST)


def texture_tile(pen, cell, number, rng, carpet):
    floor, stone_edge, upper, gold_edge, riser = FLOORS[number]
    polygon = cell["surface_polygon"]
    raised = cell["tileType"] == 2
    for wall in cell["vertical_faces"]:
        quad = wall["polygon"]
        paint_polygon(pen, quad, riser if wall["side"] == "front" else "#362c3d")
        paint_line(pen, quad[2:], INK)
        terrain_line(pen, quad, ((.03, .16), (.97, .16)), "#655664")
        terrain_line(pen, quad, ((.03, .77), (.97, .77)), "#352c3b")
        for x in (.21, .54, .81):
            terrain_line(pen, quad, ((x, .20), (x + .02, .72)), "#332b3a")
    paint_polygon(pen, polygon, rng.choice(upper if raised else floor))
    paint_line(pen, (*polygon, polygon[0]), INK)
    terrain_line(pen, polygon, ((.03, .88), (.03, .06), (.97, .06)), gold_edge if raised else stone_edge)
    terrain_line(pen, polygon, ((.07, .95), (.94, .95), (.96, .16)), "#473d4d")
    if carpet:
        paint_polygon(pen, [point(polygon, x, y) for x, y in ((.19, .07), (.81, .07), (.81, .95), (.19, .95))],
                      "#713443" if number == 2 else "#643746")
        for x in (.25, .75):
            terrain_line(pen, polygon, ((x, .09), (x, .93)), "#995d55")
        paint_polygon(pen, [point(polygon, x, y) for x, y in ((.50, .34), (.61, .50), (.50, .65), (.39, .50))],
                      "#844951")
        return
    for _ in range(3):
        x, y = rng.uniform(.13, .67), rng.uniform(.16, .83)
        terrain_line(pen, polygon, ((x, y), (x + rng.uniform(.04, .14), y)),
                     "#4d4454" if rng.randrange(3) else stone_edge)
    if raised:
        for x in (.18, .83):
            cx, cy = point(polygon, x, .26)
            cx, cy = round(cx), round(cy)
            pen.rectangle((cx - 2, cy - 2, cx + 2, cy + 2), fill="#524354")
            pen.point((cx - 1, cy - 1), fill=gold_edge)
    elif rng.randrange(5) == 0:
        terrain_line(pen, polygon, ((.18, .24), (.34, .42), (.30, .52), (.52, .74)), "#403b49")


def detail(pen, cell, rng):
    polygon = cell["surface_polygon"]
    x, y = map(round, cell["canvas_center"])
    kind = cell["type"]
    if kind == "T":
        brazier(pen, x, y + 10, 1.32)
    elif kind in "PG":
        paint_polygon(pen, polygon, "#232231" if kind == "P" else "#37303e")
        paint_line(pen, (*polygon, polygon[0]), "#514352")
        for u in (.1, .25, .42, .59, .76, .91):
            terrain_line(pen, polygon, ((u, .13), (u, .87)), "#564b5b" if kind == "G" else "#393341")
        for v in (.12, .87):
            terrain_line(pen, polygon, ((.07, v), (.93, v)), "#584b5b" if kind == "G" else "#473646")
        if kind == "P":
            terrain_line(pen, polygon, ((.03, .94), (.96, .94)), "#763e50")
    elif rng.randrange(4) == 0 and cell["row"] > 1:
        for dx, dy in ((-5, -3), (4, 4)):
            paint_polygon(pen, ((x + dx - 7, y + dy + 3), (x + dx - 3, y + dy - 3),
                                (x + dx + 5, y + dy - 5), (x + dx + 8, y + dy + 2),
                                (x + dx + 1, y + dy + 6)), "#383445")
            paint_line(pen, ((x + dx - 2, y + dy - 3), (x + dx + 4, y + dy - 4),
                             (x + dx + 7, y + dy)), "#584a5a")


def render(layout):
    number = layout["number"]
    rng = Random(450 + number * 31)
    image = backdrop(number)
    pen = ImageDraw.Draw(image)
    for cell in layout["cells"]:
        if cell["type"] not in ".RBH":
            detail(pen, cell, rng)
        else:
            paint_polygon(pen, [(x + 2, y + 4) for x, y in cell["base_polygon"]], "#252330")
    for raised in (False, True):
        for cell in layout["cells"]:
            if cell["type"] not in ".RBH" or bool(cell["visual_elevation"]) != raised:
                continue
            column, row = cell["column"], cell["row"]
            carpet = (not raised and number in (0, 2) and column == 4 and row > 0)
            texture_tile(pen, cell, number, rng, carpet)
    gates = {kind: gate_icon(kind == "R") for kind in "RB"}
    for cell in layout["cells"]:
        if cell["type"] in gates:
            draw_upright_gate(image, cell, layout["grid"]["cell_size"][0], gates[cell["type"]])
    return image


def main():
    metadata = ROOT / "metadata/map"
    images = ROOT / "game/asset/map/stage/main/castle"
    images.mkdir(parents=True, exist_ok=True)
    entries = []
    for number, (name, category, rows) in enumerate(MAPS):
        layout = project_layout(number, name, category, rows)
        layout.update(id=f"castle-{number}", tier=number + 3,
                      file=f"asset/map/stage/main/castle/castle-{number}.png")
        render(layout).save(images / f"{layout['id']}.png")
        entry = {key: layout[key] for key in ("id", "number", "name", "file", "category", "tier")}
        entry.update({key: layout["grid"][key] for key in ("columns", "rows", "cell_size")})
        entry["metadata"] = f"metadata/map/{layout['id']}.json"
        entries.append(entry)
        write_json(metadata / f"{layout['id']}.json", layout)
    write_json(metadata / "castle-manifest.json", {"version": 1, "map_count": len(entries), "maps": entries})


if __name__ == "__main__":
    main()
