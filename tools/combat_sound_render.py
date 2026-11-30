"""Synthesize and export short combat sounds as mono 44.1 kHz PCM."""

from array import array
from math import exp, sin, tanh, tau
from pathlib import Path
from random import Random
import sys
import wave

from combat_foley import mix_character_foley


SAMPLE_RATE = 44_100


class Sound:
    def __init__(self, seconds, seed):
        self.samples = [0.0] * round(seconds * SAMPLE_RATE)
        self.resonance = [0.0] * len(self.samples)
        self.rng = Random(seed)

    def tone(self, start, low, high, attack, decay, level, *, glide=.024, harmonics=(1.0,)):
        """Layer a pitch sweep with a decaying resonant body."""
        phase = 0.0
        first = round(start * SAMPLE_RATE)
        end = min(len(self.samples), first + round(decay * 9 * SAMPLE_RATE))
        for frame in range(first, end):
            elapsed = (frame - first) / SAMPLE_RATE
            frequency = high + (low - high) * exp(-elapsed / glide)
            phase += tau * frequency / SAMPLE_RATE
            carrier = sum(weight * sin(index * phase) for index, weight in enumerate(harmonics, 1))
            envelope = min(1.0, elapsed / attack) * exp(-elapsed / decay)
            self.resonance[frame] += carrier * envelope * level

    def noise(self, start, low, high, attack, decay, level):
        """Layer filtered noise for the material and the motion around a strike."""
        lower, upper = (1 - exp(-tau * pitch / SAMPLE_RATE) for pitch in (low, high))
        slow = fast = 0.0
        first = round(start * SAMPLE_RATE)
        end = min(len(self.samples), first + round(decay * 9 * SAMPLE_RATE))
        for frame in range(first, end):
            elapsed = (frame - first) / SAMPLE_RATE
            sample = self.rng.uniform(-1.0, 1.0)
            slow += lower * (sample - slow)
            fast += upper * (sample - fast)
            envelope = min(1.0, elapsed / attack) * exp(-elapsed / decay)
            self.samples[frame] += (fast - slow) * envelope * level


def write_sound(destination, key, sound, peak):
    tail = round(.008 * SAMPLE_RATE)
    last = len(sound.samples) - 1
    mixed = mix_character_foley(key, sound.samples, sound.resonance)
    samples = [value * min(1.0, (last - index) / tail) for index, value in enumerate(mixed)]
    drive = 1.08
    gain = drive / max(map(abs, samples))
    ceiling = peak * 32767 / tanh(drive)
    pcm = array("h", (round(tanh(value * gain) * ceiling) for value in samples))
    if sys.byteorder != "little":
        pcm.byteswap()
    with wave.open(str(Path(destination) / f"{key}.wav"), "wb") as wav:
        wav.setparams((1, 2, SAMPLE_RATE, 0, "NONE", "not compressed"))
        wav.writeframes(pcm.tobytes())
