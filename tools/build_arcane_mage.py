"""Draw the original arcane mage's parts and pack registered 4×4 game atlases."""

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw


ROOT = Path(__file__).resolve().parents[1]
PROFILE = "10-arcane-mage"
ID = "arcane-mage"
NAME = "마력술사"
VIEWS = ("front", "back", "side")
SIZE = 80
BLOCK = 4
CEL = SIZE * BLOCK
PIVOT = (40, 72)
HIT_FRAME = 7
ART = Path(f"asset/character/player/main/{PROFILE}")
PARTS = Path(f"asset/character/player/icon/layers/{ID}")
PREVIEW = ROOT / ".build/arcane-mage"

INK = "#172131"
DEEP = "#24283f"
NAVY = "#303950"
SEAM = "#49556a"
VIOLET = "#3e3159"
LILAC = "#55416e"
LIT_VIOLET = "#6d557f"
MUTED_LILAC = "#877290"
HAIR_SHADE = "#263c49"
HAIR = "#31545c"
HAIR_LIT = "#46727a"
HAIR_GLINT = "#5e898a"
SKIN_SHADE = "#a77169"
SKIN = "#cf9678"
SKIN_LIT = "#edc399"
CLOTH_SHADE = "#a59287"
CLOTH = "#dcc8a9"
CLOTH_LIT = "#eee0bd"
COPPER_SHADE = "#765256"
COPPER = "#b77863"
COPPER_LIT = "#e0a277"
MANA = "#82cfc7"


CAST_HANDS = {
    "front": ((48, 59), (48, 58), (47, 57), (46, 56), (45, 55), (45, 54), (48, 56), (51, 59),
              (52, 61), (51, 61), (51, 60), (50, 59), (49, 59), (48, 59), (48, 59), (48, 59)),
    "back": ((32, 59), (32, 58), (33, 57), (34, 56), (34, 54), (35, 53), (33, 51), (32, 50),
             (32, 49), (32, 50), (32, 52), (32, 54), (32, 56), (32, 57), (32, 58), (32, 59)),
    "side": ((47, 60), (47, 59), (46, 58), (45, 56), (44, 54), (45, 53), (52, 53), (59, 52),
             (61, 53), (60, 54), (57, 55), (54, 56), (51, 58), (49, 59), (48, 60), (47, 60)),
}
RELEASE = {"front": (53, 60), "back": (31, 49), "side": (61, 51)}
BREATH = (0, 0, 0, 0, -1, -1, -1, -1, -1, -1, -1, -1, 0, 0, 0, 0)
ANTICIPATION = (0, 0, 0, -1, -1, -1, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0)


def layer():
    return Image.new("RGBA", (SIZE, SIZE))


def polygon(pen, vertices, fill, border=None):
    pen.polygon(vertices, fill, outline=border)


def line(pen, vertices, fill):
    pen.line(vertices, fill, width=1)


def boots(view):
    result = layer()
    pen = ImageDraw.Draw(result)
    if view == "side":
        polygon(pen, ((34, 60), (41, 61), (41, 67), (40, 68), (40, 71), (33, 71), (32, 69), (34, 67)), NAVY, INK)
        polygon(pen, ((41, 60), (46, 64), (45, 67), (48, 68), (49, 71), (41, 71), (40, 69)), DEEP, INK)
        line(pen, ((36, 64), (36, 68), (34, 69), (38, 69)), SEAM)
        line(pen, ((43, 66), (43, 68), (46, 69), (47, 69)), HAIR_SHADE)
    else:
        polygon(pen, ((33, 61), (40, 62), (40, 66), (38, 68), (38, 71), (30, 71), (30, 69), (32, 67)), DEEP, INK)
        polygon(pen, ((41, 62), (48, 61), (48, 67), (50, 69), (50, 71), (42, 71), (42, 68), (41, 67)), NAVY, INK)
        line(pen, ((34, 64), (34, 67), (32, 69), (36, 69)), SEAM)
        line(pen, ((44, 64), (44, 68), (46, 69), (48, 69)), SEAM)
    return result


def cloak(view):
    result = layer()
    pen = ImageDraw.Draw(result)
    if view == "side":
        polygon(pen, ((34, 49), (42, 51), (45, 56), (43, 63), (41, 67), (38, 67), (36, 68),
                      (30, 69), (29, 67), (25, 68), (27, 65), (29, 62), (30, 55)), VIOLET, INK)
        polygon(pen, ((34, 52), (38, 54), (35, 63), (32, 65), (29, 67), (28, 66), (32, 57)), LILAC)
        line(pen, ((34, 53), (33, 57), (32, 61), (30, 64)), LIT_VIOLET)
        line(pen, ((27, 66), (29, 66), (31, 65), (33, 65)), MUTED_LILAC)
    else:
        polygon(pen, ((34, 49), (46, 49), (49, 54), (50, 60), (52, 64), (54, 67), (50, 69),
                      (46, 67), (41, 69), (37, 67), (32, 69), (27, 67), (30, 63), (31, 56)), VIOLET, INK)
        polygon(pen, ((35, 52), (38, 53), (36, 58), (36, 62), (32, 67), (29, 66), (32, 62), (33, 56)), LILAC)
        polygon(pen, ((45, 52), (47, 54), (48, 60), (51, 66), (50, 67), (46, 66), (45, 61)), LILAC)
        line(pen, ((32, 61), (32, 63), (30, 66), (33, 67)), LIT_VIOLET)
        line(pen, ((48, 62), (49, 64), (50, 66), (51, 66)), LIT_VIOLET)
    return result


def torso(view):
    result = layer()
    pen = ImageDraw.Draw(result)
    if view == "back":
        polygon(pen, ((34, 49), (45, 49), (49, 53), (48, 60), (46, 64), (41, 67), (35, 65),
                      (31, 61), (31, 55)), VIOLET, INK)
        polygon(pen, ((33, 54), (37, 52), (45, 52), (47, 56), (45, 62), (41, 65), (41, 60), (35, 59)), LILAC)
        line(pen, ((34, 53), (33, 57), (33, 59)), LIT_VIOLET)
        line(pen, ((41, 57), (40, 60), (39, 63)), DEEP)
        line(pen, ((43, 56), (43, 60), (42, 62)), LIT_VIOLET)
        polygon(pen, ((34, 49), (44, 49), (47, 51), (45, 53), (36, 53), (32, 51)), CLOTH_SHADE, INK)
        line(pen, ((35, 50), (39, 51), (44, 51), (45, 50)), CLOTH)
        pen.point((41, 54), COPPER_LIT)
    elif view == "side":
        polygon(pen, ((36, 49), (43, 49), (47, 52), (47, 57), (45, 61), (46, 65), (41, 65),
                      (35, 63), (34, 60), (34, 54)), NAVY, INK)
        polygon(pen, ((35, 53), (39, 52), (39, 57), (38, 61), (37, 63), (35, 61)), VIOLET)
        polygon(pen, ((41, 50), (45, 50), (47, 53), (45, 55), (43, 56), (40, 53)), CLOTH_SHADE, INK)
        line(pen, ((42, 51), (45, 52), (46, 52)), CLOTH_LIT)
        line(pen, ((42, 52), (44, 54), (45, 53)), CLOTH)
        line(pen, ((42, 58), (45, 58), (45, 59), (42, 60), (40, 60)), COPPER_SHADE)
        pen.point((43, 59), COPPER_LIT)
    else:
        polygon(pen, ((35, 49), (45, 49), (48, 53), (47, 61), (49, 64), (45, 66), (41, 64),
                      (36, 66), (32, 64), (33, 60), (32, 54)), NAVY, INK)
        polygon(pen, ((35, 53), (38, 54), (38, 61), (36, 64), (34, 63)), VIOLET)
        line(pen, ((43, 54), (43, 58), (44, 61), (45, 64)), SEAM)
        polygon(pen, ((35, 49), (45, 49), (47, 52), (44, 55), (42, 56), (39, 55), (34, 52)), CLOTH_SHADE, INK)
        polygon(pen, ((36, 50), (42, 51), (45, 50), (46, 51), (43, 54), (41, 54), (36, 52)), CLOTH)
        line(pen, ((36, 50), (40, 51), (42, 51), (44, 50)), CLOTH_LIT)
        line(pen, ((36, 60), (40, 60), (42, 59), (46, 59)), COPPER_SHADE)
        pen.rectangle((40, 59, 42, 60), COPPER)
        pen.point((41, 59), COPPER_LIT)
    return result


def head(view):
    nape, face, fringe, clip = (layer() for _ in range(4))
    pen = ImageDraw.Draw(nape)
    if view == "side":
        polygon(pen, ((30, 47), (30, 39), (35, 34), (39, 33), (45, 34), (49, 37), (50, 44), (47, 48),
                      (45, 49), (42, 52), (36, 52), (32, 50)), HAIR_SHADE, INK)
    else:
        polygon(pen, ((28, 46), (29, 40), (33, 35), (38, 33), (42, 33), (47, 35), (51, 39), (52, 45),
                      (50, 48), (48, 48), (47, 51), (43, 52), (37, 52), (33, 50), (32, 48), (29, 48)), HAIR_SHADE, INK)
    pen = ImageDraw.Draw(face)
    if view == "front":
        polygon(pen, ((32, 40), (45, 39), (49, 43), (49, 47), (46, 51), (43, 53), (37, 53),
                      (33, 51), (31, 47)), SKIN, INK)
        polygon(pen, ((34, 43), (43, 41), (47, 43), (47, 48), (45, 51), (40, 52), (35, 50)), SKIN_LIT)
        pen.rectangle((35, 45, 37, 48), INK)
        pen.rectangle((43, 45, 45, 48), INK)
        pen.point((36, 46), MANA)
        pen.point((44, 46), MANA)
        pen.point((34, 49), SKIN_SHADE)
        pen.point((46, 49), SKIN_SHADE)
        line(pen, ((39, 50), (40, 51), (41, 50)), SKIN_SHADE)
    elif view == "back":
        polygon(pen, ((34, 44), (45, 44), (49, 47), (47, 50), (43, 52), (38, 52), (33, 50), (31, 47)), SKIN_SHADE, INK)
        pen.point((33, 48), SKIN)
        pen.point((47, 48), SKIN)
    else:
        polygon(pen, ((36, 41), (46, 39), (49, 42), (49, 44), (51, 46), (49, 47), (49, 49), (46, 51),
                      (43, 52), (39, 51), (37, 49), (35, 47)), SKIN, INK)
        polygon(pen, ((40, 42), (46, 41), (48, 45), (49, 46), (48, 47), (48, 49), (45, 51), (42, 50)), SKIN_LIT)
        pen.rectangle((45, 44, 47, 47), INK)
        pen.point((46, 45), MANA)
        pen.point((47, 49), SKIN_SHADE)
        pen.point((48, 49), SKIN_SHADE)

    pen = ImageDraw.Draw(fringe)
    if view == "front":
        polygon(pen, ((29, 46), (28, 43), (30, 39), (32, 36), (36, 34), (36, 32), (34, 31),
                      (38, 31), (41, 33), (42, 32),
                      (47, 35), (50, 38), (51, 42), (50, 47), (48, 46), (47, 42), (44, 44),
                      (41, 44), (42, 41), (38, 44), (34, 45), (33, 47), (31, 47), (31, 44)), HAIR, INK)
        polygon(pen, ((32, 40), (35, 36), (39, 35), (44, 36), (46, 39), (43, 38), (40, 39),
                      (38, 42), (35, 42), (33, 44), (34, 40)), HAIR_LIT)
        line(pen, ((34, 39), (36, 37), (40, 36), (42, 37)), HAIR_GLINT)
        line(pen, ((37, 43), (40, 42), (43, 40)), HAIR_SHADE)
        line(pen, ((47, 38), (48, 39), (49, 42), (49, 45)), HAIR_SHADE)
    elif view == "back":
        polygon(pen, ((28, 44), (29, 40), (33, 36), (36, 34), (38, 32), (42, 31), (45, 31),
                      (43, 33), (47, 35),
                      (51, 39), (52, 43), (51, 47), (48, 48), (46, 51), (42, 51), (40, 50),
                      (38, 51), (35, 50), (33, 48), (30, 48)), HAIR, INK)
        polygon(pen, ((32, 42), (34, 38), (39, 35), (43, 35), (48, 38), (48, 40), (44, 39),
                      (42, 40), (39, 40), (36, 43), (33, 44)), HAIR_LIT)
        line(pen, ((35, 39), (37, 37), (40, 36), (43, 36)), HAIR_GLINT)
        line(pen, ((33, 45), (35, 47), (37, 48), (39, 47), (41, 49), (44, 49), (47, 46)), HAIR_SHADE)
        line(pen, ((48, 42), (48, 45), (46, 47)), HAIR_SHADE)
    else:
        polygon(pen, ((29, 47), (29, 42), (32, 37), (36, 34), (39, 33), (38, 31), (36, 30),
                      (41, 31), (44, 34), (46, 34),
                      (49, 38), (51, 40), (50, 44), (48, 43), (47, 41), (44, 43), (41, 43),
                      (39, 46), (39, 49), (36, 51), (33, 50), (31, 50), (31, 47)), HAIR, INK)
        polygon(pen, ((31, 44), (34, 39), (38, 36), (42, 35), (46, 37), (47, 39), (45, 39),
                      (43, 40), (40, 40), (37, 44), (35, 45), (35, 47), (33, 49), (32, 46)), HAIR_LIT)
        line(pen, ((34, 42), (36, 39), (39, 37), (42, 37), (43, 38)), HAIR_GLINT)
        line(pen, ((33, 48), (35, 49), (37, 48), (38, 44)), HAIR_SHADE)

    pen = ImageDraw.Draw(clip)
    x, y = {"front": (46, 39), "back": (31, 39), "side": (43, 38)}[view]
    line(pen, ((x-1, y+2), (x+1, y), (x+3, y)), COPPER_SHADE)
    line(pen, ((x, y+1), (x+2, y-1), (x+3, y-1)), COPPER_LIT)
    pen.point((x+2, y), COPPER)
    return nape, face, fringe, clip


def sleeve(shoulder, elbow, palm, *, far=False):
    result = layer()
    pen = ImageDraw.Draw(result)
    path = (shoulder, elbow, palm)
    pen.line(path, INK, width=7, joint="curve")
    pen.line(path, VIOLET if far else LILAC, width=5, joint="curve")
    x, y = shoulder
    pen.rectangle((x-2, y-1, x+1, y+1), VIOLET if far else LIT_VIOLET)
    light = LILAC if far else LIT_VIOLET
    line(pen, ((shoulder[0], shoulder[1]-1), (elbow[0], elbow[1]-1)), light)
    if elbow != palm:
        line(pen, ((elbow[0], elbow[1]+1), (palm[0], palm[1]+1)), VIOLET)
    return result


def glove(view, palm, releasing=False, *, catalyst=True):
    result = layer()
    pen = ImageDraw.Draw(result)
    x, y = palm
    if not catalyst:
        polygon(pen, ((x-2, y-1), (x+1, y-2), (x+2, y-1), (x+1, y+2), (x-1, y+2)), SKIN, INK)
        pen.point((x, y), SKIN_LIT)
    elif releasing and view == "side":
        polygon(pen, ((x-3, y-1), (x-1, y-3), (x+1, y-4), (x+3, y-3), (x+2, y-2), (x+3, y),
                      (x+2, y+2), (x+1, y+3), (x-2, y+2)), COPPER_SHADE, INK)
        line(pen, ((x-2, y), (x, y-1), (x+1, y-3), (x+2, y-3)), COPPER_LIT)
        pen.point((x+2, y), MANA)
        line(pen, ((x, y+1), (x+1, y+1)), COPPER)
    elif releasing:
        sign = -1 if view == "back" else 1
        polygon(pen, ((x-sign*3, y), (x-sign, y-2), (x, y-4), (x+sign*2, y-3), (x+sign*3, y-1),
                      (x+sign*2, y+2), (x, y+3), (x-sign*2, y+2)), COPPER_SHADE, INK)
        line(pen, ((x-sign, y+1), (x, y), (x+sign, y-2)), COPPER_LIT)
        pen.point((x+sign*2, y+1), MANA)
        pen.point((x+sign, y+1), COPPER)
    else:
        polygon(pen, ((x-3, y-2), (x, y-3), (x+2, y-2), (x+3, y), (x+1, y+3),
                      (x-2, y+2), (x-3, y+1)), COPPER_SHADE, INK)
        line(pen, ((x-2, y-1), (x+1, y-1), (x+1, y)), COPPER_LIT)
        pen.point((x+1, y+1), MANA)
        pen.point((x, y+1), COPPER)
    return result


def move(image, dx, dy):
    placed = layer()
    placed.alpha_composite(image, (dx, dy))
    return placed


def render_pose(view, motion, frame, costume):
    legs, hem, trunk, nape, face, fringe, hair_clip = costume
    attack = motion == "attack"
    lean = ANTICIPATION[frame] if attack else 0
    body_x = lean * (2 if view == "side" else 1)
    body_y = lean * (1 if view == "front" else -1) if attack else BREATH[frame]
    head_y = body_y if attack else BREATH[(frame + 1) % 16]
    palm_x, palm_y = CAST_HANDS[view][frame] if attack else CAST_HANDS[view][0]
    if not attack:
        palm_y += BREATH[frame]
    cast_shoulder, spare_shoulder, spare_palm = {
        "front": ((46, 53), (34, 53), (32, 60)),
        "back": ((34, 53), (46, 53), (49, 60)),
        "side": ((41, 53), (38, 53), (35, 61)),
    }[view]
    shoulder = (cast_shoulder[0] + body_x, cast_shoulder[1] + body_y)
    palm = (palm_x, palm_y)
    sign = -1 if view == "back" else 1
    elbow = ((shoulder[0] + palm_x) // 2 + sign,
             (shoulder[1] + palm_y) // 2 + (1 if view != "front" else 2))
    other_start = (spare_shoulder[0] + body_x, spare_shoulder[1] + body_y)
    other_palm = (spare_palm[0] + body_x - (lean if view != "back" else -lean), spare_palm[1] + body_y)
    other_elbow = (other_palm[0], (other_start[1] + other_palm[1]) // 2)

    parts = {
        "boots": legs,
        "cloak": move(hem, body_x, body_y),
        "torso": move(trunk, body_x, body_y),
        "back-hair": move(nape, body_x, head_y),
        "face": move(face, body_x, head_y),
        "fringe": move(fringe, body_x, head_y),
        "hair-clip": move(hair_clip, body_x, head_y),
        "other-arm": sleeve(other_start, other_elbow, other_palm, far=True),
        "other-hand": glove(view, other_palm, catalyst=False),
        "casting-arm": sleeve(shoulder, elbow, palm, far=view == "back"),
        "catalyst-glove": glove(view, palm, attack and 6 <= frame <= 10),
    }
    order = ["boots", "cloak", "other-arm", "other-hand"]
    if view == "back":
        order += ["casting-arm", "catalyst-glove", "torso", "back-hair", "face", "fringe", "hair-clip"]
    else:
        order += ["torso", "casting-arm", "catalyst-glove", "back-hair", "face", "fringe", "hair-clip"]
    result = layer()
    for name in order:
        result.alpha_composite(parts[name])
    joints = {"shoulder": shoulder, "elbow": elbow, "palm": palm}
    return result, parts, order, joints


def atlas(frames):
    grid = Image.new("RGBA", (SIZE * 4, SIZE * 4))
    for index, frame in enumerate(frames):
        grid.paste(frame, (index % 4 * SIZE, index // 4 * SIZE))
    return grid.resize((CEL * 4, CEL * 4), Image.Resampling.NEAREST)


def motion_record(filename, *, loop):
    rows = []
    for index in range(16):
        x, y = index % 4 * CEL, index // 4 * CEL
        rows.append({"index": index, "rect": [x, y, CEL, CEL], "pico2d_rect": [x, CEL * 3 - y, CEL, CEL]})
    return {"file": filename.as_posix(), "width": CEL * 4, "height": CEL * 4, "columns": 4, "rows": 4,
            "loop": loop, "frame_duration_ms": 62.5, "frames": rows}


def save_parts(directory, result):
    image, parts, order, joints = result
    directory.mkdir(parents=True, exist_ok=True)
    for name, part in parts.items():
        part.resize((CEL, CEL), Image.Resampling.NEAREST).save(directory / f"{name}.png", optimize=True)
    image.resize((CEL, CEL), Image.Resampling.NEAREST).save(directory / "composite.png", optimize=True)
    return {"order": order, "joints": {name: [x * BLOCK, y * BLOCK] for name, (x, y) in joints.items()}}


def save_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def preview(poses):
    PREVIEW.mkdir(parents=True, exist_ok=True)
    sample = (0, 3, 5, 7, 9, 12, 15)
    strip = Image.new("RGB", (100 * len(sample), 100 * len(VIEWS)), "#344854")
    pen = ImageDraw.Draw(strip)
    for row, view in enumerate(VIEWS):
        for column, index in enumerate(sample):
            image = poses["attack", view][index].resize((160, 160), Image.Resampling.NEAREST).crop((30, 54, 130, 148))
            strip.paste(image, (column * 100, row * 100), image)
            pen.text((column * 100 + 7, row * 100 + 6), f"{view} {index:02}", fill="#e8d4bb")
    strip.save(PREVIEW / "casting-poses.png")

    frames = []
    for index in range(32):
        motions = "idle" if index < 16 else "attack"
        canvas = Image.new("RGB", (360, 122), "#344854")
        for col, view in enumerate(VIEWS):
            frame = poses[motions, view][index % 16].resize((160, 160), Image.Resampling.NEAREST).crop((22, 50, 142, 160))
            canvas.paste(frame, (col * 120, 0), frame)
            ImageDraw.Draw(canvas).text((col * 120 + 8, 106), view, fill="#e8d4bb")
        frames.append(canvas)
    frames[0].save(PREVIEW / "casting.gif", save_all=True, append_images=frames[1:],
                   duration=[60, 60, 60, 70] * 8, loop=0, optimize=False)


def build(apply):
    game = ROOT / "game" if apply else PREVIEW / "game"
    metadata = ROOT / "metadata/character" if apply else PREVIEW / "metadata/character"
    reg = {"id": ID, "name": NAME, "cell_size": [CEL, CEL], "pivot": [PIVOT[0] * BLOCK, PIVOT[1] * BLOCK],
           "fps": 16, "frames_per_direction": 16}
    rig_file = "metadata/character/arcane-mage-rig.json"
    rig = dict(reg, authoring_tool="tools/build_arcane_mage.py", views={})
    idle = dict(reg, cycle_ms=1000, layer_rig=rig_file, animations={})
    attack = dict(reg, native_pixel_art=True, layer_rig=rig_file, action_label="마력탄 시전", hit_frame=HIT_FRAME, side_facing="right",
                  direction_aliases={"right": "side"}, release_points={}, directional_attack_sheets={})
    poses = {}
    for view in VIEWS:
        costume = boots(view), cloak(view), torso(view), *head(view)
        directory = game / PARTS / view
        states = {}
        for motion in ("idle", "attack"):
            source = [render_pose(view, motion, frame, costume) for frame in range(16)]
            frames = [result[0] for result in source]
            poses[motion, view] = frames
            filename = ART / view / f"{motion}-sheet.png"
            (game / filename).parent.mkdir(parents=True, exist_ok=True)
            atlas(frames).save(game / filename, optimize=True)
            key = "animations" if motion == "idle" else "directional_attack_sheets"
            (idle if motion == "idle" else attack)[key][view] = motion_record(filename, loop=motion == "idle")
            marker = 0 if motion == "idle" else HIT_FRAME
            states[motion] = save_parts(directory / f"{motion}-{marker:02}", source[marker])
        attack["release_points"][view] = [value * BLOCK for value in RELEASE[view]]
        rig["views"][view] = {"layers_directory": directory.relative_to(game).as_posix(), "poses": states}
    save_json(metadata / "arcane-mage-rig.json", rig)
    save_json(metadata / "idle/arcane-mage.json", idle)
    save_json(metadata / "sprites/arcane-mage.json", attack)
    preview(poses)
    print(f"Built six mage atlases and three sets of part sources under {game}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Write the new mage's production art and metadata")
    options = parser.parse_args()
    live_metadata = ROOT / "metadata/character/sprites/arcane-mage.json"
    if options.apply and live_metadata.is_file():
        installed = json.loads(live_metadata.read_text(encoding="utf-8"))
        if installed.get("native_fine_art"):
            parser.error("The active mage now uses build_arcane_mage_turnaround.py --apply")
    build(options.apply)
