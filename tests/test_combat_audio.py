import sys
import unittest
import wave
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import call, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game/code"))

from character import PURE_MEDICS, campaign_player
from combat_audio import CombatAudio, _ACTION_VOLUMES, _SOUND_DIRECTORY, _VOICES, _effect_cue
from combat_lab import CombatLab
from player_combat import HitEffect


class CombatAudioTests(unittest.TestCase):
    def setUp(self):
        with patch("combat_audio.pico2d.Mix_QuerySpec", return_value=0):
            self.audio = CombatAudio()
        self.audio._chunks = dict.fromkeys(_VOICES, object())
        self.combat = SimpleNamespace(effects=[], projectiles=[])
        self.play = self.enterContext(patch.object(self.audio, "_play", return_value=True))

    def test_thunder_combo_plays_two_distinct_cues_once_even_with_multiple_targets(self):
        for position in ((0, -1), (1, -1)):
            for delay, follow_up in ((.1872, False), (.3276, True)):
                self.combat.effects.append(HitEffect(
                    "23-thunder-fist", position, 0.0, .62, "down", "thunder-forms", 2,
                    visual_delay=delay, follow_up=follow_up,
                ))

        self.audio.update(self.combat, .1)
        self.play.assert_not_called()
        self.audio.update(self.combat, .19)
        self.audio.update(self.combat, .2)
        self.assertEqual(self.play.call_args_list, [call("23-thunder-fist-skill2")])
        self.audio.update(self.combat, .33)
        self.audio.update(self.combat, .4)
        self.assertEqual(self.play.call_args_list, [
            call("23-thunder-fist-skill2"), call("23-thunder-fist-skill2-follow-up"),
        ])

    def test_caster_skill_audio_tracks_pulses_and_bursts_with_multiple_targets(self):
        expected = {
            "24-ripple-mage": [call("24-ripple-mage-skill2")] * 3,
            "25-dream-mage": [call("25-dream-mage-skill2-seed"), call("25-dream-mage-skill2")],
        }
        for profile, cues in expected.items():
            with self.subTest(profile=profile):
                lab = CombatLab([campaign_player(profile)])
                self.assertTrue(lab.set_stars(2))
                self.assertTrue(lab.set_target_count(2))
                self.assertTrue(lab.cast_skill(2))
                with patch("combat_audio.monotonic", side_effect=lambda: lab.time):
                    for _ in range(180):
                        self.audio.update(lab.combat, lab.time, session=lab.player)
                        lab.update(1 / 60)
                self.assertEqual(self.play.call_args_list, cues)
                self.play.reset_mock()

    def test_dawn_opening_cue_survives_effect_expiry_but_not_practice_reset(self):
        self.combat.effects = [HitEffect("22-dawnblade", (0, 0), 0.0, .46, "down", "cast", 2)]
        self.audio.update(self.combat, 0, session=object())
        self.combat.effects.clear()
        self.audio.update(self.combat, .47, session=object())
        self.play.assert_not_called()

        same_practice = object()
        self.combat.effects = [HitEffect("22-dawnblade", (0, 0), 0.0, .46, "down", "cast", 2)]
        self.audio.update(self.combat, 0, session=same_practice)
        self.combat.effects.clear()
        self.audio.update(self.combat, .47, session=same_practice)
        self.play.assert_called_once_with("22-dawnblade-skill2")

    def test_devices_sound_on_placement_then_on_contact(self):
        expected = {
            "31-shamare": ("skill2", set()),
            "36-dorothy": ("skill2-arm", {"skill2"}),
            "37-ling": ("skill2-summon", {"skill2-bite", "skill2"}),
        }
        for profile, (placement, contacts) in expected.items():
            with self.subTest(profile=profile):
                lab = CombatLab([campaign_player(profile)])
                lab.set_stars(2)
                self.assertFalse(lab.cast_skill(2))
                self.audio.update(lab.combat, lab.time, session=lab.player)
                self.play.assert_not_called()
                self.assertTrue(lab.cast_skill(2, target_cell=tuple(lab.monsters[0].pos)))
                with patch("combat_audio.monotonic", side_effect=lambda: lab.time):
                    self.audio.update(lab.combat, lab.time, session=lab.player)
                    self.play.assert_called_once_with(f"{profile}-{placement}")
                    self.play.reset_mock()
                    for _ in range(60):
                        lab.update(1 / 60)
                        self.audio.update(lab.combat, lab.time, session=lab.player)
                    self.assertEqual({item.args[0] for item in self.play.call_args_list},
                                     {f"{profile}-{cue}" for cue in contacts})
                    self.play.reset_mock()

    def test_mixed_characters_keep_their_own_hits_when_a_frame_is_busy(self):
        for profile in ("0-swordsman", "1-guardian", "2-archer", "3-crossbowman"):
            self.combat.effects.append(HitEffect(profile, (0, -1), 0.0, .26, "down"))
        self.audio.update(self.combat, 0.0)
        self.assertEqual(self.play.call_count, 3)
        self.audio.update(self.combat, .016)
        self.assertEqual([cue.args[0] for cue in self.play.call_args_list], [
            "0-swordsman-hit", "1-guardian-hit", "2-archer-hit", "3-crossbowman-hit",
        ])

    def test_practice_basic_heals_use_a_different_cue_from_the_healers_attacks(self):
        for profile in ("4-cleric", "5-herbalist"):
            with self.subTest(profile=profile):
                lab = CombatLab([campaign_player(profile)])
                self.assertTrue(lab.basic_attack())
                for _ in range(90):
                    lab.update(1 / 60)
                    self.audio.update(lab.combat, lab.time, session=lab.player)
                self.play.assert_called_once_with(f"{profile}-basic-heal")
                self.play.reset_mock()

    def test_projectile_skill_uses_its_own_launch_then_plays_the_impact_on_arrival(self):
        for profile in ("2-archer", "3-crossbowman"):
            with self.subTest(profile=profile):
                lab = CombatLab([campaign_player(profile)])
                self.assertTrue(lab.set_stars(2))
                self.assertTrue(lab.set_target_count(3))
                self.assertTrue(lab.cast_skill(2))
                self.assertEqual(len(lab.combat.projectiles), 3 if profile == "2-archer" else 1)
                self.audio.update(lab.combat, lab.time, session=lab.player)
                self.play.assert_called_once_with(f"{profile}-skill2-launch")

                lab.update(.05)
                self.audio.update(lab.combat, lab.time, session=lab.player)
                self.play.assert_called_once_with(f"{profile}-skill2-launch")
                self.assertEqual(lab.monsters[0].hp, lab.monsters[0].maxHp)

                lab.update(.10)
                self.audio.update(lab.combat, lab.time, session=lab.player)
                self.assertEqual(self.play.call_args_list, [
                    call(f"{profile}-skill2-launch"), call(f"{profile}-skill2"),
                ])
                self.assertLess(lab.monsters[0].hp, lab.monsters[0].maxHp)
                self.play.reset_mock()

    def test_stationary_practice_target_can_be_pulled_and_play_the_gravity_skill(self):
        lab = CombatLab([campaign_player("14-gravity-warden")])
        self.assertTrue(lab.set_stars(2))
        target = lab.monsters[0]
        original_pos = tuple(target.pos)
        lab.update(.4)
        self.assertEqual(tuple(target.pos), original_pos)
        self.assertTrue(lab.cast_skill(2))
        self.audio.update(lab.combat, lab.time, session=lab.player)
        self.assertNotEqual(tuple(target.pos), original_pos)
        self.play.assert_called_once_with("14-gravity-warden-skill2")

    def test_action_feedback_keeps_its_channels_through_combat_cleanup(self):
        self.audio._channels = set(range(5, 11))
        self.audio._action_channels = {
            "deploy": 0, "retreat": 1, "defense-lost": 2, "ui-click": 3, "reward-pickup": 4,
        }
        chunks = {f"action-{action}": object() for action in self.audio._action_channels}
        self.audio._chunks.update(chunks)
        with (
            patch("combat_audio.pico2d.Mix_PlayChannel", side_effect=lambda channel, chunk, loops: channel) as play,
            patch("combat_audio.pico2d.Mix_HaltChannel") as halt,
        ):
            self.assertTrue(self.audio.play_action("deploy"))
            self.assertTrue(self.audio.play_action("retreat"))
            self.assertTrue(self.audio.play_action("defense-lost"))
            self.assertTrue(self.audio.play_action("ui-click"))
            self.assertTrue(self.audio.play_action("reward-pickup"))
            self.audio.leave_combat()
            self.assertEqual(play.call_args_list, [
                call(0, chunks["action-deploy"], 0),
                call(1, chunks["action-retreat"], 0),
                call(2, chunks["action-defense-lost"], 0),
                call(3, chunks["action-ui-click"], 0),
                call(4, chunks["action-reward-pickup"], 0),
            ])
            halt.assert_not_called()

    def test_healers_have_individual_basic_skill_and_signature_contacts(self):
        for profile in sorted(PURE_MEDICS | {"44-reed-flame"}):
            with self.subTest(profile=profile):
                basic = "ember-heal" if profile == "44-reed-flame" else "heal"
                for kind, slot, suffix in ((basic, None, "basic-heal"), ("buff", 1, "skill1"),
                                           ("cast", 2, "skill2")):
                    event = HitEffect(profile, (1, 1), 3, .5, "down", kind, slot)
                    cue, when = _effect_cue(event)
                    self.assertEqual((cue, when), (f"{profile}-{suffix}", 3))
                    self.assertIn(cue, _VOICES)
                self.assertEqual(f"{profile}-hit" in _VOICES, profile == "44-reed-flame")
        for profile, kind, suffix in (("42-lumen", "medic-cleanse", "skill2-cleanse"),
                                      ("44-reed-flame", "life-burn", "skill2-burn"),
                                      ("44-reed-flame", "life-burst", "skill2-burst")):
            event = HitEffect(profile, (1, 1), 3, .5, "down", kind, 2)
            cue, _ = _effect_cue(event)
            self.assertEqual(cue, f"{profile}-{suffix}")
            self.assertIn(cue, _VOICES)

    def test_each_active_voice_has_a_distinct_pcm_sample(self):
        fingerprints = set()
        for voice in (*_VOICES, *(f"action-{action}" for action in _ACTION_VOLUMES)):
            with self.subTest(voice=voice), wave.open(str(_SOUND_DIRECTORY / f"{voice}.wav"), "rb") as wav:
                self.assertEqual((wav.getnchannels(), wav.getsampwidth(), wav.getframerate()), (1, 2, 44100))
                pcm = wav.readframes(wav.getnframes())
                self.assertTrue(any(pcm))
                fingerprint = sha256(pcm).digest()
                self.assertNotIn(fingerprint, fingerprints)
                fingerprints.add(fingerprint)


if __name__ == "__main__":
    unittest.main()
