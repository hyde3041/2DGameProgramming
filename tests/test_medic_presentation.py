"""Check the four practice facings and the release cels used by medic bursts."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game/code"))

from character import ATTACK_FRAME_COUNT, ATTACK_HIT_FRAMES, MEDIC_BASE_STATS, PURE_MEDICS, campaign_player
from character_skills import MEDIC_RELEASE, MEDIC_SIGNATURES
from combat_lab import CombatLab, FACING_OFFSETS
from skill_motion import sample_skill_pose, skill_cast_duration


class MedicPresentationTests(unittest.TestCase):
    def test_hands_reach_release_cel_on_first_and_repeated_pulses(self):
        for profile, skill in MEDIC_SIGNATURES.items():
            hit = ATTACK_HIT_FRAMES[profile]
            timing = {"hit_phase": hit / ATTACK_FRAME_COUNT}
            when = 0 if skill.id == "unstable-plasma" else MEDIC_RELEASE / skill_cast_duration(skill.id)
            for facing in FACING_OFFSETS:
                with self.subTest(skill=skill.id, facing=facing):
                    first = sample_skill_pose(skill.id, when, direction=facing, **timing)
                    repeat = sample_skill_pose(skill.id, 0, mode="attack", direction=facing, **timing)
                    for pose in (first, repeat):
                        self.assertEqual((pose.action, int(pose.frame * ATTACK_FRAME_COUNT)), ("attack", hit))

    def test_facing_changes_keep_three_patients_and_a_valid_skill_target(self):
        roster = ("1-guardian", "0-swordsman", "2-archer", *MEDIC_BASE_STATS)
        lab = CombatLab([campaign_player(profile) for profile in roster])
        lab.set_target_count(3)
        lab.set_stars(2)
        for profile in MEDIC_BASE_STATS:
            lab.select(profile)
            for facing in FACING_OFFSETS:
                with self.subTest(profile=profile, facing=facing):
                    lab.set_direction(facing)
                    lab.reset()
                    self.assertEqual(len(lab.player.wounded_allies_in_range(lab.characters)), 3)
                    if profile in PURE_MEDICS:
                        self.assertEqual(len(lab.monsters), 1)
                        self.assertTrue(lab.receive_hit())
                        # Healing can start even with an empty enemy list.
                        lab.monsters.clear()
                    self.assertTrue(lab.basic_attack())
                    before = sum(unit.hp for unit in lab.characters)
                    lab.update(1.7)
                    self.assertGreater(sum(unit.hp for unit in lab.characters), before)
                    lab.reset()
                    self.assertTrue(lab.cast_skill(2))
                    lab.update(.27)
                    kinds = {effect.kind for effect in lab.combat.effects}
                    expected = {"40-warfarin":"medic-plasma", "42-lumen":"medic-cleanse", "44-reed-flame":"life-burst"}
                    self.assertIn(expected.get(profile,"medic-heal"), kinds)
