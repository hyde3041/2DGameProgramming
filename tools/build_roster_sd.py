"""Build SD combat variants from authored whole poses and measured registrations."""

import argparse
import json
import sys
from pathlib import Path
from shutil import copy2

from PIL import Image, ImageChops, ImageDraw

from legacy_roster_art import PROFILES, legacy_atlases, native

ROOT = Path(__file__).resolve().parents[1]
GAME = ROOT / "game"
METADATA = ROOT / "metadata/character"
STAGE = ROOT / ".build/roster-sd-qa/staged"
SCALE = 2

sys.path.insert(0, str(GAME / "code"))
from pixel_assets import battle_atlas, pixel_asset
from character import ATTACK_HIT_FRAMES


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def head_mesh(guide):
    left, full_left, full_right, right = guide["head_columns"]
    crown = guide["crown"]
    top = crown - 16
    bottom = guide["fixed_below"]
    mesh = []
    for x in range(left, right):
        column = x + .5
        lift = min(1, (column - left) / (full_left - left), (right - column) / (right - full_right))
        fitted_crown = round(crown - guide["lift"] * lift)
        mesh.extend((
            ((x, top, x + 1, fitted_crown), (x, top, x, crown, x + 1, crown, x + 1, top)),
            ((x, fitted_crown, x + 1, bottom), (x, crown, x, bottom, x + 1, bottom, x + 1, crown)),
        ))
    return (left, top, right, bottom), mesh


def fit_head(original, motion, guide, *, attack):
    region, mesh = head_mesh(guide)
    rect = tuple(value * SCALE for value in region)
    atlas = original.copy()
    protected = guide.get("protect_blade", {}) if attack else {}
    for index, frame in enumerate(motion["frames"]):
        x, y, width, height = frame["rect"]
        cell = original.crop((x, y, x + width, y + height))
        native = cell.resize((width // SCALE, height // SCALE), Image.Resampling.NEAREST)
        # Preserve the original screen-pixel grid in both reflected and forward draws.
        warped = native.transform(native.size, Image.Transform.MESH, mesh, Image.Resampling.NEAREST)
        fitted = warped.resize(cell.size, Image.Resampling.NEAREST)
        if blade := protected.get(str(index)):
            x1, y1, x2, y2, thickness = blade
            keep = Image.new("L", native.size)
            ImageDraw.Draw(keep).line((x1, y1, x2, y2), fill=255, width=thickness)
            # Preserve the blade in place and suppress any resampled copy.
            pulled = keep.transform(keep.size, Image.Transform.MESH, mesh, Image.Resampling.NEAREST)
            mask = ImageChops.lighter(keep, pulled).resize(cell.size, Image.Resampling.NEAREST)
            fitted.paste(cell, mask=mask)
        atlas.paste(fitted.crop(rect), (x + rect[0], y + rect[1]))
    return atlas


def fit_body(atlas, motion, pivot, scale):
    fitted = Image.new("RGBA", atlas.size)
    for frame in motion["frames"]:
        x, y, width, height = frame["rect"]
        cell = atlas.crop((x, y, x + width, y + height))
        size = (round(width / SCALE * scale), round(height / SCALE * scale))
        body = native(cell, size)
        dx, dy = (round(value / SCALE * (1 - scale)) for value in pivot)
        registered = Image.new("RGBA", (width // SCALE, height // SCALE))
        registered.paste(body, (dx, dy))
        fitted.paste(registered.resize((width, height), Image.Resampling.NEAREST), (x, y))
    return fitted


def save_variant(atlas, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(".pending.png")
    atlas.save(temporary, optimize=True)
    temporary.replace(destination)


def build(destination):
    config = read_json(METADATA / "roster-sd-proportions.json")
    variants = []
    for slug in PROFILES:
        attack = read_json(METADATA / f"sprites/{slug}.json")
        idle = read_json(METADATA / f"idle/{attack.get('idle_animation_id', slug)}.json")
        profile = next(part for part in Path(idle["animations"]["front"]["file"]).parts if part.endswith(f"-{slug}"))
        scale = config["body_scale"].get(slug, 1.0)
        for view, state, motion, image in legacy_atlases(GAME, slug, idle, attack, ATTACK_HIT_FRAMES[profile]):
            path = GAME / motion["file"]
            if state == "attack":
                path = pixel_asset(path.with_name("attack-motion-sheet.png"))
            source = battle_atlas(path)
            variant = source.with_name(f"{source.stem}-sd.png").relative_to(GAME)
            if guide := config["profiles"].get(slug, {}).get(view):
                image = fit_head(image, motion, guide, attack=state == "attack")
            if scale != 1:
                image = fit_body(image, motion, idle["pivot"], scale)
            save_variant(image, destination / variant)
            variants.append(variant)
    return variants


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage-dir", type=Path, default=STAGE)
    parser.add_argument("--apply", action="store_true", help="Install the SD variants without overwriting the source atlases")
    args = parser.parse_args()
    variants = build(args.stage_dir)
    if args.apply:
        for variant in variants:
            destination = GAME / variant
            temporary = destination.with_suffix(".pending.png")
            destination.parent.mkdir(parents=True, exist_ok=True)
            copy2(args.stage_dir / variant, temporary)
            temporary.replace(destination)
    print(f"Built {len(variants)} SD combat variants in {GAME if args.apply else args.stage_dir}")


if __name__ == "__main__":
    main()
