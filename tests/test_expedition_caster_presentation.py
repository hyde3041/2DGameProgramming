import json
from pathlib import Path
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "game/code"))

from attack_effects import projectile_release_offset
from character import ATTACK_FRAME_COUNT, ATTACK_HIT_FRAMES
from character_skills import CASTER_PULSE_INTERVALS, CASTER_RELEASE, character_skill
from combat_audio import _effect_cue
from expedition_spell_art import PROFILE_SKILL
from player_combat import HitEffect
from skill_motion import sample_skill_pose, skill_cast_duration


class ExpeditionCasterPresentationTests(unittest.TestCase):
    def test_each_pulse_meets_its_own_contact_cel(self):
        for profile, key in PROFILE_SKILL.items():
            skill, frame = character_skill(profile, 2), ATTACK_HIT_FRAMES[profile]
            with self.subTest(profile=profile):
                for n in range(skill.hit_count):
                    release = CASTER_RELEASE + n * CASTER_PULSE_INTERVALS[key]
                    pose = sample_skill_pose(key, release / skill_cast_duration(key),
                                             hit_phase=frame / ATTACK_FRAME_COUNT)
                    self.assertEqual((pose.action, int(ATTACK_FRAME_COUNT * pose.frame)), ("attack", frame))

    def test_basic_launch_uses_the_registered_weapon_in_each_direction(self):
        for profile in ("24-ripple-mage", "25-dream-mage", *PROFILE_SKILL):
            slug = profile.partition("-")[2]
            atlas = json.loads((ROOT / f"metadata/character/sprites/{slug}.json").read_text(encoding="utf-8"))
            for direction, view in (("down", "front"), ("up", "back"), ("right", "side"), ("left", "side")):
                with self.subTest(profile=profile, direction=direction):
                    x, y = atlas["release_points"][view]
                    px, py = atlas["pivot"]
                    ox, oy = projectile_release_offset(profile, direction)
                    self.assertEqual(px + 2 * (-ox if direction == "left" else ox), x)
                    self.assertEqual(py - 2 * oy, y)

    def test_first_skill_contacts_and_dispelled_missiles_get_their_own_audio(self):
        for profile in PROFILE_SKILL:
            for slot, cue in ((None, "hit"), (1, "skill1"), (2, "skill2")):
                with self.subTest(profile=profile, slot=slot):
                    effect = HitEffect(profile, (4, 3), 1.5, .4, "right", "hit", slot)
                    self.assertEqual(_effect_cue(effect), (f"{profile}-{cue}", 1.5))
        dispel = HitEffect("30-elegy-mage", (4, 3), 5.0, .46, "right", "elegy-dispel", 2)
        self.assertEqual(_effect_cue(dispel), ("30-elegy-mage-dispel", 5.0))
