"""Build Defenders' battle atlases and deployment portraits from registered native cels."""

import argparse
from hashlib import sha256
from pathlib import Path

from build_arcane_mage import motion_record, save_json
from build_caster_sprites import IDLE_ORDER, idle_breath, save_idle_parts
from build_defender_cards import DEFENDERS
from build_defender_sprites import install, pack
from build_guard_redraw import ATTACK, ATTACK_LEAN, EXTENDED, attack_frames, read_json
from build_guard_sprites import GAME, GRID, PIVOT, PLAYER, ROOT, card, read_strip, write_png
from build_reprisal_full_attack import read_registered_cels


EDITION = "defender-redraw"
INK_EDITION = "defender-ink"
VIEWS = ("front", "side", "back")
POSES = ("idle", "anticipation", "windup", "contact", "follow", "settle")
ROSTER = {"guardian": ("1-guardian", "#a7b7d7"),
          **{profile.split("-", 1)[1]: (profile, details[-1]) for profile, details in DEFENDERS.items()}}
WORK = ROOT / ".build" / EDITION
META = Path("metadata/character")
GUARDIAN_ORDER = (0, 0, 1, 1, 1, 2, 2, 2, 3, 3, 4, 4, 5, 5, 0, 0)
# Displace the silhouette only between painted beats. Keep the actual impact,
# the first standing pose, and the final recovery pose on their measured cels.
GUARDIAN_LEAN = (0, 1, 0, -1, -2, 0, -1, -2, 0, 2, 0, 1, 0, -1, -1, 0)


def stage(slug, work=WORK, edition=EDITION):
    profile, accent = ROSTER[slug]
    source = PLAYER / "icon/source" / slug / edition
    runtime = PLAYER / "main" / profile / edition
    destination = work / "staged"
    sockets = read_json(GAME / source / "sockets.json")
    shield_sockets = read_json(GAME / source / "shield-sockets.json") if slug == "guardian" else None
    if set(sockets) != set(VIEWS):
        raise ValueError(f"{slug} requires front, side and back socket measurements")
    attack_path = META / "sprites" / f"{slug}.json"
    old = read_json(ROOT / attack_path)
    hit = old["hit_frame"]
    order, leans = (GUARDIAN_ORDER, GUARDIAN_LEAN) if slug == "guardian" else (ATTACK, ATTACK_LEAN)
    pose_names = POSES
    if (GAME / source / "registered/front-extra.png").is_file():
        order = EXTENDED
        pose_names = (*POSES, "release", "recoil")
    if order.index(3) != hit:
        raise ValueError(f"{slug}: contact must start at existing hit frame {hit}")
    idle_id = f"{slug}-{edition}"
    rig_path = META / "layers" / f"{idle_id}.json"
    shared = dict(id=slug, name=old["name"], fps=16, frames_per_direction=16,
                  cell_size=[2 * GRID, 2 * GRID], pivot=[2 * v for v in PIVOT], layer_rig=rig_path.as_posix())
    idle = dict(shared, cycle_ms=1000, animations={})
    deploy_path = runtime / "deployment-square.png"
    attack = {**old, **shared, "idle_animation_id": idle_id, "side_facing": "right",
              "native_pixel_art": True, "native_fine_art": True, "direction_aliases": {"right": "side"},
              "directional_attack_sheets": {}, "weapon_socket_frames": {}, "release_points": {},
              "deployment_card": deploy_path.as_posix()}
    rig = dict(id=slug, authoring_tool="tools/build_defender_redraw.py", native_cell=[GRID, GRID],
               native_pivot=list(PIVOT), pose_order=pose_names, frame_order={"idle": IDLE_ORDER, "attack": order},
               sockets=(source / "sockets.json").as_posix(), views={})
    parts_file = GAME / source / "idle-parts.json"
    boundaries = read_json(parts_file) if parts_file.is_file() else None
    files = []
    for view in VIEWS:
        path = source / "registered" / f"{view}.png"
        cels = read_registered_cels(GAME / path)
        extra = source / "registered" / f"{view}-extra.png"
        if len(pose_names) > len(POSES):
            cels.extend(read_strip(GAME / extra, 2))
        pairs = sockets[view]
        if len(pairs) != len(cels) or any(len(pair) != 2 or any(len(pt) != 2 or
                any(type(n) != int or n < 0 or n >= GRID for n in pt) for pt in pair) for pair in pairs):
            raise ValueError(f"{slug}/{view} requires a native hand and tip coordinate for each pose")
        for key, frame in zip(pose_names, cels, strict=True):
            box = frame.getbbox()
            if not box or box[0] == 0 or box[1] == 0 or box[2] == GRID or not PIVOT[1] <= box[3] < GRID:
                raise ValueError(f"{slug}/{view}/{key} exceeds the registered cell or floats above its foot pivot")
        view_rig = rig["views"][view] = {"registered": path.as_posix(),
                                           "sha256": sha256((GAME / path).read_bytes()).hexdigest()}
        if len(pose_names) > len(POSES):
            view_rig.update(extra=extra.as_posix(), extra_sha256=sha256((GAME / extra).read_bytes()).hexdigest())
        if boundaries is not None:
            contours = {part: [tuple(pt) for pt in poly] for part, poly in boundaries[view].items()}
            parts, outputs = save_idle_parts(cels[0], contours, destination, PLAYER / "icon/layers" / slug / view / edition)
            view_rig["visible_idle_parts"] = parts
            files.extend(outputs)
        poses, anchors = attack_frames(view, cels, pairs, order, leans)
        attack["weapon_socket_frames"][view] = anchors
        attack["release_points"][view] = [2*n for n in anchors[hit][1]]
        if shield_sockets:
            # The Guardian keeps the shield in the other hand during an ordinary mace swing.
            # Skill 2 releases at its painted shield face, even when it crosses the centerline.
            shield = [(point, point) for point in shield_sockets[view]]
            _, shield_frames = attack_frames(view, cels, shield, order, leans)
            attack["weapon_socket_frames"]["shield_bash_" + view] = shield_frames
            rig["shield_sockets"] = (source / "shield-sockets.json").as_posix()
        breathing = (cels[0], idle_breath(cels[0]))
        for state, frames, index in (("idle", [breathing[i] for i in IDLE_ORDER], idle["animations"]),
                                     ("attack", poses, attack["directional_attack_sheets"])):
            atlas = runtime / view / f"{state}-sheet.png"
            files.append(write_png(destination / "game" / atlas, pack([(f,) for f in frames])))
            index[view] = motion_record(atlas, loop=state == "idle")
        if view == "front":
            files.append(write_png(destination / "game" / deploy_path, card(cels[0], accent, deployment=True)))
    if "native_pixel_source" in attack:
        attack["native_pixel_source"] = {"cell_size": [GRID, GRID], "pivot": list(PIVOT),
                                         "cel_order": rig["frame_order"], "views": rig["views"]}
    for path, record in ((rig_path, rig), (META / "idle" / f"{idle_id}.json", idle), (attack_path, attack)):
        save_json(destination / path, record)
        files.append(destination / path)
    return files


def build(slugs, apply=False, edition=EDITION):
    work = ROOT / ".build" / edition
    files = []
    for slug in dict.fromkeys(slugs):
        files.extend(stage(slug, work, edition))
    if apply:
        changed = [f for f in files if not (target := ROOT / f.relative_to(work / "staged")).is_file()
                   or target.read_bytes() != f.read_bytes()]
        if changed:
            install(changed, work)
    print(f"Staged {len(files)} defender assets in {work / 'staged'}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", action="append", choices=ROSTER, help="only build this defender (repeatable)")
    parser.add_argument("--apply", action="store_true", help="back up and install changed files")
    args = parser.parse_args()
    build(args.profile or ROSTER, args.apply)
