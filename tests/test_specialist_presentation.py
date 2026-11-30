from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game/code"))

from character import ATTACK_FRAME_COUNT, ATTACK_HIT_FRAMES
from skill_motion import sample_skill_pose, skill_cast_duration
from specialist_art import SKILL_PROFILE
from specialist_combat import RELEASE


class SpecialistPresentationTests(unittest.TestCase):
    def test_channel_pulses_use_the_impact_cel_on_the_damage_tick(self):
        for skill in ("shadow-corrosion", "tidal-vortex", "antigravity-field"):
            with self.subTest(skill=skill):
                hit = ATTACK_HIT_FRAMES[SKILL_PROFILE[skill]]
                timing = {"hit_phase": hit / ATTACK_FRAME_COUNT}
                first = sample_skill_pose(skill, RELEASE / skill_cast_duration(skill), **timing)
                repeated = sample_skill_pose(skill, 0, mode="attack", release_phase=.12, **timing)
                for pose in (first, repeated):
                    self.assertEqual((pose.action, int(pose.frame * ATTACK_FRAME_COUNT)), ("attack", hit))
