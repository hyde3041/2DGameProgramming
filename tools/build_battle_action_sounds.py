"""Render battle actions and UI feedback as 44.1 kHz mono PCM samples."""

from array import array
from math import exp, sin, tau
from pathlib import Path
from random import Random
import sys
import wave

from combat_foley import mix_action_foley


RATE = 44_100
DIRECTORY = Path(__file__).resolve().parents[1] / "game/asset/audio/combat"


def add_resonance(samples, onset, duration, pitch, level, decay, *, end_pitch=None, attack=.003):
    first = round(onset * RATE)
    slope = ((end_pitch or pitch) - pitch) / duration
    for index in range(min(round(duration * RATE), len(samples) - first)):
        t = index / RATE
        envelope = min(t / attack, 1.0) * exp(-t / decay) * min((duration - t) / .012, 1.0)
        phase = tau * t * (pitch + slope * t / 2)
        samples[first + index] += level * envelope * sin(phase)


def add_texture(samples, rng, onset, duration, level, band, *, attack=.003, decay=.026):
    first = round(onset * RATE)
    lower, upper = (1 - exp(-tau * hz / RATE) for hz in band)
    slow = fast = 0.0
    for index in range(min(round(duration * RATE), len(samples) - first)):
        t = index / RATE
        raw = rng.uniform(-1.0, 1.0)
        slow += lower * (raw - slow)
        fast += upper * (raw - fast)
        envelope = min(t / attack, 1.0) * exp(-t / decay) * min((duration - t) / .012, 1.0)
        samples[first + index] += level * envelope * (fast - slow)


def deployment():
    samples = [0.0] * round(.32 * RATE)
    rng = Random(81)
    add_resonance(samples, .004, .12, 126, .38, .028, end_pitch=73)
    add_texture(samples, rng, 0, .075, .58, (110, 1050))
    for onset, amount in ((.012, 1.0), (.053, .61)):
        add_texture(samples, rng, onset, .049, .51 * amount, (720, 4500), decay=.013)
        for pitch, level, decay in ((642, .17, .034), (1041, .14, .023), (1847, .10, .016), (2781, .08, .011)):
            add_resonance(samples, onset, .13, pitch, level * amount, decay)
    for onset, note in ((.062, 587.33), (.115, 880)):
        add_resonance(samples, onset, .19, note, .22, .044)
        add_resonance(samples, onset, .17, note * 2.004, .069, .028)
        add_resonance(samples, onset + .021, .15, note * 3.01, .025, .027)
    return samples


def retreat():
    samples = [0.0] * round(.39 * RATE)
    rng = Random(197)
    add_texture(samples, rng, .006, .24, .71, (170, 2850), attack=.047, decay=.069)
    for onset, amount, pitch in ((.048, 1.0, 164), (.136, .72, 146), (.216, .42, 123)):
        add_texture(samples, rng, onset, .079, .42 * amount, (118, 1450), decay=.021)
        add_resonance(samples, onset, .097, pitch, .29 * amount, .028, end_pitch=pitch * .58)
    add_texture(samples, rng, .128, .22, .31, (340, 2000), attack=.024, decay=.061)
    add_resonance(samples, .099, .23, 366, .094, .063, end_pitch=204, attack=.017)
    add_resonance(samples, .099, .23, 730, .036, .047, end_pitch=408, attack=.017)
    return samples


def defense_loss():
    samples = [0.0] * round(.57 * RATE)
    rng = Random(141)
    add_resonance(samples, 0, .18, 117, .49, .045, end_pitch=51)
    add_texture(samples, rng, .004, .14, .66, (100, 2750), decay=.033)
    for onset, pitch, decay, amount in ((.015, 220, .104, .9), (.182, 174.61, .117, 1.0)):
        add_resonance(samples, onset, .37, pitch, .40 * amount, decay,
                      end_pitch=pitch * .95, attack=.014)
        for partial, strength in ((1.5, .091), (2.01, .17), (2.98, .075)):
            add_resonance(samples, onset + .007, .31, pitch * partial, strength * amount, .074,
                          end_pitch=pitch * partial * .94, attack=.012)
        add_resonance(samples, onset + .027, .31, pitch * .499, .13 * amount, .092, attack=.017)
    add_texture(samples, rng, .173, .11, .39, (104, 1450), decay=.027)
    return samples


def ui_click():
    samples = [0.0] * round(.078 * RATE)
    rng = Random(232)
    add_texture(samples, rng, 0, .025, .80, (420, 3550), attack=.0012, decay=.005)
    add_texture(samples, rng, .006, .030, .42, (150, 1600), attack=.0018, decay=.008)
    return samples


def reward_pickup():
    samples = [0.0] * round(.27 * RATE)
    rng = Random(249)
    add_texture(samples, rng, 0, .12, .50, (180, 2400), attack=.012, decay=.036)
    add_resonance(samples, .026, .087, 184, .13, .018, end_pitch=116)
    for onset, amount in ((.038, 1.0), (.084, .57)):
        add_texture(samples, rng, onset, .042, .23 * amount, (620, 3400), decay=.009)
        add_resonance(samples, onset, .084, 1184, .18 * amount, .017)
        add_resonance(samples, onset + .002, .058, 1822, .081 * amount, .010)
    return samples


def write_sample(name, samples, peak):
    mixed = mix_action_foley(name, samples)
    gain = 32767 * peak / max(map(abs, mixed))
    pcm = array("h", (round(value * gain) for value in mixed))
    if sys.byteorder != "little":
        pcm.byteswap()
    with wave.open(str(DIRECTORY / f"action-{name}.wav"), "wb") as wav:
        wav.setparams((1, 2, RATE, len(pcm), "NONE", "not compressed"))
        wav.writeframes(pcm.tobytes())


if __name__ == "__main__":
    write_sample("deploy", deployment(), .30)
    write_sample("retreat", retreat(), .26)
    write_sample("defense-lost", defense_loss(), .43)
    write_sample("ui-click", ui_click(), .17)
    write_sample("reward-pickup", reward_pickup(), .28)
