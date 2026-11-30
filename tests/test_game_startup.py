"""Exercise the normal game entry point outside the project directory."""

import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


def _probe_game_startup():
    from ctypes import byref

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game" / "code"))
    import main
    import pico2d

    read_events = main.get_events
    polls = 0

    def quit_after_first_frame():
        nonlocal polls
        polls += 1
        if polls == 2:
            event = pico2d.SDL_Event()
            event.type = pico2d.SDL_QUIT
            if pico2d.SDL_PushEvent(byref(event)) != 1:
                raise RuntimeError("Could not queue the game's quit event")
        return read_events()

    main.get_events = quit_after_first_frame
    main.main()
    if polls != 2:
        raise RuntimeError("The game did not complete its first title frame and handle SDL_QUIT")


class GameStartupTests(unittest.TestCase):
    def test_game_draws_title_and_exits_outside_project_directory(self):
        env = {
            **os.environ,
            "SDL_VIDEODRIVER": "dummy",
            "SDL_AUDIODRIVER": "dummy",
            "SDL_RENDER_DRIVER": "software",
            "PYTHONIOENCODING": "utf-8",
        }
        with TemporaryDirectory() as outside_project:
            result = subprocess.run(
                [sys.executable, str(Path(__file__).resolve()), "--probe-game-startup"],
                cwd=outside_project,
                env=env,
                capture_output=True,
                encoding="utf-8",
                errors="replace",
                timeout=20,
            )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    if sys.argv[1:] == ["--probe-game-startup"]:
        _probe_game_startup()
    else:
        unittest.main()
