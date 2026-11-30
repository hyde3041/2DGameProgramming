"""Regenerate the character combat sound bank."""

from pathlib import Path

from character_sound_recipes_casters import generate as generate_casters
from character_sound_recipes_defenders import generate as generate_defenders
from character_sound_recipes_early import generate as generate_early
from character_sound_recipes_guards import generate as generate_guards
from character_sound_recipes_medics import generate as generate_medics
from character_sound_recipes_snipers import generate as generate_snipers
from character_sound_recipes_specialists import generate as generate_specialists


DESTINATION = Path(__file__).resolve().parents[1] / "game/asset/audio/combat"


if __name__ == "__main__":
    generate_early(DESTINATION)
    generate_defenders(DESTINATION)
    generate_guards(DESTINATION)
    generate_casters(DESTINATION)
    generate_specialists(DESTINATION)
    generate_medics(DESTINATION)
    generate_snipers(DESTINATION)
