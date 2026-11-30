"""Build the Guardian's 16-frame battle atlases from registered 160px whole poses."""

import argparse
import json
from hashlib import sha256
from pathlib import Path
from shutil import copy2

from build_arcane_mage import ROOT, save_json
from build_arcane_mage_turnaround import VIEWS
from build_defender_sprites import install, pack, validate_poses
from build_reprisal_full_attack import read_registered_cels


PROFILE = "1-guardian"
GAME = ROOT / "game"
WORK = ROOT / ".build/guardian-pixel-standard-v1"
PLAYER_ART = Path("asset/character/player/main") / PROFILE
SOURCE = Path("asset/character/player/icon/source/guardian/pixel-standard-v1")
MOTION_INFO = Path("metadata/character/attack/guardian.json")
IDLE_INFO = Path("metadata/character/idle/guardian.json")
SPRITE_INFO = Path("metadata/character/sprites/guardian.json")
VIEW_KEYS = {"front": "front", "back": "back", "side": "right"}
HIT = 8
# Hold the shield fully forward through frame 9 before drawing it back.
ATTACK_CELS = (0, 0, 1, 1, 1, 2, 2, 2, 3, 3, 4, 4, 5, 5, 0, 0)


def metadata(relative):
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


def frame_sequence(cels, indices, view, motion):
    frames = [(cels[index], {"composite": cels[index]}, ["composite"], None, None) for index in indices]
    validate_poses(PROFILE, view, motion, frames, cels[0])
    return frames


def stage():
    attack = metadata(SPRITE_INFO)
    idle = metadata(IDLE_INFO)
    motion = metadata(MOTION_INFO)
    if (motion["impact_frame"], idle["fps"], idle["pivot"]) != (HIT, 16, [160, 288]):
        raise ValueError("Guardian timing or pivot differs from the six-cel source standard")
    if attack.get("idle_animation_id") in {"guardian-defender-redraw", "guardian-defender-healer-fit", "guardian-defender-ink"}:
        for key in ("idle_animation_id", "weapon_socket_frames", "release_points", "direction_aliases",
                    "deployment_card", "layer_rig", "fps", "frames_per_direction"):
            attack.pop(key, None)
        attack["directional_attack_sheets"] = motion["animations"]

    cels_by_view = {view: read_registered_cels(GAME / SOURCE / f"{view}.png") for view in VIEWS}
    sprite_paths = (idle["animations"], attack["directional_attack_sheets"])
    staged = WORK / "staged"
    outputs = []
    sources = {}
    for view, cels in cels_by_view.items():
        source = SOURCE / f"{view}.png"
        sources[view] = {"source": source.as_posix(), "sha256": sha256((GAME / source).read_bytes()).hexdigest()}
        key = VIEW_KEYS[view]
        for motion, info, order in zip(("idle", "attack"), sprite_paths, ((0,) * 16, ATTACK_CELS), strict=True):
            target = PLAYER_ART / view / f"{motion}-sheet.png"
            current = info[key]
            if Path(current["file"]) != target or len(current["frames"]) != 16:
                raise ValueError(f"Guardian {view} {motion} layout differs from its 16-frame runtime atlas")
            frames = frame_sequence(cels, order, view, motion)
            sheet = staged / "game" / target
            sheet.parent.mkdir(parents=True, exist_ok=True)
            pack(frames).save(sheet, optimize=True)
            outputs.append(sheet)
            pixel = staged / "game/asset/pixel" / target.relative_to("asset")
            pixel.parent.mkdir(parents=True, exist_ok=True)
            fine = pixel.with_name(f"{pixel.stem}-fine.png")
            copy2(sheet, pixel)
            copy2(sheet, fine)
            outputs.extend((pixel, fine))

    attack.update(
        native_pixel_art=True,
        native_fine_art=True,
        side_facing="right",
        hit_frame=HIT,
        native_pixel_source={
            "cell_size": [160, 160],
            "pivot": [80, 144],
            "cel_order": {"idle": [0] * 16, "attack": list(ATTACK_CELS)},
            "views": sources,
        },
    )
    sprite = staged / SPRITE_INFO
    save_json(sprite, attack)
    return [*outputs, sprite]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Back up and install only the Guardian's battle art")
    parser.add_argument("--legacy", action="store_true", help="Build the earlier pixel-standard-v1 edition")
    options = parser.parse_args()
    if not options.legacy:
        from build_defender_redraw import INK_EDITION, build
        build(("guardian",), options.apply, INK_EDITION)
        return
    outputs = stage()
    if options.apply:
        staged = WORK / "staged"
        changed = [source for source in outputs if not (ROOT / source.relative_to(staged)).is_file()
                   or source.read_bytes() != (ROOT / source.relative_to(staged)).read_bytes()]
        install(changed, WORK)
    else:
        print(f"Staged {len(outputs)} Guardian outputs in {WORK / 'staged'}")


if __name__ == "__main__":
    main()
