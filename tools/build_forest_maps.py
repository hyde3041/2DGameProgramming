"""Build the original forest battle maps on the game's projected pixel grid."""

from pathlib import Path
from random import Random

from PIL import Image, ImageDraw

from build_stylized_pixel_maps import gate_icon, paint_line, paint_polygon, point, terrain_line
from import_rogue4_maps import BACK_SCALE, DEPTH_RATIO, apply_elevation, project_point, write_json


ROOT = Path(__file__).resolve().parents[1]
SIZE = (800, 600)
MAPS = (
    ("이끼 오솔길", "battle", (
        "__HH__H__",
        "__...HH__",
        "R.....H__",
        "_H__....B",
        "_HH...HH_",
        "__.....__",
        "___H_H___",
    )),
    ("물굽이 숲길", "battle", (
        "_HH~~~_H__",
        "R....~H___",
        "_HH~......",
        "___~HHH_.B",
        "___~__HH._",
        "R........_",
        "_HH~_HH___",
    )),
    ("고목의 제단", "boss", (
        "____R____",
        "__H...H__",
        "R.....HH_",
        "_HH...H..",
        "_~...H..B",
        "_~......_",
        "___HH_H__",
    )),
    ("고사리 협곡", "battle", (
        "__HH__HH__",
        "R.....H___",
        "__HH~.HH__",
        "___......B",
        "_H_.~~.H__",
        "R......H__",
        "_H__HH____",
    )),
    ("은달 연못", "battle", (
        "__H____H__",
        "R........B",
        "_.H~~~~H._",
        "_.~~HH~~._",
        "_.H~~~~H._",
        "_.H~~~~H.R",
        "B........_",
    )),
    ("가시나무 성문", "battle", (
        "__HH_R_HH__",
        "R........._",
        "_H.HH.H.H._",
        "_H....H..._",
        "_H.H.....H_",
        "__........R",
        "__HH_B_HH__",
    )),
)

INK = "#28352e"
PALETTES = (
    (("#727760", "#767962", "#787a64", "#727864"), "#a4a483", "#4e5b48",
     ("#83906a", "#86936e", "#85916d"), "#a7af87", "#485843", "#35483b"),
    (("#6b786c", "#6e7b70", "#737d71", "#69786d"), "#98a38a", "#455b51",
     ("#85916e", "#879575", "#879474"), "#a6b295", "#485d4e", "#335049"),
    (("#737464", "#767665", "#777968", "#6d7363"), "#a2a38a", "#4c5749",
     ("#8c8d70", "#909176", "#8d9274"), "#b0ae8d", "#4a5849", "#414c41"),
    (("#747956", "#797c59", "#777d60", "#717956"), "#aaa47c", "#556047",
     ("#879569", "#8b986b", "#899368"), "#b0b281", "#525b40", "#3c4a34"),
    (("#638080", "#668383", "#6b8581", "#627d7d"), "#8ba9a2", "#435d62",
     ("#7b8f82", "#7f938b", "#81958a"), "#a2b5a4", "#455e60", "#334c50"),
    (("#696e65", "#6f7068", "#716f6b", "#666d64"), "#999e8a", "#49574c",
     ("#817c70", "#858174", "#867e72"), "#afa692", "#54574e", "#42483e"),
)


def make_layout(number, name, category, rows):
    columns, row_count = len(rows[0]), len(rows)
    assert all(len(row) == columns for row in rows)
    size = min(64, 720 // columns, int(400 / (row_count * DEPTH_RATIO)))
    height = row_count * size * DEPTH_RATIO
    grid = {
        "columns": columns, "rows": row_count, "cell_size": [size, size],
        "coordinate_system": "row 0 at top, column 0 at left",
        "projection": {"type": "oblique_perspective", "back_scale": BACK_SCALE,
                       "depth_ratio": DEPTH_RATIO, "center_x": 400,
                       "width": columns * size, "height": round(height, 4),
                       "top": round(305 - height / 2, 4)},
    }
    grid["projection"]["board_polygon"] = [project_point(x, y, grid)[0] for x, y in
                                           ((0, 0), (columns, 0), (columns, row_count), (0, row_count))]
    grid["origin"] = grid["projection"]["board_polygon"][0]
    cells, entrances, goals = [], [], []
    for row, tiles in enumerate(rows):
        for column, kind in enumerate(tiles):
            if kind == "R":
                entrances.append([column, row])
            elif kind == "B":
                goals.append([column, row])
            _, scale = project_point(column + .5, row + .5, grid)
            elevation = int(kind == "H")
            cells.append({
                "id": f"{column},{row}", "column": column, "row": row, "type": kind,
                "tileType": 2 if elevation else int(kind == "."),
                "floor": 1 + elevation, "height_level": elevation,
                "walkable": kind in ".RB", "perspective_scale": round(scale, 8),
            })
    layout = {
        "id": f"forest-{number}", "number": number, "name": name,
        "file": f"asset/map/stage/main/forest/forest-{number}.png",
        "category": category, "tier": number + 1,
        "canvas": {"width": SIZE[0], "height": SIZE[1]}, "grid": grid,
        "game_grid_calibrated": True, "terrain_heights": 2,
        "goal_points": len(goals), "enemy_entrances": len(entrances),
        "entrances": entrances, "goals": goals, "cells": cells, "routes": [],
    }
    return apply_elevation(layout)


def tree(pen, x, y, height, width, colors, rng, lean=0):
    outline, bark, lit_bark, foliage, mid, leaf = colors
    trunk = [
        (x - width, y - 1), (x - width // 3, y - height // 8),
        (x - width // 3 + lean // 2, y - height // 2),
        (x + lean - width // 5, y - height * .86), (x + lean + width // 4, y - height),
        (x + lean + width // 2, y - height // 2), (x + width // 3, y - height // 7),
        (x + width, y + 2), (x + width // 3, y + 1), (x, y - 2),
        (x - width // 3, y + 3),
    ]
    paint_polygon(pen, trunk, outline)
    paint_polygon(pen, ((x - width // 2, y), (x - 2, y - 9), (x + lean // 2, y - height // 2),
                       (x + lean + width // 6, y - height + 3), (x + lean + width // 3, y - height // 2),
                       (x + width // 5, y - 7), (x + width // 2, y)), bark)
    paint_line(pen, ((x + 1, y - 2), (x + 1, y - height // 3), (x + lean + width // 6, y - height + 7)), lit_bark)
    for side in (-1, 1):
        sy = y - height * (.53 if side < 0 else .66)
        end = x + lean // 2 + side * width * 1.6, sy - height * .21
        pen.line(((x + lean // 2, round(sy - 2)), tuple(map(round, end))), fill=outline,
                 width=max(2, width // 4))
        paint_line(pen, ((x + lean // 2, sy - 2), end), bark)

    def clump(cx, cy, rx, ry, color):
        paint_polygon(pen, ((cx - rx, cy + ry * .42), (cx - rx * .86, cy - ry * .26),
                           (cx - rx * .55, cy - ry * .78), (cx - rx * .14, cy - ry),
                           (cx + rx * .37, cy - ry * .82), (cx + rx * .82, cy - ry * .41),
                           (cx + rx, cy + ry * .16), (cx + rx * .63, cy + ry * .7),
                           (cx + rx * .13, cy + ry), (cx - rx * .6, cy + ry * .86)), color)

    for side, back in ((-1, .10), (1, .16), (0, -.08)):
        cx = x + lean + side * width * 1.4
        cy = y - height * (.83 + back)
        rx, ry = width * rng.uniform(1.34, 1.72), height * .15
        clump(cx, cy, rx + 1, ry + 1, outline)
        clump(cx, cy - 1, rx, ry, foliage)
        for offset, rel in ((-.36, .09), (.2, .22), (.12, -.30)):
            clump(cx + rx * offset, cy + ry * rel - 2, rx * .47, ry * .48, mid)
        clump(cx - rx * .23, cy - ry * .28, rx * .37, ry * .32, leaf)
        for spot in range(4):
            px = cx + rx * rng.uniform(-.5, .55)
            py = cy - ry * rng.uniform(.14, .55)
            paint_line(pen, ((px, py), (px + 2 + spot % 2, py)), leaf)


def draw_grass(pen, x, y, side, height, color):
    paint_line(pen, ((x - side * 3, y - height + 2), (x, y),
                    (x + side, y - height), (x + side * 4, y - 4)), color)
    paint_line(pen, ((x + side * 5, y + 1), (x + side * 6, y - height + 1)), color)


def shrine_tree(pen):
    # A low canopy and heavy roots behind the shrine gate distinguish the last chamber.
    trunk = ((123, 78), (143, 67), (155, 49), (148, 31), (141, 9), (144, 0), (177, 0),
             (181, 20), (199, 30), (218, 16), (229, 0), (245, 0), (236, 19), (218, 41),
             (190, 53), (195, 64), (213, 72), (192, 74), (172, 66), (149, 78))
    pen.polygon(trunk, "#26362d")
    pen.polygon(((131, 75), (152, 66), (164, 49), (160, 31), (151, 8), (154, 0), (167, 0),
                 (173, 21), (184, 29), (191, 43), (176, 53), (180, 65), (196, 71),
                 (177, 68), (167, 61), (150, 73)), "#515441")
    pen.polygon(((165, 3), (172, 14), (177, 31), (179, 43), (170, 54), (163, 56),
                 (169, 38), (165, 21), (156, 11)), "#6e694b")
    pen.polygon(((179, 44), (191, 39), (207, 34), (223, 24), (232, 7), (238, 0),
                 (230, 19), (216, 38), (193, 48), (181, 52)), "#626047")
    for edge in (((150, 69), (162, 63), (172, 55)), ((166, 8), (173, 26), (174, 37)),
                 ((180, 57), (189, 64), (200, 67)), ((200, 40), (216, 30), (224, 21))):
        paint_line(pen, edge, "#82805c")
    for points in (((145, 11), (156, 7), (168, 11), (168, 16), (158, 18), (149, 16)),
                   ((184, 40), (191, 34), (198, 34), (196, 40), (189, 43)),
                   ((152, 64), (164, 58), (165, 61), (158, 67), (149, 67))):
        pen.polygon(points, "#61704d")


def forest_backdrop(number):
    image = Image.new("RGB", (400, 300), "#243c36")
    pen = ImageDraw.Draw(image)
    rng = Random(743 + number * 91)
    for fill, outline in (
        ("#29453d", ((0, 40), (92, 35), (158, 12), (264, 12), (390, 45), (400, 234),
                     (321, 268), (101, 276), (0, 221))),
        ("#365247", ((0, 67), (84, 72), (142, 51), (229, 35), (308, 53), (400, 82),
                     (400, 218), (330, 249), (209, 258), (88, 244), (0, 219))),
        ("#40594a", ((69, 105), (158, 67), (235, 67), (342, 93), (374, 205),
                     (327, 236), (180, 253), (59, 235), (35, 181))),
        ("#4b6150", ((91, 96), (239, 66), (291, 76), (305, 167), (250, 225),
                     (180, 239), (113, 229), (70, 189))),
        ("#4f664f", ((175, 84), (235, 74), (262, 85), (243, 180), (182, 224), (134, 231), (148, 153))),
        ("#2b493e", ((0, 179), (43, 216), (59, 257), (101, 274), (113, 300), (0, 300))),
        ("#2f4b41", ((400, 178), (383, 219), (343, 256), (281, 282), (275, 300), (400, 300))),
        ("#283f37", ((0, 277), (68, 268), (112, 289), (209, 287), (262, 274),
                     (326, 280), (372, 254), (400, 249), (400, 300), (0, 300))),
    ):
        pen.polygon(outline, fill)

    distant = ("#263f38", "#324b42", "#42574a", "#304a3f", "#39564a", "#466252")
    green = ("#263b33", "#495446", "#657053", "#39513b", "#45664b", "#5a7853")
    close = ("#1a302b", "#35463c", "#4e5a49", "#2b4637", "#395642", "#4e694c")
    for x in range(1, 409, 18):
        tree(pen, x + rng.randrange(-9, 10), rng.randrange(31, 78), rng.randrange(49, 99),
             rng.randrange(6, 11), distant, rng, rng.randrange(-10, 11))
    for y, offsets in ((99, (11, 389)), (171, (-1, 400)), (233, (15, 383)), (288, (-4, 405))):
        for x in offsets:
            tree(pen, x, y - rng.randrange(0, 14), rng.randrange(54, 107), rng.randrange(11, 23),
                 green if y < 211 else close, rng, rng.randrange(-12, 13))
    if number == 2:
        shrine_tree(pen)
    for i in range(325):
        x, y = rng.randrange(400), rng.randrange(37, 300)
        if (x < 46 or x > 354 or y > 243 or y < 65) and i % 3:
            draw_grass(pen, x, y, rng.choice((-1, 1)), rng.randrange(2, 6),
                       rng.choice(("#3e654d", "#485f46", "#385a47", "#537152")))
        else:
            pen.line((x, y, x + rng.randrange(1, 4), y),
                     rng.choice(("#49644d", "#4d654e", "#41594b", "#5c6b51")))
    if number == 1:
        creek = ((228, 0), (229, 27), (195, 42), (179, 60), (178, 103), (154, 131), (154, 166),
                 (179, 197), (176, 232), (193, 260), (193, 282), (201, 300),
                 (173, 300), (172, 282), (174, 263), (153, 234), (151, 206), (134, 174), (132, 135),
                 (152, 104), (154, 62), (174, 36), (201, 18), (203, 0))
        paint_polygon(pen, creek, "#345853")
        paint_line(pen, creek[3:12], "#4f786b")
        for _ in range(85):
            x, y = rng.randrange(164, 193), rng.randrange(261, 299)
            if image.getpixel((x, y)) == (52, 88, 83):
                paint_line(pen, ((x, y), (x + rng.randrange(1, 9), y)), "#4a746e")
    return image.resize(SIZE, Image.Resampling.NEAREST)


def blocked_cell(pen, cell, rng, number):
    polygon = cell["surface_polygon"]
    if cell["type"] == "~":
        water, rim, ripple = ("#346b70", "#50898a", "#6c9c97") if number == 4 else (
            "#3a625e", "#4f786f", "#577f76"
        )
        paint_polygon(pen, polygon, water)
        terrain_line(pen, polygon, ((.05, .05), (.94, .05)), rim)
        for y in (.2, .44, .73):
            start = rng.uniform(.07, .5)
            terrain_line(pen, polygon, ((start, y), (start + rng.uniform(.16, .41), y)), ripple)
        if rng.randrange(4) == 0:
            x, y = map(round, point(polygon, .52, .45))
            pen.ellipse((x - 6, y - 3, x + 6, y + 3), fill="#698358")
            pen.line((x + 1, y, x + 7, y - 1), fill="#355b54", width=2)
            pen.point((x - 2, y - 2), fill="#b59f88")
        return
    if rng.randrange(3) == 0:
        return
    x, y = cell["canvas_center"]
    x, y = round(x), round(y + 2)
    location = cell["column"], cell["row"]
    ruin = (number == 2 and location in ((1, 1), (7, 0), (8, 5), (1, 6))
            or number == 5 and location in ((0, 3), (10, 3), (4, 6), (6, 6)))
    if ruin:
        for points, color in (
            (((x - 18, y + 3), (x - 13, y - 1), (x + 8, y - 2), (x + 16, y + 6), (x - 4, y + 10)), "#324237"),
            (((x - 10, y + 2), (x - 9, y - 21), (x - 3, y - 29), (x + 9, y - 28),
              (x + 13, y - 23), (x + 13, y - 2), (x + 6, y + 5)), "#3a473d"),
            (((x - 9, y - 21), (x - 3, y - 28), (x + 9, y - 27),
              (x + 5, y - 22), (x + 4, y + 4), (x - 8, y + 2)), "#65715b"),
            (((x - 9, y - 21), (x - 3, y - 28), (x + 9, y - 27), (x + 5, y - 22)), "#879174"),
        ):
            paint_polygon(pen, points, color)
        paint_line(pen, ((x - 4, y - 19), (x - 5, y - 12), (x + 2, y - 10), (x - 1, y - 5)), "#485644")
        draw_grass(pen, x + 5, y + 6, -1, 6, "#788657")
        return
    if number == 3:
        for side in (-1, 1):
            for height, spread in ((19, 12), (12, 21)):
                tip = x + spread * side, y - height
                paint_line(pen, ((x, y + 2), (x + 5 * side, y - height + 6), tip), "#788658")
                for distance in (.42, .66, .86):
                    u = round(x + (tip[0] - x) * distance)
                    v = round(y + (tip[1] - y) * distance)
                    paint_line(pen, ((u - 4 * side, v - 6), (u, v), (u + 5 * side, v + 1)), "#667d51")
        return
    width = rng.randrange(9, 18)
    pen.ellipse((x - width - 5, y - 3, x + width + 5, y + 8), fill="#344d40")
    patches = ((-.64, -1, "#405e48"), (.57, -1, "#46634b"), (0, -5, "#526b4e"))
    for u, v, fill in patches:
        cx = x + u * width
        paint_polygon(pen, ((cx - width * .7, y + v + 2), (cx - width * .43, y + v - 5),
                           (cx + 1, y + v - 10), (cx + width * .5, y + v - 5),
                           (cx + width * .7, y + v + 2), (cx + width * .2, y + v + 5),
                           (cx - width * .43, y + v + 5)), fill)
        paint_line(pen, ((cx - width * .30, y + v - 4), (cx + 1, y + v - 7),
                        (cx + width * .3, y + v - 5)), "#607853")
    if rng.randrange(4) == 0:
        for tx, ty in ((x - 8, y + 3), (x - 12, y + 6)):
            pen.line((tx, ty - 4, tx, ty), fill="#938460")
            pen.rectangle((tx - 2, ty - 6, tx + 2, ty - 4), fill="#a37c59")


def forest_gate(entry):
    # Keep the warm/cool portal symbols and tint only the neutral masonry.
    image = gate_icon(entry)
    for y in range(image.height):
        for x in range(image.width):
            r, g, b, alpha = image.getpixel((x, y))
            if alpha and b >= g > r and b - r < 55:
                image.putpixel((x, y), (min(255, r + 13), min(255, g + 8), max(0, b - 11), alpha))
    pen = ImageDraw.Draw(image)
    pen.line(((7, 37), (9, 34), (9, 29), (12, 26), (12, 22)), "#7b8b5b", width=2)
    pen.line(((36, 35), (36, 41), (40, 41)), "#718254", width=2)
    pen.line(((7, 38), (4, 38), (5, 41)), "#556b4b", width=1)
    return image


def draw_tile(pen, cell, palette, rng):
    ground, soft_edge, worn, high, lip, face, shadow = palette
    polygon = cell["surface_polygon"]
    raised = cell["tileType"] == 2
    for wall in cell["vertical_faces"]:
        wall_polygon = wall["polygon"]
        paint_polygon(pen, wall_polygon, face if wall["side"] == "front" else shadow)
        paint_line(pen, wall_polygon[2:], INK)
        terrain_line(pen, wall_polygon, ((.05, .20), (.94, .20)), "#697359")
        for u in (.24, .73):
            terrain_line(pen, wall_polygon, ((u, .27), (u - .05, .81)), shadow)
    paint_polygon(pen, polygon, rng.choice(high if raised else ground))
    paint_line(pen, (*polygon, polygon[0]), INK)
    terrain_line(pen, polygon, ((.03, .78), (.03, .08), (.09, .04), (.96, .04)), lip if raised else soft_edge)

    for _ in range(2 if raised else 3):
        x, y = rng.uniform(.14, .70), rng.uniform(.19, .80)
        terrain_line(pen, polygon, ((x, y), (x + rng.uniform(.03, .12), y)), worn if rng.randrange(3) else soft_edge)
    if raised or rng.randrange(4) == 0:
        x = rng.uniform(.12, .58)
        moss = ((x, .81), (x + .08, .74), (x + .20, .75), (x + .24, .85),
                (x + .16, .91), (x + .04, .94))
        paint_polygon(pen, [point(polygon, u, v) for u, v in moss], "#677650" if raised else "#617152")
        terrain_line(pen, polygon, ((x + .04, .84), (x + .09, .80), (x + .16, .81)), "#879465")
    if raised and rng.randrange(4) != 0:
        x = rng.uniform(.24, .68)
        terrain_line(pen, polygon, ((x, .09), (x + .06, .19), (x + .02, .31), (x + .11, .42)), worn)


def render(layout):
    number = layout["number"]
    rng = Random(427 + number * 8)
    canvas = forest_backdrop(number)
    pen = ImageDraw.Draw(canvas)
    for cell in layout["cells"]:
        if cell["type"] in "_~":
            blocked_cell(pen, cell, rng, number)
        else:
            # A low one-sided contact shadow keeps the ground tied to the clearing.
            paint_polygon(pen, [(x + 2, y + 5) for x, y in cell["base_polygon"]], "#314c41")
    for raised in (False, True):
        for cell in layout["cells"]:
            if cell["type"] in "_~" or bool(cell["visual_elevation"]) != raised:
                continue
            draw_tile(pen, cell, PALETTES[number], rng)
    gates = {entry: forest_gate(entry) for entry in (False, True)}
    for cell in layout["cells"]:
        kind = cell["type"]
        if kind not in "RB":
            continue
        x, y = cell["canvas_center"]
        size = round(layout["grid"]["cell_size"][0] * cell["perspective_scale"] * .75)
        gate = gates[kind == "R"].resize((size, size), Image.Resampling.NEAREST)
        canvas.paste(gate, (round(x - size / 2), round(y - size * .78)), gate)
        pen = ImageDraw.Draw(canvas)
        draw_grass(pen, round(x - size * .42), round(y + size * .15), 1, 7, "#6b825d")
        draw_grass(pen, round(x + size * .38), round(y + size * .18), -1, 5, "#778556")
    return canvas


def main():
    metadata = ROOT / "metadata/map"
    images = ROOT / "game/asset/map/stage/main/forest"
    images.mkdir(parents=True, exist_ok=True)
    entries = []
    for number, (name, category, rows) in enumerate(MAPS):
        layout = make_layout(number, name, category, rows)
        render(layout).save(images / f"{layout['id']}.png")
        entry = {key: layout[key] for key in ("id", "number", "name", "file", "category", "tier")}
        entry.update({key: layout["grid"][key] for key in ("columns", "rows", "cell_size")})
        entry["metadata"] = f"metadata/map/{layout['id']}.json"
        entries.append(entry)
        write_json(metadata / f"{layout['id']}.json", layout)
    write_json(metadata / "forest-manifest.json", {"version": 1, "map_count": len(entries), "maps": entries})


if __name__ == "__main__":
    main()
