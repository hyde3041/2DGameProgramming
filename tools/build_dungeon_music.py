"""Render the three original dungeon score loops. Requires NumPy when rebuilding."""

from functools import lru_cache
from math import sqrt, tau
from pathlib import Path
import wave

import numpy as np


RATE = 44100
OUTPUT = Path(__file__).resolve().parents[1] / "game/asset/audio/music"


def frequency(pitch):
    return 440 * 2 ** ((pitch - 69) / 12)


def smooth(t, seconds):
    fraction = np.clip(t / seconds, 0, 1)
    return fraction * fraction * (3 - 2 * fraction)


def noise_band(length, seed, low, high):
    rng = np.random.default_rng(seed)
    white = rng.standard_normal(length)
    frequencies = np.fft.rfftfreq(length, 1 / RATE)
    response = frequencies ** 2 / (frequencies ** 2 + low ** 2)
    response *= 1 / (1 + (frequencies / high) ** 4)
    return np.fft.irfft(np.fft.rfft(white) * response, n=length)


@lru_cache(maxsize=96)
def pitched(voice, pitch, held, variant):
    tail = {"lute": .33, "flute": .22, "bow": .27, "horn": .39, "choir": .48}[voice]
    t = np.arange(round(RATE * (held + tail))) / RATE
    key = frequency(pitch)
    phase = tau * key * t
    flex = np.sin(tau * (4.37 + .11 * variant) * t + .58 * variant)
    air = np.sin(tau * (1.12 + .14 * variant) * t + variant)
    release = 1 - smooth(t - held, tail)
    seed = 2401 + 13 * pitch + variant

    if voice == "lute":
        # An off-center pluck excites the harmonics unevenly. The bridge damps
        # the bright upper modes faster than the ringing fundamental.
        string = np.zeros_like(t)
        for partial in range(1, 10):
            strike = np.sin(np.pi * partial * (.19 + .008 * variant))
            body = .83 + .26 * np.exp(-((partial * key - 220) / 110) ** 2)
            wander = 1 + .00015 * partial ** 2
            string += (strike * body / partial ** 1.26
                       * np.sin(partial * phase * wander)
                       * np.exp(-t * (2.5 + .38 * partial ** 1.5)))
        pick = noise_band(len(t), seed, 340, 2450) * np.exp(-t / .016)
        return (.93 * string + .24 * pick) * smooth(t, .004) * release

    if voice == "flute":
        phase += .38 * flex * smooth(t, .31) + .35 * (1 - np.exp(-t / .04))
        jet = noise_band(len(t), seed, 650, 4300)
        shape = smooth(t, .072) * release * (.74 + .15 * air + .065 * flex)
        return shape * (.85 * np.sin(phase) + .13 * np.sin(2 * phase + .8)
                        + .035 * np.sin(3 * phase + .4) + .15 * jet)

    if voice == "bow":
        middle = phase + .24 * flex
        left = phase * .9961 + .5 * np.sin(tau * 5.12 * t + variant)
        right = phase * 1.0031 + .5 * np.sin(tau * 4.77 * t + variant * 2)
        string = np.zeros_like(t)
        for partial in range(1, 10):
            hz = partial * key
            bridge = .83 + .5 * np.exp(-((hz - 775) / 420) ** 2)
            level = bridge / (partial ** 1.17 * (1 + (hz / 2100) ** 4))
            string += level * (.46 * np.sin(partial * middle)
                               + .29 * np.sin(partial * left + .42)
                               + .25 * np.sin(partial * right - .68))
        grain = noise_band(len(t), seed, 220, 1850)
        shape = smooth(t, .026 + min(held * .16, .21)) * release
        return shape * (.71 + .16 * air + .04 * flex) * (string + .10 * grain)

    if voice == "horn":
        phase += .22 * flex * smooth(t, .4) + 1.7 * smooth(t, .26)
        pressure = .72 + .28 * smooth(t, .24) + .07 * air
        bell = (.72 * np.sin(phase) + pressure * (.37 * np.sin(2 * phase - .42)
                + .25 * np.sin(3 * phase + .62) + .11 * np.sin(4 * phase + .99)
                + .064 * np.sin(5 * phase + .61)))
        breath = noise_band(len(t), seed, 160, 2400)
        return smooth(t, .11) * release * (bell * pressure + .10 * breath)

    # Broad vowel resonances move as the held note opens up.
    vocal = np.zeros_like(t)
    mouth = 415 + 185 * smooth(t, .53) + 54 * air
    for partial in range(1, 10):
        hz = key * partial
        vowel = .28 + .85 * np.exp(-((hz - mouth) / 135) ** 2)
        vowel += .54 * np.exp(-((hz - 995) / 220) ** 2)
        wobble = .51 * flex * smooth(t, .36)
        vocal += vowel / partial * (
            .65 * np.sin(partial * (phase + wobble)) + .35 * np.sin(partial * phase * 1.0021 + .65)
        )
    return vocal * smooth(t, .34) * release


@lru_cache(maxsize=24)
def percussion(voice, variant):
    duration, root, body_decay = {
        "low-drum": (.67, 55, 6.1), "frame": (.42, 103, 10.8), "wood": (.20, 325, 21.0),
    }[voice]
    t = np.arange(round(duration * RATE)) / RATE
    tone = root * (1 + .035 * (variant - 1))
    phase = tau * tone * (t + .0037 * (1 - np.exp(-t / .026)))
    skin = (.81 * np.sin(phase) * np.exp(-t * body_decay)
            + .24 * np.sin(phase * 1.59) * np.exp(-t * body_decay * 1.9)
            + .16 * np.sin(phase * 2.13 + .21) * np.exp(-t * body_decay * 2.5)
            + .08 * np.sin(phase * 2.92 + .63) * np.exp(-t * body_decay * 3.1))
    stick = noise_band(len(t), 8921 + 39 * variant + root, 390, 3000)
    return (skin + .87 * stick * np.exp(-t * 68)) * smooth(t, .002) * smooth(duration - t, .067)


class Score:
    def __init__(self, bpm, meter, bars):
        self.beat = 60 / bpm
        self.meter = meter
        self.frames = round(RATE * self.beat * meter * bars)
        self.stereo = np.zeros((2, self.frames), dtype=np.float32)
        self.room = np.zeros(self.frames, dtype=np.float32)

    def place(self, bar, beat, signal, level, pan, send):
        start = round(RATE * self.beat * (bar * self.meter + beat)) % self.frames
        first = min(self.frames - start, len(signal))
        left = level * sqrt((1 - pan) / 2)
        right = level * sqrt((1 + pan) / 2)
        self.stereo[:, start:start + first] += np.array([[left], [right]]) * signal[:first]
        self.room[start:start + first] += level * send * signal[:first]
        if first < len(signal):
            remainder = signal[first:]
            self.stereo[:, :len(remainder)] += np.array([[left], [right]]) * remainder
            self.room[:len(remainder)] += level * send * remainder

    def note(self, voice, bar, beat, pitch, beats, level, pan=0):
        var = (bar + pitch + int(beat * 4)) % 4
        send = {"lute": .56, "flute": .66, "bow": .45, "horn": .58, "choir": .53}[voice]
        signal = pitched(voice, pitch, round(beats * self.beat, 3), var)
        self.place(bar, beat, signal, level, pan, send)

    def drum(self, voice, bar, beat, level, pan=0):
        variant = (bar + int(beat * 4)) % 3
        self.place(bar, beat, percussion(voice, variant), level, pan, .33)

    def write(self, path):
        # Cross-fed early reflections and a short diffuse tail wrap naturally
        # around the end of the arrangement instead of resetting at each loop.
        for delay, left, right in (
            (.029, .29, .11), (.047, .13, .29), (.073, .18, .09), (.109, .08, .16),
            (.157, .15, .10), (.219, .05, .12), (.301, .07, .045), (.389, .031, .065),
            (.488, .04, .028), (.606, .019, .031), (.748, .018, .012),
        ):
            reflected = np.roll(self.room, round(RATE * delay))
            self.stereo[0] += left * reflected
            self.stereo[1] += right * reflected
        self.stereo -= np.mean(self.stereo, axis=1, keepdims=True)
        mixed = np.tanh(self.stereo * 1.3)
        peak = np.max(np.abs(mixed))
        samples = np.rint(mixed.T * (.67 * 32767 / peak)).astype("<i2")
        with wave.open(str(path), "wb") as stream:
            stream.setparams((2, 2, RATE, 0, "NONE", "not compressed"))
            stream.writeframes(samples.tobytes())


def route_score():
    # Two large pulses per bar, each divided into three eighths.
    score = Score(82, 3, 16)
    progression = (
        (40, 52, 55, 59, 66), (38, 50, 57, 60, 64), (36, 52, 55, 59, 62), (43, 50, 55, 59, 67),
        (45, 52, 57, 60, 64), (36, 48, 55, 59, 64), (40, 52, 55, 59, 66), (35, 51, 54, 57, 62),
        (40, 52, 55, 59, 67), (47, 50, 54, 57, 62), (36, 52, 55, 59, 64), (43, 50, 55, 59, 69),
        (45, 52, 57, 60, 64), (36, 48, 55, 60, 69), (40, 52, 55, 59, 66), (35, 51, 54, 57, 63),
    )
    flute = (
        ((.5, 71, 1.0), (2.0, 67, .66)), ((0, 69, 1.5), (2.25, 64, .45)),
        ((.5, 67, .62), (1.5, 64, 1.0)), ((.5, 62, 1.52),),
        ((.75, 69, .63), (1.5, 72, .58), (2.25, 71, .52)), ((0, 67, 1.87),),
        ((.5, 66, .62), (1.5, 64, 1.15)), ((1.5, 63, .9),),
        ((.5, 71, .64), (1.5, 74, 1.05)), ((.5, 69, .66), (1.5, 66, 1.0)),
        ((.5, 67, .66), (1.5, 71, .60), (2.25, 72, .45)), ((0, 74, 1.8),),
        ((.5, 72, .65), (1.5, 69, 1.0)), ((.5, 67, .63), (1.5, 64, 1.05)),
        ((.25, 66, .55), (1.0, 64, 1.2)), ((1.5, 63, .66), (2.5, 66, .46)),
    )
    for bar, (bass, low, third, fifth, color) in enumerate(progression):
        for beat, pitch, level in zip((0, .5, 1, 1.5, 2, 2.5),
                                      (bass + 12, third, fifth, low, color, fifth),
                                      (.26, .18, .16, .24, .19, .14), strict=True):
            score.note("lute", bar, beat, pitch, .7, level, -.31)
        score.note("bow", bar, 0, bass, 2.73, .14)
        score.note("bow", bar, .12, fifth, 2.5, .074, .3)
        if bar % 4 != 3:
            score.drum("frame", bar, 0, .11)
        if bar >= 8:
            score.drum("frame", bar, 1.5, .087, .11)
        for beat, pitch, beats in flute[bar]:
            score.note("flute", bar, beat, pitch, beats, .21 if bar < 8 else .23, .20)
    return score


def battle_score():
    score = Score(112, 4, 16)
    progression = (
        (37, 49, 52, 56), (37, 49, 52, 59), (33, 45, 52, 57), (35, 47, 54, 59),
        (37, 49, 52, 56), (40, 52, 56, 59), (42, 54, 57, 61), (44, 48, 56, 59),
        (33, 45, 52, 57), (35, 47, 54, 59), (37, 49, 52, 56), (40, 52, 56, 59),
        (42, 54, 57, 61), (45, 52, 57, 64), (44, 51, 56, 62), (44, 48, 56, 59),
    )
    theme = (
        ((.25, 68, .55), (1.5, 64, .34), (2.5, 66, .82)),
        ((0, 68, 1.1), (1.75, 71, .5), (3, 68, .62)),
        ((.25, 69, .75), (1.5, 64, .35), (2.5, 61, .87)),
        ((0, 66, 1.1), (2.5, 63, .7)),
        ((.25, 68, .50), (1.5, 64, .32), (2.5, 66, .82)),
        ((.5, 71, .56), (2, 68, .46), (3, 64, .61)),
        ((0, 73, .76), (1.5, 69, .37), (2.5, 66, .93)),
        ((.5, 68, .78), (2.5, 60, .85)),
    )
    for bar, (bass, lower, third, upper) in enumerate(progression):
        counter = (bass, bass + 12, upper - 12, bass + 12, third - 12)
        for beat, pitch, level in zip((0, .75, 1.5, 2.5, 3.25), counter,
                                      (.25, .17, .20, .19, .16), strict=True):
            score.note("bow", bar, beat, pitch, .35, level, -.14)
        score.note("bow", bar, 0, third, 2.98, .09, .34)
        score.note("bow", bar, .25, lower, 3.24, .081, -.31)
        for beat, pitch in ((.5, upper), (1.25, third), (2.0, upper), (3.0, upper + 12), (3.5, third)):
            score.note("lute", bar, beat, pitch, .37, .13, .36)
        for beat, level in ((0, .25), (1.75, .18), (2.5, .21)):
            score.drum("low-drum", bar, beat, level)
        for beat, pan in ((1, -.38), (2.25, .31), (3.5, -.18)):
            score.drum("frame", bar, beat, .13, pan)
        score.drum("wood", bar, 3.75, .064, .4)
        for beat, pitch, duration in theme[bar % 8]:
            if bar >= 8 and bar not in (10, 15):
                pitch = upper if beat > 2 else pitch
            score.note("bow", bar, beat, pitch, duration, .19, .26)
            if bar % 8 in (3, 7) or bar >= 12:
                score.note("horn", bar, beat, pitch - 12, duration, .12, -.14)
    return score


def boss_score():
    # Seven eighth-notes grouped 3+2+2 keep the march heavy without a square pulse.
    score = Score(98, 3.5, 20)
    progression = (
        (31, 43, 46, 50), (31, 43, 46, 50), (32, 44, 48, 51), (31, 43, 46, 49),
        (31, 43, 46, 50), (34, 46, 50, 53), (39, 46, 51, 55), (38, 45, 48, 54),
        (31, 43, 46, 50), (32, 44, 48, 51), (31, 43, 46, 49), (37, 44, 49, 52),
        (39, 46, 51, 55), (39, 46, 51, 58), (32, 44, 48, 51), (38, 45, 48, 54),
        (31, 43, 46, 50), (34, 46, 50, 53), (32, 44, 48, 51), (38, 45, 48, 54),
    )
    calls = (
        ((0, 55, 1.15), (1.5, 56, .52), (2.5, 62, .72)),
        ((0, 61, 1.36), (2.5, 58, .71)),
        ((0, 60, .84), (1.5, 63, .6), (2.5, 56, .7)),
        ((0, 55, 1.92), (2.5, 49, .47)),
        ((0, 55, .70), (1.5, 58, .64), (2.5, 62, .60)),
        ((0, 65, 1.24), (1.5, 62, 1.2)),
        ((0, 67, 1.06), (1.5, 63, .66), (2.5, 58, .64)),
        ((0, 57, .92), (1.5, 54, 1.35)),
    )
    for bar, (bass, low, inner, high) in enumerate(progression):
        for beat, pitch, length, level in ((0, bass, 1.03, .25), (1.5, low, .49, .19),
                                          (2.5, bass, .65, .24)):
            score.note("bow", bar, beat, pitch, length, level, -.27)
            score.drum("low-drum", bar, beat, .34 if beat == 0 else .25, 0)
        score.note("choir", bar, .08, inner, 3.02, .19, -.32)
        score.note("choir", bar, .25, high, 2.89, .16, .28)
        score.drum("frame", bar, 2.05, .14, .25)
        if bar % 4 == 3:
            score.drum("frame", bar, 3, .16, -.33)
        for beat, pitch, length in calls[bar % 8]:
            if bar in (10, 11, 18, 19):
                pitch = high + 12 if beat < 1 else inner + 12
            score.note("horn", bar, beat, pitch, length, .22, .18)
            if bar >= 8:
                score.note("horn", bar, beat + .018, pitch - 12, length, .14, -.18)
        if bar >= 12:
            score.note("bow", bar, 1.5, high + 12, 1.45, .106, .38)
    return score


def main():
    for name, compose in (("route", route_score), ("battle", battle_score), ("boss", boss_score)):
        score = compose()
        score.write(OUTPUT / f"{name}.wav")
        print(f"{name} {score.frames / RATE:.1f}s")


if __name__ == "__main__":
    main()
