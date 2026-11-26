"""Register the party and mine creatures to the same ink and material palette."""

from bisect import bisect_right
from functools import lru_cache

from PIL import Image


def ramp(colors):
    return tuple(tuple(bytes.fromhex(color)) for color in colors.split())


INK = ramp("161f2d 223142")
RAMPS = {
    "slate": ramp("161f2d 263749 35495c 465d6e 597281 6d8993 89a3a7 a1b8b8 c2cfca e5e6d9"),
    "silver": ramp("161f2d 273444 3f4758 535b6a 6a7381 889398 a8b0b5 c6caca dde0d7 f1f0e4"),
    "navy": ramp("161f2d 202e46 293e59 375477 456796 567fac 739bc4 92b6d6 b3ccdf d8e5e7"),
    "aqua": ramp("161f2d 1b3544 25505c 2d6b70 3a8b87 4dab9f 6ec7b0 91dbc5 b9efda dff9e8"),
    "olive": ramp("161f2d 26383b 355049 46674e 5f8054 799958 9cb267 b7c680 d3d69b e9e5bc"),
    "moss": ramp("161f2d 26383b 355049 476350 607b58 789157 91a766 aab976 c8cb90 e0ddb0"),
    "violet": ramp("161f2d 2b2f4a 414062 56507a 706192 8b76aa a390c3 bcaed4 d3c7e3 ece0ef"),
    "wine": ramp("211f2d 392a43 543950 703c55 924353 b55761 cf777b e09494 eaafaa f5cbc0"),
    "leather": ramp("161f2d 352e3a 4e3e44 64504d 826351 a17b61 be9476 d5ac8f e9c4ab f4dbc7"),
    "brass": ramp("161f2d 392e34 563f3b 74513f 936346 b88150 cd9a5d e1b675 edcc8e f9dfa7"),
    "bronze": ramp("161f2d 3b3438 584743 725b4c 906c51 aa815a c29a6b dcb383 eacc9e f6dfb6"),
    "copper": ramp("161f2d 442e39 633e42 854846 a9554e c96b53 df8765 eea682 f4bea0 f8d5b7"),
    "bone": ramp("161f2d 333440 4b4b52 665f61 827571 a28d7c bba68c d2bea0 e6d3b2 f2e4cd"),
    "skin": ramp("161f2d 3b303e 5b414d 745456 8b6966 b18679 cea396 e2baa6 efcdbb f8e1d2"),
    "pearl": ramp("161f2d 333346 4a4358 625569 7a677b 938096 b2a1af c8b8c8 e3d4da f5e7e5"),
    "ash": ramp("161f2d 353540 4a454d 61595f 7a6d72 97878a b1a1a0 c6b6b2 dacac2 ebe0d9"),
}
PLAYER_STEPS = (30, 51, 74, 99, 126, 152, 178, 207, 235)
MONSTER_STEPS = (24, 38, 54, 72, 91, 111, 137, 163, 191)


def lightness(r, g, b):
    return (3 * r + 6 * g + b) // 10


@lru_cache(maxsize=8192)
def party_material(color):
    r, g, b = color
    light = lightness(r, g, b)
    shade = bisect_right(PLAYER_STEPS, (light * 4 + max(color)) // 5)
    if max(color) - min(color) < 12:
        material = "silver"
    elif b > r + 12 and g > r + 9:
        material = "navy" if b > g + 9 else "aqua"
    elif b > r + 8 and b > g + 9:
        material = "violet"
    elif g > r + 5 and g > b + 7:
        material = "olive"
    elif r > g + 13 and b >= g - 8:
        material = "wine"
    elif r > g + 11 and g > b + 5:
        if light >= 170:
            material = "skin" if r > b + 39 else "bone"
        elif g > b + 28 and r - g < g - b + 9:
            material = "brass"
        elif r - g >= 38:
            material = "copper"
        else:
            material = "leather"
    elif r > b + 10:
        material = "bone"
    elif r > g + 3 and b > g + 5:
        material = "pearl"
    else:
        material = "slate"
    return material, shade


@lru_cache(maxsize=8192)
def mine_material(profile, color):
    r, g, b = color
    light = lightness(r, g, b)
    shade = bisect_right(MONSTER_STEPS, light)
    if g >= r + 11 and b >= r + 8:
        material = "aqua"
        shade = min(9, shade + 1)
    elif profile == "9-goblin-scout":
        if g > b + 11 and r < g + 15:
            material = "moss"
        elif r > b + 17:
            material = "bronze" if light > 76 else "leather"
        else:
            material = "slate"
    elif profile == "10-armored-skeleton":
        if light >= 103 and r > g + 7 and g > b + 5:
            material = "bone"
        elif r > g + 10 and b >= g + 2:
            material = "wine"
        else:
            material = "silver"
    elif r > g + 7 and r > b + 16:
        material = "bronze"
    else:
        material = "slate"
    return material, shade


CARDINAL = ((-1, 0), (1, 0), (0, -1), (0, 1))


@lru_cache(maxsize=64)
def style_frame(data, size, pivot, kind, profile):
    """Repaint color clusters on the two-texel grid, retaining the input opacity exactly."""
    frame = Image.frombytes("RGBA", size, data)
    x_offset, y_offset = (value % 2 for value in pivot)
    width, height = ((length - offset) // 2 for length, offset in zip(size, (x_offset, y_offset)))
    larger_size = (width * 2, height * 2)
    area = frame.crop((x_offset, y_offset, x_offset + larger_size[0], y_offset + larger_size[1]))
    source = area.resize((width, height), Image.Resampling.NEAREST)
    bounds = source.getchannel("A").getbbox()
    if not bounds:
        return frame

    pixels = source.load()
    styles = {}
    monster = kind == "monster"
    left, top, right, bottom = bounds
    for y in range(top, bottom):
        for x in range(left, right):
            r, g, b, alpha = pixels[x, y]
            if not alpha:
                continue
            if monster:
                material, shade = mine_material(profile, (r, g, b))
            else:
                material, shade = party_material((r, g, b))
                if profile == "1-guardian" and y * 2 < pivot[1] - 72 and abs(r - b) < 44 and abs(r - g) < 32:
                    material = "ash"
            styles[x, y] = material, shade

    for (x, y), (material, shade) in styles.items():
        boundary = any((x + dx, y + dy) not in styles for dx, dy in CARDINAL)
        if shade == 0 or (boundary and (monster or shade < 3)):
            color = INK[1] if monster and shade > 1 else INK[0]
        else:
            if monster and material != "aqua":
                # Let large plates and cloth read as masses rather than isolated speckles.
                neighbors = [styles.get((x + dx * 2, y + dy * 2)) for dx, dy in CARDINAL]
                nearby_shades = sorted(neighbor[1] for neighbor in neighbors
                                       if neighbor and neighbor[0] == material)
                if len(nearby_shades) >= 3:
                    median = nearby_shades[len(nearby_shades) // 2]
                    shade = min(median + 1, max(median - 1, shade))
                if 3 <= shade <= 7 and ((x - 2, y) not in styles or (x, y - 2) not in styles):
                    shade += 1
            color = RAMPS[material][shade]
        pixels[x, y] = (*color, pixels[x, y][3])

    frame.paste(source.resize(larger_size, Image.Resampling.NEAREST), (x_offset, y_offset))
    return frame
