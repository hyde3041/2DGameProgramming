import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game/code"))

from background_music import BackgroundMusic


class BackgroundMusicTests(unittest.TestCase):
    def setUp(self):
        self.mixer = self.enterContext(patch("background_music.pico2d"))
        self.mixer.Mix_QuerySpec.return_value = 1
        self.mixer.Mix_LoadMUS.side_effect = lambda path: Path(path.decode()).stem
        self.mixer.Mix_FadeInMusic.return_value = 0
        self.mixer.Mix_FadeOutMusic.return_value = 1
        self.mixer.Mix_PlayingMusic.return_value = 1

    def test_latest_scene_takes_over_only_when_the_previous_track_is_done_fading(self):
        music = BackgroundMusic()
        music.update("route")
        music.update("route")
        self.mixer.Mix_FadeInMusic.assert_called_once_with("route", -1, 330)

        music.update("battle")
        music.update("boss")
        self.mixer.Mix_FadeOutMusic.assert_called_once_with(200)
        self.assertEqual(self.mixer.Mix_FadeInMusic.call_count, 1)

        self.mixer.Mix_PlayingMusic.return_value = 0
        music.update("boss")
        self.mixer.Mix_FadeInMusic.assert_called_with("boss", -1, 330)
        self.assertEqual(self.mixer.Mix_FadeInMusic.call_count, 2)

    def test_practice_volume_changes_without_restarting_a_battle_track(self):
        music = BackgroundMusic()
        music.update("battle", practice=True)
        self.mixer.Mix_VolumeMusic.assert_called_once_with(19)
        music.update("battle")
        self.mixer.Mix_VolumeMusic.assert_called_with(29)
        self.mixer.Mix_FadeInMusic.assert_called_once_with("battle", -1, 330)

    def test_close_halts_music_before_releasing_tracks(self):
        order = Mock()
        order.attach_mock(self.mixer.Mix_HaltMusic, "halt")
        order.attach_mock(self.mixer.Mix_FreeMusic, "free")
        music = BackgroundMusic()
        music.update("route")
        music.close()
        music.close()
        self.assertEqual([call[0] for call in order.mock_calls], ["halt", "free", "free", "free"])

    def test_missing_audio_device_keeps_music_silent(self):
        self.mixer.Mix_QuerySpec.return_value = 0
        music = BackgroundMusic()
        music.update("route")
        music.close()
        self.mixer.Mix_LoadMUS.assert_not_called()
        self.mixer.Mix_FadeInMusic.assert_not_called()
        self.mixer.Mix_HaltMusic.assert_not_called()


if __name__ == "__main__":
    unittest.main()
