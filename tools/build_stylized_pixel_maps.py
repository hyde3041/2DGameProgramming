"""Paint the existing cave projections as 800×600 pixel-art battle maps.

Run this tool for a staged build, --maps 22 for a preview, or --apply to
back up and replace the selected battle maps. The default selection is all 78.
"""

import argparse
import json
from datetime import datetime
from itertools import pairwise
from pathlib import Path
from shutil import copy2

from PIL import Image, ImageDraw

from cave_scenery import scenery_plan


ROOT = Path(__file__).resolve().parents[1]
SIZE = (800, 600)
DEFAULT_OUTPUT = ROOT / ".build/pixel-mine-art/staged"
LIVE_MAPS = ROOT / "game/asset/pixel/map/stage/main/cave"
INK = "#192432"
GROUND = ("#637782", "#657984", "#667985", "#627681")
HIGH_GROUND = ("#828a7d", "#838b80", "#858c7e", "#80887c")


def point(polygon, u, v):
    top_left, top_right, bottom_right, bottom_left = polygon
    return tuple((1 - v) * ((1 - u) * top_left[i] + u * top_right[i])
                 + v * ((1 - u) * bottom_left[i] + u * bottom_right[i]) for i in (0, 1))


def paint_polygon(pen, vertices, fill):
    pen.polygon([tuple(map(round, vertex)) for vertex in vertices], fill)


def paint_line(pen, vertices, fill):
    pen.line([tuple(map(round, vertex)) for vertex in vertices], fill, width=1)


def terrain_line(pen, polygon, vertices, fill):
    paint_line(pen, [point(polygon, x, y) for x, y in vertices], fill)


def cave_backdrop():
    canvas = Image.new("RGB", SIZE, "#2b3949")
    pen = ImageDraw.Draw(canvas)
    facets = (
        ("#2d3c4c", ((37, 120), (193, 121), (309, 152), (454, 146), (686, 125), (763, 153),
                     (752, 507), (639, 540), (205, 540), (66, 501))),
        ("#273647", ((0, 0), (800, 0), (800, 139), (747, 148), (665, 112), (530, 116),
                     (410, 142), (330, 126), (279, 132), (173, 111), (0, 145))),
        ("#36495a", ((24, 41), (99, 0), (190, 0), (144, 20), (113, 37), (83, 79), (51, 98))),
        ("#3e5160", ((251, 29), (334, 0), (410, 0), (359, 34), (316, 49), (279, 68), (248, 67))),
        ("#304252", ((283, 77), (319, 48), (365, 41), (401, 19), (455, 0), (435, 45), (382, 62),
                     (367, 86), (319, 98))),
        ("#334555", ((576, 55), (638, 0), (705, 0), (682, 35), (633, 51), (622, 63), (579, 69))),
        ("#344656", ((636, 79), (681, 37), (735, 13), (754, 0), (787, 0), (764, 35), (721, 60),
                     (690, 98), (649, 102))),
        ("#223040", ((0, 0), (43, 0), (25, 45), (37, 84), (22, 117), (20, 186), (36, 225),
                     (29, 273), (16, 302), (35, 354), (28, 401), (58, 478), (45, 513), (109, 600), (0, 600))),
        ("#253443", ((786, 0), (800, 0), (800, 600), (690, 600), (739, 554), (729, 526), (764, 460),
                     (751, 410), (779, 339), (751, 282), (770, 216), (763, 180), (788, 118), (778, 74))),
        ("#344757", ((0, 195), (19, 204), (36, 225), (29, 273), (16, 302), (0, 294))),
        ("#304354", ((0, 359), (29, 405), (58, 478), (38, 474), (0, 442))),
        ("#334756", ((769, 210), (800, 158), (800, 225), (771, 269), (751, 282))),
        ("#3b4f60", ((779, 341), (800, 318), (800, 372), (769, 390), (751, 410))),
        ("#364859", ((764, 461), (800, 421), (800, 480), (771, 506), (732, 518))),
        ("#3a4c5e", ((0, 493), (45, 513), (65, 538), (61, 547), (22, 548), (0, 526))),
        ("#20303f", ((0, 551), (55, 546), (86, 571), (109, 600), (0, 600))),
        ("#2d4050", ((800, 512), (769, 526), (740, 555), (746, 563), (785, 565), (800, 554))),
    )
    for fill, vertices in facets:
        pen.polygon(vertices, fill)
    for vertices in (((24, 43), (45, 36), (56, 37), (63, 31)), ((248, 66), (278, 67), (283, 64), (300, 60)),
                     ((335, 0), (301, 14), (294, 21), (282, 22)), ((622, 63), (643, 57), (648, 51), (660, 49)),
                     ((20, 298), (12, 313), (16, 325), (12, 338)), ((781, 340), (790, 338), (799, 324)),
                     ((768, 439), (779, 426), (786, 425), (793, 416)), ((12, 512), (27, 514), (39, 523))):
        pen.line(vertices, "#213140", width=1)

    # Timber braces and the rails stay in their original screen bands.
    for left in (183, 512):
        pen.polygon([(left-18, 0), (left-6, 0), (left+50, 51), (left+43, 57)], "#3c4b51")
        pen.polygon([(left+65, 0), (left+78, 0), (left+27, 49), (left+22, 42)], "#303c47")
        for x in (left, left + 53):
            pen.rectangle((x-3, 0, x+17, 114), INK)
            pen.rectangle((x, 0, x+11, 104), "#465359")
            pen.line((x+2, 1, x+2, 103), "#5d6b69")
            pen.line((x+10, 4, x+10, 102), "#354652")
            pen.rectangle((x-5, 101, x+17, 113), "#344657", outline=INK)
            pen.line((x-4, 102, x+16, 102), "#596c71")
            pen.rectangle((x+4, 92, x+6, 94), "#76817a")
    draw_pipe(pen, ((227, 81), (570, 81)), "#516266")
    draw_pipe(pen, ((29, 535), (240, 535), (245, 530), (566, 530), (571, 535), (773, 535)), "#43545f")
    for x in (296, 454):
        pen.rectangle((x, 73, x+12, 90), "#4c5a62", outline=INK)
        pen.line((x+2, 74, x+2, 88), "#748080")
    for layout in ((108, 24, 1), (754, 46, -1)):
        draw_mine_lamp(pen, *layout)
    draw_catwalk(pen, ((28, 135), (59, 135), (103, 105), (154, 105)))
    draw_catwalk(pen, ((686, 109), (736, 109), (774, 134), (790, 134)))
    return canvas


def draw_pipe(pen, turns, fill):
    pen.line(turns, INK, width=9)
    pen.line(turns, fill, width=5)
    pen.line(tuple((x, y-2) for x, y in turns), "#778181", width=1)
    pen.line(tuple((x, y+2) for x, y in turns), "#34434d", width=1)


def draw_catwalk(pen, path):
    base = path + tuple((x, y+10) for x, y in reversed(path))
    pen.polygon(base, "#43474a", outline=INK)
    deck = tuple((x, y-3) for x, y in path) + tuple((x, y+3) for x, y in reversed(path))
    pen.polygon(deck, "#70604e", outline="#463f3d")
    pen.line(tuple((x, y+3) for x, y in path), "#99815d", width=1)
    pen.line(tuple((x, y-13) for x, y in path), "#74654d", width=1)
    for (left, top), (right, bottom) in pairwise(path):
        for t in (.25, .70):
            x, y = round(left+(right-left)*t), round(top+(bottom-top)*t)
            pen.line((x, y-13, x, y-2), "#8e7757")
            pen.line((x, y+3, x-3, y+8), "#55473e", width=2)
            pen.line((x, y-12, x+2, y-12), "#ab8c61")
        x = round(left+(right-left)*.42)
        y = round(top+(bottom-top)*.42)
        pen.line((left+1, top-13, x, y-13), "#a58b61")
    for x, y in path:
        pen.line((x, y-13, x, y+8), "#75644e", width=1)
        pen.line((x, y+8, x-8, y+23), "#243343", width=2)
        pen.point((x, y-13), "#bf9d63")


def draw_mine_lamp(pen, x, y, lean):
    for color, silhouette in (
        ("#484944", ((-30, 10), (-13, -10), (10, -9), (34, 4), (43, 23), (26, 38), (3, 46), (-25, 32))),
        ("#5c5144", ((-20, 12), (-10, -4), (10, -5), (27, 4), (31, 18), (19, 30), (3, 33), (-17, 26))),
        ("#775e45", ((-12, 9), (-7, 1), (10, 0), (21, 10), (17, 22), (7, 27), (-8, 22))),
    ):
        pen.polygon([(x+dx*lean, y+dy) for dx, dy in silhouette], color)
    pen.line((x, 0, x, y+1), INK, width=2)
    pen.polygon([(x-6, y-5), (x+5, y-5), (x+7, y+1), (x+5, y+13), (x-4, y+13), (x-7, y+6)],
                "#302831")
    pen.polygon([(x-3, y-2), (x+3, y-2), (x+4, y+2), (x+3, y+10), (x-3, y+10), (x-4, y+4)], "#d79857")
    pen.rectangle((x-2, y+1, x+1, y+8), "#f2c781")
    pen.line((x+2, y, x+2, y+10), "#986a45")
    pen.line((x-4, y+4, x+3, y+4), "#a47850")


def gate_icon(entry):
    canvas = Image.new("RGBA", (48, 48))
    pen = ImageDraw.Draw(canvas)
    border = ((3, 43), (3, 36), (6, 36), (6, 17), (10, 17), (10, 11), (14, 11), (14, 7),
              (19, 7), (19, 4), (29, 4), (29, 7), (34, 7), (34, 11), (38, 11), (38, 17),
              (42, 17), (42, 36), (45, 36), (45, 43), (41, 46), (7, 46))
    pen.polygon(border, INK)
    pen.polygon(((7, 42), (7, 34), (9, 34), (9, 19), (12, 19), (12, 13), (17, 9),
                 (21, 7), (27, 7), (31, 9), (36, 13), (36, 19), (39, 19), (39, 34), (41, 34), (41, 42)),
                "#536670")
    pen.line(((8, 37), (8, 22), (12, 16), (12, 14), (18, 10), (21, 8), (28, 8)), "#87958c", width=2)
    pen.line(((38, 37), (38, 22), (34, 16), (34, 14), (30, 12)), "#384a57", width=2)
    pen.line(((12, 22), (12, 35), (14, 37)), "#304351", width=1)
    pen.line(((36, 22), (36, 35), (34, 37)), "#6e807e", width=1)
    for x in (9, 34):
        pen.rectangle((x, 28, x+5, 31), "#77887e", outline=INK)
        pen.line((x+2, 29, x+3, 29), "#adad90")
    cavity = ((14, 38), (14, 20), (16, 20), (16, 16), (20, 12), (28, 12), (32, 16),
              (32, 20), (34, 20), (34, 38))
    abyss, rim, band, lit, core = (
        ("#38272d", "#825341", "#a7644c", "#e2a071", "#ffdeb0") if entry else
        ("#202f3a", "#3a6970", "#4b9493", "#82c9c0", "#c4efe0")
    )
    pen.polygon(cavity, abyss, outline=INK)
    pen.line(((16, 36), (16, 21), (18, 17), (21, 14), (27, 14), (30, 17), (32, 21), (32, 36)), rim, width=2)
    pen.polygon(((18, 36), (18, 30), (20, 31), (23, 26), (27, 28), (29, 24), (30, 35), (28, 37)), band)
    shell = ((19, 32), (22, 30), (22, 25), (25, 20), (27, 23), (27, 28), (30, 30),
             (27, 34), (24, 36), (21, 35)) if entry else (
                 (19, 31), (21, 25), (25, 20), (27, 23), (30, 31), (26, 34), (25, 37), (22, 35))
    pen.polygon(shell, lit)
    pen.line(((23, 32), (25, 28), (25, 24)), core, width=1)
    pen.line(((24, 32), (25, 34), (27, 32)), core, width=1)
    pen.rectangle((8, 39, 40, 43), "#465c68", outline=INK)
    pen.line((16, 39, 32, 39), band, width=2)
    pen.line((20, 38, 28, 38), lit, width=1)
    pen.line((9, 43, 13, 43), "#87958c")
    pen.line((35, 43, 39, 43), "#87958c")
    return canvas


def is_gate(cell):
    return cell["type"] in ("R", "B") or cell.get("source_tile_key") in ("tile_start", "tile_end")


def draw_upright_gate(canvas, cell, tile_width, glyph):
    """Place the battle portal at the floor's front edge at the standard scale."""
    side = round(tile_width * cell["perspective_scale"] * .94)
    x, y = point(cell["surface_polygon"], .5, .88)
    scaled = glyph.resize((side, side), Image.Resampling.NEAREST)
    canvas.paste(scaled, (round(x - side / 2), round(y) - side), scaled)


def draw_tile(pen, cell, *, base=False):
    polygon = cell["base_polygon"] if base else cell["surface_polygon"]
    key = cell.get("source_tile_key", "")
    if not base and (key == "tile_hole" or cell["type"] == "~"):
        paint_polygon(pen, polygon, "#121c26")
        terrain_line(pen, polygon, ((0, 0), (1, 0), (1, 1)), "#202f40")
        terrain_line(pen, polygon, ((.04, .95), (.55, .95), (.6, .91), (.98, .91)), "#344855")
        return
    if not base and (key == "tile_forbidden" or cell["type"] == "#" or (
            key == "tile_fence_bound" and not cell["walkable"] and cell["tileType"] == 0)):
        return
    raised = cell["tileType"] == 2 and not base
    seed = cell["column"] * 29 + cell["row"] * 43
    colors = HIGH_GROUND if raised else GROUND
    color = colors[seed % len(colors)] if cell["tileType"] else "#596974"
    paint_polygon(pen, polygon, color)
    terrain_line(pen, polygon, ((1, 0), (0, 0), (0, 1), (1, 1), (1, 0)), "#3c4e59" if not raised else "#394957")
    seam = "#8193a0" if not raised else "#9da28d"
    terrain_line(pen, polygon, ((.04, .59), (.04, .1), (.07, .055), (.6, .055)), seam)
    terrain_line(pen, polygon, ((.7, .055), (.87, .055), (.96, .12)), seam)
    if raised:
        terrain_line(pen, polygon, ((.04, .89), (.1, .94), (.88, .94), (.95, .89)), "#9ba18b")
        terrain_line(pen, polygon, ((.08, .94), (.22, .94)), "#b0ad93")
    if seed % 3 == 0:
        terrain_line(pen, polygon, ((.92, .69), (.83, .69), (.78, .74), (.7, .74)), "#596b72" if not raised else "#737e73")
        terrain_line(pen, polygon, ((.82, .72), (.79, .77), (.73, .77)), seam)
    if base or is_gate(cell):
        return
    teleport = any(tag in key for tag in ("telin", "telout", "teleport"))
    if cell["tileType"] == 0 and not teleport:
        for u in (.12, .28):
            terrain_line(pen, polygon, ((u, .86), (u+.09, .75)), "#9b9c85")
    if teleport:
        entering = "telin" in key or "entrance" in key
        draw_ring(pen, polygon, entering)
    elif key == "tile_fence_bound":
        for v in (.15, .83):
            terrain_line(pen, polygon, ((.13, v), (.87, v)), "#a3aca5")
    elif key not in ("", "tile_road", "tile_wall", "tile_fence", "tile_floor"):
        accent = "#97aa9e"
        if any(mark in key for mark in ("toxic", "infection", "smog", "pollution")):
            accent = "#94aa88"
        elif "volcano" in key:
            accent = "#d6a373"
        terrain_line(pen, polygon, ((.2, .81), (.3, .78), (.7, .78), (.8, .81)), accent)


def draw_ring(pen, polygon, entering):
    accent, bright = ("#6da7a9", "#aad7ce") if entering else ("#938aa9", "#c1aec8")
    border = ((.18, .37), (.31, .22), (.66, .22), (.81, .37), (.81, .63), (.66, .77), (.31, .77), (.18, .63), (.18, .37))
    terrain_line(pen, polygon, tuple((u, v+.03) for u, v in border), "#314955")
    terrain_line(pen, polygon, border, accent)
    for u in (.27, .63):
        terrain_line(pen, polygon, ((u, .38), (u+.1, .29), (u+.12, .29)), bright)
    terrain_line(pen, polygon, ((.42, .5), (.5, .42), (.58, .5), (.5, .59), (.42, .5)), bright)


def draw_faces(pen, cell):
    for face in sorted(cell.get("vertical_faces", ()), key=lambda item: item["side"] == "front"):
        polygon = face["polygon"]
        fill = "#3b4c58" if face["side"] == "front" else "#324350"
        paint_polygon(pen, polygon, fill)
        terrain_line(pen, polygon, ((0, 1), (1, 1)), INK)
        terrain_line(pen, polygon, ((.05, .26), (.3, .26), (.35, .41), (.51, .41)), "#53636b")
        terrain_line(pen, polygon, ((.67, .6), (.81, .6), (.86, .46), (.97, .46)), "#2a3a4a")


def draw_scenery(pen, plan):
    materials = {
        (43, 52, 65): "#233341", (56, 65, 80): "#2d3d4b", (66, 75, 89): "#354653",
        (76, 84, 99): "#435665", (113, 121, 136): "#546973", (137, 142, 151): "#677c82",
        (138, 144, 152): "#6f8287", (111, 119, 130): "#596b72", (28, 35, 46): INK,
        (91, 101, 114): "#3b4e5c", (72, 82, 97): "#3b4d59", (202, 152, 82): "#967249",
        (255, 218, 142): "#d1ab70", (235, 185, 106): "#b79361", (92, 108, 130): "#586d7c",
        (100, 116, 138): "#657a85", (73, 88, 111): "#435969", (53, 66, 88): "#314759",
        (61, 75, 97): "#3c5262", (77, 93, 117): "#4c6373",
    }
    items = sorted([*plan["walls"], *plan["props"]], key=lambda item: max(p[1] for p in item["footprint"]))
    for item in items:
        if item["kind"] in ("rock", "utility"):
            x, y, width, height = item["sprite_rect"]
            contact = ((.13, .78), (.76, .77), (.88, .86), (.7, .91), (.25, .91), (.12, .86))
            paint_polygon(pen, [(x + width*u, y + height*v) for u, v in contact], "#263442")
        for part in item["parts"]:
            paint_polygon(pen, part["polygon"], materials[tuple(part["color"][:3])])
        for line in item["lines"]:
            paint_line(pen, (line["start"], line["end"]), materials[tuple(line["color"][:3])])


def render(layout, backdrop, gates):
    if layout["canvas"] != dict(zip(("width", "height"), SIZE)):
        raise ValueError(f"Unexpected dimensions for {layout['id']}")
    canvas = backdrop.copy()
    pen = ImageDraw.Draw(canvas)
    draw_scenery(pen, scenery_plan(layout))
    cells = sorted(layout["cells"], key=lambda cell: (cell["row"], cell["column"]))
    raised = [cell for cell in cells if cell.get("visual_elevation", 0) > 0]
    for cell in cells:
        draw_tile(pen, cell, base=cell.get("visual_elevation", 0) > 0)
    for cell in raised:
        draw_faces(pen, cell)
        draw_tile(pen, cell)
    for cell in cells:
        if is_gate(cell):
            entry = cell["type"] == "R" or cell.get("source_tile_key") == "tile_start"
            draw_upright_gate(canvas, cell, layout["grid"]["cell_size"][0], gates[entry])
    return canvas


def install_maps(staged):
    for image in staged:
        with Image.open(image) as compiled:
            if compiled.size != SIZE or compiled.mode != "RGB":
                raise ValueError(f"Invalid compiled battle map {image}")
            compiled.verify()
    existing = [LIVE_MAPS / source.name for source in staged if (LIVE_MAPS / source.name).is_file()]
    if existing:
        backup = DEFAULT_OUTPUT.parent / datetime.now().strftime("before-%Y%m%d-%H%M%S-%f")
        backup.mkdir(parents=True)
        for filename in existing:
            copy2(filename, backup / filename.name)
        print(f"Backed up {len(existing)} battle maps to {backup}")
    LIVE_MAPS.mkdir(parents=True, exist_ok=True)
    for image in staged:
        target = LIVE_MAPS / image.name
        pending = target.with_suffix(".pending")
        copy2(image, pending)
        pending.replace(target)
    print(f"Installed {len(staged)} battle maps in {LIVE_MAPS}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--maps", nargs="+", type=int, help="Map numbers to render, defaults to all")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--apply", action="store_true", help="Back up and install the selected battle maps")
    args = parser.parse_args()
    manifest = json.loads((ROOT / "metadata/map/manifest.json").read_text(encoding="utf-8"))
    selected = set(args.maps or ())
    maps = [record for record in manifest["maps"] if not selected or record["number"] in selected]
    if selected and len(maps) != len(selected):
        parser.error("Unknown battle map number")
    if args.output.resolve() == LIVE_MAPS.resolve():
        parser.error("Use --apply to install live battle maps after staging")
    args.output.mkdir(parents=True, exist_ok=True)
    backdrop = cave_backdrop()
    gates = {entry: gate_icon(entry) for entry in (False, True)}
    staged = []
    for record in maps:
        layout = json.loads((ROOT / record["metadata"]).read_text(encoding="utf-8"))
        image = render(layout, backdrop, gates)
        filename = args.output / Path(record["file"]).name
        image.save(filename, optimize=True)
        staged.append(filename)
    print(f"Rendered {len(maps)} battle maps in {args.output}")
    if args.apply:
        install_maps(staged)


if __name__ == "__main__":
    main()
