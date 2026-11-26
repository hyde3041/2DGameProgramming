"""Fit the arcane mage portrait and draw its focus icon for the game UI."""

from pathlib import Path

from PIL import Image, ImageDraw


PLAYER = Path(__file__).resolve().parents[1] / "game/asset/character/player"
SOURCE = PLAYER / "icon/source/arcane-mage/portrait.png"
SKILL = PLAYER / "main/10-arcane-mage/skill"
CARD_SIZE = (128, 128)


def draw_focus_icon():
    image = Image.new("RGBA", (32, 32), "#1b2036")
    paint = ImageDraw.Draw(image)
    paint.polygon(((5, 10), (12, 4), (20, 4), (27, 10), (27, 22), (20, 28), (12, 28), (5, 22)),
                  fill="#2e2c50", outline="#5e537f")
    paint.line(((6, 18), (9, 13), (14, 11), (22, 11), (26, 13)), fill="#af76dd", width=2)
    paint.line(((26, 15), (24, 21), (18, 24), (11, 23), (7, 21)), fill="#79529e", width=2)
    paint.polygon(((16, 5), (19, 12), (25, 16), (19, 19), (16, 27), (13, 19), (7, 16), (13, 13)),
                  fill="#ab76e0", outline="#533e76")
    paint.polygon(((16, 9), (18, 14), (21, 16), (18, 18), (16, 23), (14, 18), (11, 16), (14, 14)),
                  fill="#f0d6ff")
    paint.rectangle((15, 15, 17, 17), fill="#fff8eb")
    paint.point(((6, 7), (25, 6), (23, 26), (8, 26)), fill="#bf8ded")
    return image.resize(CARD_SIZE, Image.Resampling.NEAREST)


def main():
    profiles = SKILL / "profile"
    profiles.mkdir(parents=True, exist_ok=True)
    with Image.open(SOURCE) as source:
        portrait = source.convert("RGB")
    portrait.resize(CARD_SIZE, Image.Resampling.LANCZOS).save(profiles / "shop-portrait.png", optimize=True)
    width, height = portrait.size
    side = round(min(width, height) * .79)
    left, top = (width - side) // 2, round(height * .015)
    portrait.crop((left, top, left + side, top + side)).resize(CARD_SIZE, Image.Resampling.LANCZOS).save(
        profiles / "deployment-square.png", optimize=True,
    )
    icons = SKILL / "icon"
    icons.mkdir(parents=True, exist_ok=True)
    draw_focus_icon().save(icons / "arcane-focus.png", optimize=True)


if __name__ == "__main__":
    main()
