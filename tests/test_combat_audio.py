import sys
import unittest
import wave
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import call, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game/code"))

from combat_audio import CombatAudio, _SOUND_DIRECTORY, _VOICES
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

    def test_mixed_characters_keep_their_own_hits_when_a_frame_is_busy(self):
        for profile in ("0-swordsman", "1-guardian", "2-archer", "3-crossbowman"):
            self.combat.effects.append(HitEffect(profile, (0, -1), 0.0, .26, "down"))
        self.audio.update(self.combat, 0.0)
        self.assertEqual(self.play.call_count, 3)
        self.audio.update(self.combat, .016)
        self.assertEqual([cue.args[0] for cue in self.play.call_args_list], [
            "0-swordsman-hit", "1-guardian-hit", "2-archer-hit", "3-crossbowman-hit",
        ])

    def test_each_active_voice_has_a_distinct_pcm_sample(self):
        fingerprints = set()
        for voice in _VOICES:
            with self.subTest(voice=voice), wave.open(str(_SOUND_DIRECTORY / f"{voice}.wav"), "rb") as wav:
                self.assertEqual((wav.getnchannels(), wav.getsampwidth(), wav.getframerate()), (1, 2, 44100))
                pcm = wav.readframes(wav.getnframes())
                self.assertTrue(any(pcm))
                fingerprint = sha256(pcm).digest()
                self.assertNotIn(fingerprint, fingerprints)
                fingerprints.add(fingerprint)


if __name__ == "__main__":
    unittest.main()
