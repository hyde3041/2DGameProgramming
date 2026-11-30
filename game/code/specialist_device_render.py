"""Persistent device art and placement footprints, shared by battle and the lab."""

from functools import lru_cache
from math import sin
from pathlib import Path

import pico2d
import sniper_art
import specialist_art

from skill_range_render import draw_skill_cells, draw_skill_radius
from specialist_devices import trap_cells


DEVICE_DIRECTORY = Path(__file__).resolve().parents[1] / "asset/character/player/special_devices"
DEVICE_SIZE = {"doll": 31, "trap": 31, "dragon": 43, "greater-dragon": 57}


@lru_cache(maxsize=4)
def _image(kind):
    return pico2d.load_image(str(DEVICE_DIRECTORY / f"{kind}.png"))


def release_device_images():
    _image.cache_clear()


def draw_device(device, now, foot):
    x, y, scale = foot
    kind = device.sprite
    if kind in ("typewriter", "tactical-wall"):
        sniper_art.draw_device(device, now, foot)
        return
    image = _image(kind)
    size = DEVICE_SIZE[kind] * scale
    width = max(1, round(size * image.w / max(image.w, image.h)))
    height = max(1, round(size * image.h / max(image.w, image.h)))
    if kind == "doll":
        y += round(2 + 1.5 * sin((now - device.created) * 4))
    elif kind == "trap" and device.detonate_at < float("inf"):
        height += round(2 * (1 + sin(now * 35)))
    elif device.body is not None:
        swing = max(0.0, 1 - abs(now - device.last_attack - .14) / .14)
        x += round(6 * scale * device.facing * swing)
        y += round(2 * swing)
    image.clip_composite_draw(0, 0, image.w, image.h, 0, "h" if device.facing < 0 else "",
                              round(x), round(y + height / 2 - 3 * scale), width, height)
    specialist_art.draw_device_accent(device, now, foot)


def draw_device_previews(devices, owner, skill, hovered, allies, ground, *, tile_polygon, ground_position):
    valid = {cell for cell in ground if not devices.placement_issue(owner, skill, cell, allies, ground)}
    if valid:
        draw_skill_cells(valid, tile_polygon=tile_polygon, style="support")
    if hovered not in valid:
        return valid
    draw_skill_cells((hovered,), tile_polygon=tile_polygon, added=(hovered,), style="support")
    if skill.effect == "typewriter":
        draw_skill_cells(owner.attack_cells(pos=hovered), tile_polygon=tile_polygon, style="damage")
    elif skill.effect == "resonance-trap":
        draw_skill_cells(trap_cells(hovered), tile_polygon=tile_polygon, style=skill.id)
    else:
        center = devices.preview_center(owner, skill, hovered)
        draw_skill_radius(center, skill.radius, screen_position=ground_position, style=skill.id)
    return valid
