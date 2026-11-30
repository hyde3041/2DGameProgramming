"""The expedition relic catalog and offer rules."""

import json
from dataclasses import dataclass
from pathlib import Path
from random import sample


GAME_DIRECTORY = Path(__file__).resolve().parents[1]
CATALOG_PATH = GAME_DIRECTORY.parent / "metadata/item/relics.json"
RARE_RELICS = frozenset({5, 6, 10, 16, 17, 20, 23, 24})
TACTICAL_RELICS = frozenset({4, 7, 12, 13, 14, 15, 19, 21, 22})


@dataclass(frozen=True)
class Relic:
    number: int
    name: str
    effect: str
    category: str
    icon: Path
    price: int


def _load_relics():
    metadata = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    catalog = {}
    for entry in metadata["relics"]:
        number = entry["number"]
        price = 8 if number in RARE_RELICS else 6 if number in TACTICAL_RELICS else 4
        catalog[number] = Relic(
            number, entry["name"], entry["effect"], entry["category"],
            GAME_DIRECTORY / entry["icon"], price,
        )
    return catalog


RELICS = _load_relics()


def roll_relics(available, *, count=3, exclude=()):
    excluded = set(exclude)
    candidates = [number for number in available if number not in excluded]
    return tuple(sample(candidates, min(count, len(candidates))))


def stock_relic_shop(available, *, seeded=(), existing=None, capacity=3):
    """Set up a shelf and retain its slots when items sell or capacity grows."""
    if existing is None:
        stock = tuple(number for number in dict.fromkeys(seeded) if number in available)[:capacity]
    else:
        stock = tuple(number if number in available else None for number in existing)
    return stock + roll_relics(available, count=max(0, capacity - len(stock)), exclude=stock)
