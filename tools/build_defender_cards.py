"""Build the defenders' portrait cards from their approved battle art."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

from build_arcane_mage_turnaround import split_turnaround


ROOT = Path(__file__).resolve().parents[1]
GAME = ROOT / "game"
PLAYER = Path("asset/character/player")
CARD_STAGE = ROOT / ".build/defender-costume-qa/cards-staged"
SKILLS = ROOT / "metadata/character/skills.json"
sys.path.insert(0, str(ROOT / "game/code"))
from character_skills import CHARACTER_SKILLS


DEFENDERS = {
    "11-field-medic": ("야전 방패병", "야전 응급처치", "회복", "#8ed8ac"),
    "12-bastion": ("철벽 수문장", "철벽 태세", "강화", "#eab67b"),
    "13-ember-bulwark": ("잿불 파수꾼", "잿불 폭발", "피해", "#fa9465"),
    "14-gravity-warden": ("중력 수호자", "중력 집결", "방해", "#9de5ef"),
    "15-stone-shell": ("현무 방벽", "현무 각질", "보호막", "#b4dda2"),
    "16-reprisal-guard": ("천둥 방패기사", "천둥 반격", "피해", "#f7dc85"),
    "17-rune-bastion": ("결계 대장", "결계 전개", "강화", "#c4adff"),
}


def approved_turnaround(slug, rig_root=ROOT):
    sprites = rig_root / "metadata/character/sprites" / f"{slug}.json"
    base = GAME / PLAYER / "icon/source" / slug / "turnaround.png"
    if not sprites.is_file():
        if rig_root != ROOT:
            raise FileNotFoundError(sprites)
        return base, None
    layer_rig = json.loads(sprites.read_text(encoding="utf-8")).get("layer_rig")
    if not layer_rig:
        return base, None
    rig = json.loads((rig_root / layer_rig).read_text(encoding="utf-8"))
    source = GAME / rig["source"] if rig.get("source") else base
    expected = rig.get("source_sha256")
    if expected and hashlib.sha256(source.read_bytes()).hexdigest() != expected:
        raise ValueError(f"The turnaround no longer matches the approved rig: {source}")
    return source, rig.get("source_columns")


def card_image(sprite, accent, *, deployment=False):
    background = Image.new("RGBA", (128, 128), "#222e44")
    paint = ImageDraw.Draw(background)
    paint.polygon(((0, 3), (55, 9), (128, 82), (128, 0)), "#2e4054")
    paint.polygon(((4, 26), (29, 9), (86, 85), (128, 79), (128, 124), (0, 128)), "#1b273a")
    paint.line(((0, 87), (37, 58), (67, 59), (127, 23)), fill="#3f5365", width=1)
    paint.line(((84, 16), (96, 12), (128, 40)), fill=accent, width=1)
    width, height = sprite.size
    crown = sprite.getchannel("A").crop((0, 0, width, round(height * .25)))
    head_left, _, head_right, _ = crown.point(lambda alpha: 255 if alpha >= 128 else 0).getbbox()
    head_center = (head_left + head_right) / 2
    crop_height = round(height * (.59 if deployment else .72))
    crop_width = max(crop_height, round((head_right - head_left) * 1.10))
    center = .8 * head_center + .2 * (width / 2)
    left = round(center - crop_width / 2)
    portrait = sprite.crop((left, 0, left + crop_width, crop_height))
    scale = min(124 / portrait.width, 122 / portrait.height)
    portrait = portrait.resize((round(portrait.width * scale), round(portrait.height * scale)), Image.Resampling.LANCZOS)
    background.alpha_composite(portrait, ((128 - portrait.width) // 2, 128 - portrait.height))
    return background


def skill_icon(kind, accent):
    image = Image.new("RGBA", (32, 32), "#1b2436")
    ink = ImageDraw.Draw(image)
    ivory = "#fff3cf"
    ink.polygon(((4, 9), (10, 3), (22, 3), (28, 9), (28, 22), (22, 28), (10, 28), (4, 22)),
                fill="#303d4f", outline="#50617d")
    if kind == "buff" or kind == "bastion-stance":
        ink.polygon(((7, 9), (16, 5), (25, 9), (23, 21), (16, 27), (9, 21)), accent)
        ink.polygon(((10, 11), (16, 8), (22, 11), (20, 20), (16, 24), (12, 20)), "#2c3645")
        if kind == "bastion-stance":
            ink.rectangle((13, 12, 19, 20), fill=ivory)
            ink.line((15, 13, 15, 19), fill=accent)
        else:
            ink.line(((12, 16), (16, 20), (21, 12)), fill=ivory, width=2)
    elif kind == "field-aid":
        ink.ellipse((6, 6, 25, 25), outline=accent, width=2)
        ink.rectangle((13, 10, 18, 21), fill=ivory)
        ink.rectangle((10, 13, 21, 18), fill=ivory)
    elif kind == "ember-burst":
        ink.polygon(((5, 21), (11, 16), (10, 7), (16, 11), (21, 4), (23, 12), (27, 17),
                     (24, 24), (17, 27), (9, 25)), accent)
        ink.polygon(((11, 22), (16, 16), (18, 18), (21, 13), (23, 20), (20, 24), (15, 25)), ivory)
    elif kind == "gravity-pull":
        ink.ellipse((5, 5, 26, 26), outline=accent, width=2)
        ink.polygon(((5, 13), (12, 13), (12, 10), (16, 16), (12, 22), (12, 19), (5, 19)), ivory)
        ink.polygon(((27, 13), (21, 13), (21, 10), (17, 16), (21, 22), (21, 19), (27, 19)), accent)
    elif kind == "stone-shell":
        ink.polygon(((6, 13), (12, 5), (23, 6), (26, 17), (20, 25), (9, 24)), accent)
        ink.line(((17, 5), (14, 13), (20, 15), (14, 19), (15, 25)), fill="#324c54", width=2)
        ink.line(((9, 13), (12, 9), (14, 8)), fill=ivory)
    elif kind == "thunder-reprisal":
        ink.polygon(((6, 11), (12, 7), (18, 9), (23, 6), (27, 14), (23, 22), (16, 27), (8, 21)),
                    "#485982", outline=accent)
        ink.polygon(((17, 6), (10, 17), (15, 17), (12, 25), (23, 13), (17, 13)), ivory)
    elif kind == "rune-ward":
        ink.line(((7, 20), (7, 14), (11, 9), (16, 5), (21, 9), (25, 14), (25, 20)), fill=accent, width=2)
        ink.polygon(((16, 8), (22, 16), (16, 22), (10, 16)), outline=ivory)
        ink.ellipse((6, 19, 26, 26), outline=accent, width=2)
        ink.rectangle((15, 15, 17, 17), fill=ivory)
    return image.resize((128, 128), Image.Resampling.NEAREST)


def build_portraits(profiles, destination, rig_root):
    cards = {}
    for profile in profiles:
        slug = profile.split("-", 1)[1]
        accent = DEFENDERS[profile][3]
        source, columns = approved_turnaround(slug, rig_root)
        front = split_turnaround(source, view_columns=columns)[0]
        cards[profile] = {
            "shop-portrait.png": card_image(front, accent),
            "deployment-square.png": card_image(front, accent, deployment=True),
        }
    for profile, images in cards.items():
        directory = destination / PLAYER / "main" / profile / "skill/profile"
        directory.mkdir(parents=True, exist_ok=True)
        for filename, image in images.items():
            image.save(directory / filename, optimize=True)


def build_skills(profiles):
    metadata = json.loads(SKILLS.read_text(encoding="utf-8"))
    existing_names = {entry["id"]: entry["name"] for entry in metadata["characters"]}
    replacements = {}
    for profile in profiles:
        default_name, special, kind, accent = DEFENDERS[profile]
        slug = profile.split("-", 1)[1]
        name = existing_names.get(slug, default_name)
        icon_directory = GAME / PLAYER / "main" / profile / "skill/icon"
        icon_directory.mkdir(parents=True, exist_ok=True)
        skills = []
        for slot, skill in enumerate(CHARACTER_SKILLS[profile], 1):
            icon = icon_directory / f"{skill.id}.png"
            skill_icon(skill.effect, accent).save(icon, optimize=True)
            skills.append({"id": skill.id, "name": "철갑 태세" if slot == 1 else special,
                           "type": "강화" if slot == 1 else kind, "effect": [skill.detail],
                           "icon_file": icon.relative_to(GAME).as_posix()})
        replacements[slug] = {"id": slug, "name": name, "class": "디펜더", "skills": skills}
    metadata["characters"] = [replacements.pop(entry["id"], entry) for entry in metadata["characters"]]
    metadata["characters"].extend(replacements.values())
    metadata["skill_count"] = sum(len(entry["skills"]) for entry in metadata["characters"])
    SKILLS.write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", action="append", choices=DEFENDERS, help="Build selected defenders only")
    parser.add_argument("--stage", action="store_true", help="Stage portraits for review without changing live files")
    parser.add_argument("--rig-root", type=Path, help="Project root containing alternative staged rig metadata")
    parser.add_argument("--portraits-only", action="store_true", help="Leave the skill icons and UI metadata intact")
    options = parser.parse_args()
    if options.rig_root and not options.stage:
        parser.error("--rig-root requires --stage")
    profiles = tuple(dict.fromkeys(options.profile or DEFENDERS))
    build_portraits(profiles, CARD_STAGE if options.stage else GAME, options.rig_root or ROOT)
    if not options.stage and not options.portraits_only:
        build_skills(profiles)


if __name__ == "__main__":
    main()
