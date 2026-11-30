"""Weapon flashes, flying objects and two-stage impacts from the expedition VFX sheets."""

from functools import lru_cache

import pico2d

from character import MAGE_PROFILES, MEDIC_BASE_STATS, SNIPER_BASE_STATS, SPECIALIST_BASE_STATS
from pixel_assets import ASSET_ROOT


PROFILES = MAGE_PROFILES.difference({"6-frost-mage", "10-arcane-mage"}).union(
    SPECIALIST_BASE_STATS, MEDIC_BASE_STATS, SNIPER_BASE_STATS)
CELL = 64


@lru_cache(maxsize=len(PROFILES))
def _sheet(profile):
    return pico2d.load_image(str(ASSET_ROOT / "effect" / "illustrated" / f"{profile}.png"))


def release():
    _sheet.cache_clear()


def draw_cel(profile, cel, x, y, diameter, *, angle=0., opacity=1., flip=""):
    if opacity <= 0 or diameter < 1:
        return
    sheet = _sheet(profile)
    sheet.opacify(min(1., opacity))
    try:
        sheet.clip_composite_draw(cel*CELL, 0, CELL, CELL, angle, flip,
                                  round(x), round(y), round(diameter), round(diameter))
    finally:
        sheet.opacify(1.)


def draw_source(profile, x, y, scale, progress, *, angle=0.):
    if 0 <= progress < 1:
        draw_cel(profile, 0, x, y, (25 + 13*progress)*scale, angle=angle, opacity=(1-progress)**.72)


def draw_flight(profile, x, y, scale, angle, *, awakened=False):
    draw_cel(profile, 1, x, y, (45 if awakened else 32)*scale, angle=angle)


def draw_contact(profile, x, y, scale, progress, *, awakened=False, flip=""):
    if not 0 <= progress < 1:
        return
    peak = 4 if awakened else 2
    diameter = (65 if awakened else 41)*scale
    # Keep the solid core on the contact point. Only detached fragments rise.
    if progress < .53:
        weight = min(1., (.53-progress)/.21)
        draw_cel(profile, peak, x, y, diameter*(.81+.20*min(1.,progress/.20)),
                 opacity=weight, flip=flip)
    if progress > .32:
        drift = (progress-.32)/.68
        weight = min(1., (progress-.32)/.21, (1-progress)/.48)
        draw_cel(profile, peak+1, x, y+6*scale*drift, diameter*(1+.19*drift),
                 opacity=weight, flip=flip)
