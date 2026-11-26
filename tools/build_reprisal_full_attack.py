"""Read the Thunder Shield Knight's registered, indivisible attack cels."""

from pathlib import Path

from PIL import Image

from build_arcane_mage_turnaround import GRID, VIEWS


FULL_ATTACK = Path("asset/character/player/icon/source/reprisal-guard/attack-full-v1")
ATTACK_SOURCE_FILES = {"front": "front.png", "back": "back.png", "side": "side-body-fit.png"}
# The source strip is gather, draw back, high guard, impact, follow-through, recover.
# None reuses the approved neutral cel. Each hold remains an integral 16 FPS frame.
CEL_ORDER = (None, None, 0, 0, 1, 2, 2, 3, 4, 4, 4, 5, 5, None, None, None)


def full_attack_strips(game):
    strips = {view: game / FULL_ATTACK / ATTACK_SOURCE_FILES[view] for view in VIEWS}
    present = {view for view, path in strips.items() if path.is_file()}
    if not present:
        return None
    if present != set(VIEWS):
        missing = ", ".join(view for view in VIEWS if view not in present)
        raise ValueError(f"Incomplete Thunder Shield Knight full attack: missing {missing} strips")
    return strips


def read_registered_cels(strip_path):
    """Read six complete 160px cels without changing the registered artwork."""
    with Image.open(strip_path) as strip:
        if strip.mode != "RGBA" or strip.size != (6 * GRID, GRID):
            raise ValueError(f"{strip_path} must be a {6 * GRID}×{GRID} RGBA strip of six registered cels")
        return [
            strip.crop((index * GRID, 0, (index + 1) * GRID, GRID))
            for index in range(6)
        ]


def read_full_attack(strip_path, neutral):
    """Frame the source as complete cels at the registered position."""
    cels = read_registered_cels(strip_path)
    return [neutral if index is None else cels[index] for index in CEL_ORDER]
