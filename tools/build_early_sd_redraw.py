"""Register redrawn, whole-body SD poses and bake the game's existing 16-frame motions.

Use --raw to register an artist's front/back/right sheet into --registered.
After review, --registered DIR --apply installs its strips and battle atlases.
Without either input, rebuild the atlases from the installed native strips.
Whitehair can supply four authored idle keys in idle-wind/{front,back,side}.png.
"""

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

from build_guard_sprites import (GAME, PLAYER, ROOT, GRID, PIVOT, VIEWS, boot_anchor,
                                 connected_components, install, read_strip, split_poses, write_png)
from build_pixel_attack_motion import rooted_pose


WORK = ROOT / ".build/early-sd-redraw"
STANDARD = (0, 0, 1, 1, 2, 2, 2, 3, 3, 4, 4, 4, 5, 5, 0, 0)
EXTENDED = (0, 0, 1, 1, 2, 2, 3, 4, 4, 5, 5, 6, 6, 7, 0, 0)
DAWN = (0, 0, 1, 2, 3, 3, 4, 5, 5, 6, 6, 7, 7, 7, 0, 0)
IDLE_WIND = (0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 0)
ORDERS = {"whitehair": EXTENDED, "reprisal-guard": EXTENDED, "dawnblade": DAWN}
PROFILES = ("whitehair", "arcane-mage", "field-medic", "bastion", "ember-bulwark",
            "gravity-warden", "stone-shell", "reprisal-guard", "rune-bastion",
            "sun-hammer", "chainbreaker", "ash-reaper", "flameblade", "dawnblade", "thunder-fist")


def register(raw, slug, height, cutoff, dest):
    order = ORDERS.get(slug, STANDARD)
    with Image.open(raw) as src:
        rows = split_poses(src.convert("RGBA"), max(order) + 1, cutoff)
    # The artist chooses the neutral height from the visible face and shoulders;
    # head ornaments and raised weapons must never set an attack frame's scale.
    factor = height / rows[0][0].height
    for column, view in enumerate(VIEWS):
        strip = Image.new("RGBA", (len(rows) * GRID, GRID))
        for i, row in enumerate(rows):
            pose = row[column]
            size = tuple(round(v * factor) for v in pose.size)
            pose = pose.resize(size, Image.Resampling.HAMMING)
            alpha = pose.getchannel("A").point(lambda a: 255 if a >= 128 else 0)
            for island in connected_components(alpha)[1:]:
                if len(island) <= 3:
                    ImageDraw.Draw(alpha).point(island, 0)
            pose.putalpha(alpha)
            fx, fy = boot_anchor(alpha, use_silhouette_bottom=False)
            x, y = PIVOT[0] - fx, PIVOT[1] - fy
            l, t, r, b = alpha.getbbox()
            if min(l + x, t + y) < 0 or max(r + x, b + y) > GRID:
                raise ValueError(f"{slug} {view} pose {i} extends beyond the cell")
            strip.alpha_composite(pose, (i * GRID + x, y))
        write_png(dest / slug / f"{view}.png", strip)


def definition(kind, slug):
    return json.loads((ROOT / "metadata/character" / kind / f"{slug}.json").read_text(encoding="utf-8"))


def actor_palette(strips):
    """Share color clusters across poses, reserving space for rare iris and gem colors."""
    visible = []
    for cels in strips.values():
        for cel in cels:
            visible.extend((r, g, b) for r, g, b, a in cel.get_flattened_data() if a)
    sample = Image.new("RGB", (len(visible), 1))
    sample.putdata(visible)
    base = sample.quantize(144, method=Image.Quantize.MEDIANCUT).getpalette()[:144 * 3]
    accents = sample.quantize(48, method=Image.Quantize.MAXCOVERAGE).getpalette()[:48 * 3]
    palette = Image.new("P", (1, 1))
    palette.putpalette(base + accents)
    return palette


def apply_palette(cel, palette):
    result = cel.convert("RGB").quantize(palette=palette, dither=Image.Dither.NONE).convert("RGBA")
    result.putalpha(cel.getchannel("A"))
    return result


def idle_wind_keys(folder, installed, strips):
    requested = folder / "idle-wind"
    donor = requested if requested.exists() else installed / "idle-wind"
    if not donor.exists():
        return {}
    keys = {view: read_strip(donor / f"{view}.png", 4) for view in VIEWS}
    for view, poses in keys.items():
        if poses[0].tobytes() != strips[view][0].tobytes():
            if donor == requested:
                raise ValueError(f"whitehair {view}: idle-wind must start on the attack's neutral pose")
            # This combat-only import replaces the old costume. Overwrite the
            # incompatible idle strips so rebuilding later uses the same art.
            return {direction: (base[0],) * 4 for direction, base in strips.items()}
    return keys


def stage(slug, registered, work):
    attack = definition("sprites", slug)
    idle = definition("idle", attack.get("idle_animation_id", slug))
    order = ORDERS.get(slug, STANDARD)
    source = Path("game") / PLAYER / "icon/source" / slug / "early-sd"
    folder = registered / slug if registered else ROOT / source
    staged = work / "staged"
    outputs = []
    strips = {view: read_strip(folder / f"{view}.png", max(order) + 1) for view in VIEWS}
    wind = idle_wind_keys(folder, ROOT / source, strips) if slug == "whitehair" else {}
    extras = {view: keys[1:] for view, keys in wind.items()
              if any(c.tobytes() != keys[0].tobytes() for c in keys[1:])}
    poses = {view: originals + extras.get(view, ()) for view, originals in strips.items()}
    # A local facial correction may reuse the artist's existing colors so the
    # unchanged costume, weapons and rear-view cels stay identical in battle.
    swatches = folder / "palette.png"
    if swatches.is_file():
        with Image.open(swatches) as colors:
            if colors.mode != "RGB" or colors.height != 1 or not 1 <= colors.width <= 256:
                raise ValueError(f"{swatches} must be one row of RGB swatches")
            palette = Image.new("P", (1, 1))
            palette.putpalette(colors.tobytes())
    else:
        palette = actor_palette(poses)
    if registered and (swatches.is_file() or (ROOT / source / swatches.name).is_file()):
        # A full replacement without swatches uses and persists its fresh palette.
        rgb = bytes(palette.getpalette())
        colors = Image.frombytes("RGB", (len(rgb) // 3, 1), rgb)
        outputs.append(write_png(staged / source / swatches.name, colors))
    for view, originals in strips.items():
        cels = [apply_palette(c, palette) for c in poses[view]]
        if registered:
            name = f"{view}.png"
            with Image.open(folder / name) as strip:
                outputs.append(write_png(staged / source / name, strip))
            if wind:
                strip = Image.new("RGBA", (4 * GRID, GRID))
                for i, pose in enumerate(wind[view]):
                    strip.paste(pose, (i * GRID, 0))
                outputs.append(write_png(staged / source / "idle-wind" / name, strip))
        if view == "side" and attack.get("side_facing") == "left":
            cels = tuple(ImageOps.mirror(c) for c in cels)
        key = attack.get("direction_aliases", {}).get("right", "right") if view == "side" else view
        moves = attack["directional_attack_sheets"][key]
        rest = idle["animations"][key]
        idle_keys = (cels[0], *cels[len(originals):])
        idle_order = IDLE_WIND if view in extras else (0,) * 16
        profile = next(p for p in Path(rest["file"]).parts if p.endswith("-" + slug))
        num = int(profile.split("-")[0])
        breathing = num <= 17 and (view != "side" or num <= 12)
        raised = [rooted_pose(c, 0, -1, PIVOT[1]) for c in idle_keys] if breathing else idle_keys
        idle_cels = [(raised if 5 <= i < 12 else idle_keys)[key_index]
                     for i, key_index in enumerate(idle_order)]
        for state, motion, frames in (("idle", rest, idle_cels), ("attack", moves, [cels[i] for i in order])):
            if len(frames) != len(motion["frames"]):
                raise ValueError(f"Unexpected {slug} {state} frame count")
            rel = Path(motion["file"]).relative_to("asset")
            if state == "attack" and not attack.get("native_pixel_art"):
                alternate = rel.with_name("attack-motion-sheet.png")
                if (GAME / "asset/pixel" / alternate).is_file():
                    rel = alternate
            dest = staged / "game/asset/pixel" / rel.with_stem(rel.stem + "-redrawn")
            atlas = Image.new("RGBA", (motion["width"], motion["height"]))
            for frame, info in zip(frames, motion["frames"], strict=True):
                x, y, w, h = info["rect"]
                atlas.paste(frame.resize((w, h), Image.Resampling.NEAREST), (x, y))
            outputs.append(write_png(dest, atlas))
    return outputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profiles", nargs="+", choices=PROFILES, default=PROFILES)
    parser.add_argument("--raw", type=Path, help="One transparent atlas; requires a single profile")
    parser.add_argument("--height", type=int, default=88, help="Neutral front height on the 160px native grid")
    parser.add_argument("--cutoff", type=int, default=144, help="Input alpha threshold")
    parser.add_argument("--registered", type=Path)
    parser.add_argument("--work-dir", type=Path, default=WORK)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    if args.raw:
        if len(args.profiles) != 1 or args.apply:
            parser.error("Register one raw sheet at a time, then review before applying")
        register(args.raw, args.profiles[0], args.height, args.cutoff,
                 args.registered or args.work_dir / "registered")
        return
    work = args.work_dir.resolve()
    outputs = [p for slug in args.profiles for p in stage(slug, args.registered, work)]
    if args.apply:
        changed = [p for p in outputs if not (ROOT / p.relative_to(work / "staged")).is_file()
                   or (ROOT / p.relative_to(work / "staged")).read_bytes() != p.read_bytes()]
        install(changed, work)
    print(f"Built {len(outputs)} files for {len(args.profiles)} characters")


if __name__ == "__main__":
    main()
