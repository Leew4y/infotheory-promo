"""Music and effects for 《苏轼把一个月的钱挂上了房梁》 (dongpo), on the film's grid (timeline.py, 96 BPM; a bar 2.5 s).

    ~/envs/research/bin/python tools/dongpo/sound.py   -> out/dongpo/music.wav (mastered, -16 LUFS), music.mp3

The music is a D major pentatonic (宫调式) tune on a plucked harp (VSCO 2 CE samples, CC0, from films/grow1/audio) over
felt-piano roots and a soft string pad, written here; it is not a quotation of any existing piece. It follows the
shots: a bright opening phrase, a sad turn (B minor) while he worries, the tune back when he makes his rule, a rising
harp run as the thirty strings appear (one note per string), a sneaky plucked figure while he hides the fork, the
tune at rest for the ending. Effects are synthesized and placed on the actions anim.py times: coins landing, strings
appearing, the fork's knock, the whoosh of the tuck, a tick per day, coins into the bamboo tube, brush strokes.
The agent cannot listen to the result; levels are set by the master's loudness only.
"""
import os
import sys

import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, os.path.join(REPO, 'audio'))
sys.path.insert(0, HERE)
import synth as S  # noqa: E402
import anim as A  # noqa: E402
import timeline as T  # noqa: E402

OUT = os.path.join(REPO, 'out', 'dongpo')
HARP = os.path.join(REPO, 'films', 'grow1', 'audio', 'samples', 'Strings', 'Harp')
HARP_ROOTS = {'B3': 59, 'D4': 62, 'A4': 69, 'C5': 72, 'E5': 76}
_cache = {}

PENTA = [62, 64, 66, 69, 71]                       # D E F# A B
BEAT, BAR = T.BEAT, T.BAR


def deg(n):
    """Pentatonic degree n (0 = D4) to MIDI."""
    o, k = divmod(n, 5)
    return PENTA[k] + 12 * o


def harp_sample(root):
    if root not in _cache:
        sr, x = wavfile.read(os.path.join(HARP, f'KSHarp_{root}_mf.wav'))
        x = x.astype(np.float32) / (32768 if x.dtype == np.int16 else 1)
        if x.ndim > 1:
            x = x.mean(axis=1)
        if sr != S.SR:
            x = resample_poly(x, S.SR, sr).astype(np.float32)
        x = x[np.argmax(np.abs(x) > 0.01 * np.max(np.abs(x))):]
        _cache[root] = x / (np.max(np.abs(x)) + 1e-9)
    return _cache[root]


def harp(t0, m, gain=.2, pan=0.0, bus='mus'):
    """A harp note at MIDI m from the nearest sample, resampled."""
    name = min(HARP_ROOTS, key=lambda k: abs(HARP_ROOTS[k] - m))
    semi = m - HARP_ROOTS[name]
    x = harp_sample(name)
    if semi:
        r = 2 ** (semi / 12)
        x = resample_poly(x, 1000, int(round(1000 * r))).astype(np.float32)
    S.put(x[:int(3.0 * S.SR)] * np.minimum(1, (3.0 * S.SR - np.arange(min(len(x), int(3.0 * S.SR)))) / (0.4 * S.SR)),
          t0, bus, gain, pan, hall=.55)


def phrase(t0, notes, gain=.2, pan=0.1):
    """notes: (beat offset, pentatonic degree) pairs."""
    for b, n in notes:
        harp(t0 + b * BEAT, deg(n), gain, pan)


ROOT = {'D': 38, 'Bm': 47, 'G': 43, 'A': 45, 'Em': 40, 'F#m': 42}
TRI = {'D': [62, 66, 69], 'Bm': [59, 62, 66], 'G': [55, 59, 62], 'A': [57, 61, 64], 'Em': [55, 59, 64], 'F#m': [54, 57, 61]}


def chord(t0, name, bars=1.0, gain=1.0, pad=True):
    S.felt(t0, ROOT[name] + 12, .05 * gain, 2.4, -.1)
    S.felt(t0 + 2 * BEAT, ROOT[name] + 19, .025 * gain, 1.8, .1)
    if pad:
        S.strings(t0, TRI[name], bars * BAR, .010 * gain, att=.5, rel=1.2, cut=1900)


# ---------------------------------------------------------------- effects
def h(k):
    """A fixed pseudo-random number in [0, 1) from an integer."""
    return ((k * 2654435761) % 2 ** 32) / 2 ** 32


def fx_coin(t, k=0, gain=.05, pan=0.0):
    """A copper coin landing: a short click and a few inharmonic rings."""
    f0 = 2600 + 1500 * h(k)
    tt = S.tv(.35)
    s = np.zeros_like(tt)
    for r, a, d in ((1.0, 1.0, .09), (1.53, .6, .06), (2.31, .45, .04), (2.98, .3, .03)):
        s += a * np.sin(S.TAU * f0 * r * tt + 6 * h(k + 7)) * np.exp(-tt / d)
    s += S.bp(S.noise(len(tt)), 2000, 9000) * np.exp(-tt / .004) * .8
    S.put(s, t, 'sfx', gain, pan, wet=.15)


def fx_knock(t, gain=.07, pan=.25):
    """Wood on wood: the fork's crotch meeting the cord at the beam."""
    tt = S.tv(.12)
    s = np.sin(S.TAU * 420 * tt) * np.exp(-tt / .025) + S.bp(S.noise(len(tt)), 600, 3000) * np.exp(-tt / .01) * .6
    S.put(s, t, 'sfx', gain, pan, wet=.1)


def fx_whoosh(t, dur=.45, gain=.05, pan=.3):
    n = int(dur * S.SR)
    tt = np.arange(n) / S.SR
    k = tt / dur
    s = S.bp(S.noise(n), 500, 2500) * np.sin(np.pi * k) ** 2
    S.put(s, t, 'sfx', gain, pan, wet=.2)


def fx_tube(t, k=0, gain=.06, pan=-.3):
    """A coin dropping into the bamboo tube: the coin, then the hollow tube."""
    fx_coin(t, 100 + k, gain * .6, pan)
    tt = S.tv(.4)
    s = np.sin(S.TAU * 290 * tt) * np.exp(-tt / .12) + .5 * np.sin(S.TAU * 870 * tt) * np.exp(-tt / .06)
    S.put(s, t + .01, 'sfx', gain, pan, wet=.25)


def fx_brush(t, gain=.03, pan=.1):
    n = int(.22 * S.SR)
    tt = np.arange(n) / S.SR
    s = S.bp(S.noise(n), 1500, 6000) * np.sin(np.pi * tt / .22) ** 1.5
    S.put(s, t, 'sfx', gain, pan, wet=.05)


def build():
    S.init({'bpm': T.BPM, 'duration': T.DUR, 'scenes': [{'name': 'all', 'start': 0.0}]})
    b = T.b
    # the opening: the beam, the tune (two phrases) over D
    chord(0.0, 'D', 1.5, .9)
    phrase(0.0, [(0, 4), (.5, 5), (1, 7), (2, 6), (2.5, 5), (3, 4), (4, 5), (5, 3)], .17)
    # he worries: B minor, the tune falling, sparse
    for i, c in enumerate(('Bm', 'G', 'Bm', 'F#m')):
        chord(T.T_WHO + i * BAR / 2, c, .5, .7, pad=i % 2 == 0)
    phrase(T.T_WHO, [(0, 6), (1, 5), (2, 4), (4, 3), (5, 2), (6, 1), (8, 3), (9, 2), (10, 0), (12, 1)], .13, -.1)
    # the rule: the tune back, firmer; brush strokes while he writes
    for i, c in enumerate(('D', 'A', 'Bm', 'G')):
        chord(T.T_RULE + i * BAR / 2, c, .5, .9, pad=i % 2 == 0)
    phrase(T.T_RULE + BEAT, [(0, 4), (.5, 5), (1, 7), (2, 6), (3, 5), (4, 7), (5, 8), (6, 9)], .16)
    w0, w1 = T.T_RULE + 0.5, T.T_RULE + 2.7
    for k in range(12):
        fx_brush(w0 + (w1 - w0) * (k + 0.2) / 12)
    # the coins land: the music thins to a held D, one clink per coin
    chord(T.T_PILE, 'D', 1.0, .6)
    for k in range(A.N_PILE):
        t0 = T.PILE_DROP0 + (T.PILE_DROP1 - T.PILE_DROP0) * ((k * 37) % A.N_PILE) / A.N_PILE
        fx_coin(t0 + 0.32, k, .022 + .012 * h(k + 3), (h(k + 5) - .5) * .6)
    # the thirty strings appear: a rising harp run, one pentatonic note per string, with a light clink
    chord(T.T_HANG, 'G', 1.0, .8)
    chord(T.T_HANG + BAR, 'A', 1.0, .8)
    for i in range(30):
        ta = A.appear_time(i)
        harp(ta, deg(i // 2 + 2) if i % 2 == 0 else deg(i // 2 + 3), .10, -.6 + 1.2 * i / 29)
        fx_coin(ta + .02, 200 + i, .012, -.6 + 1.2 * i / 29)
    harp(A.appear_time(29) + BEAT, deg(17), .14, .5)
    # dawn: he lifts one down; knock on the hook, the string's coins as it comes off
    chord(T.T_FORK, 'D', 1.5, .8)
    phrase(T.T_FORK, [(0, 7), (1, 9), (2, 8), (4, 7), (5, 5)], .12, .2)
    fx_knock(T.FORK_HOOK + 0.25)
    fx_coin(T.FORK_LIFT, 301, .04, .3)
    fx_coin(T.FORK_LIFT + .07, 302, .03, .3)
    fx_coin(T.FORK_DOWN, 303, .035, .2)
    # hiding the fork: a sneaky plucked figure on the off-beats, the whoosh, a bright note when he smiles
    S.felt(T.T_HIDE, 38 + 12, .035, 1.0)
    for k, (bt, n) in enumerate(((.5, 5), (1.5, 5), (2.5, 6), (3, 5))):
        harp(T.T_HIDE + bt * BEAT, deg(n) - 12, .10, (-.3, .3)[k % 2])
    fx_whoosh(T.TUCK0 + 0.05, T.TUCK1 - T.TUCK0)
    harp(T.TURN, deg(12), .16, .2)
    harp(T.TURN + BEAT / 2, deg(14), .12, .25)
    # the days: a tick and a falling note per string taken; the light dips between
    chord(T.T_DAYS, 'Bm', .5, .5)
    chord(T.T_DAYS + BAR / 2, 'G', .5, .5)
    for k in range(len(A.DAY_TAKEN)):
        td = A.day_time(k)
        S.fx_tick(td)
        harp(td, deg(10 - k), .08, .3)
    # the bamboo tube: three coins in, the tune at ease
    chord(T.T_TUBE, 'D', .75, .8)
    chord(T.T_TUBE + .75 * BAR, 'A', .75, .8)
    for k, t0 in enumerate(T.TOSSES):
        fx_tube(t0 + 0.47, k)
    phrase(T.T_TUBE, [(0, 4), (.5, 5), (1, 7), (3, 6), (4, 5), (5, 7)], .13, .1)
    # enough for a year and more: the full tune over D G A D
    for i, c in enumerate(('D', 'G', 'A')):
        chord(T.T_EASE + i * BAR / 2, c, .5, 1.0, pad=True)
    phrase(T.T_EASE, [(0, 4), (.5, 5), (1, 7), (2, 6), (2.5, 5), (3, 4), (4, 5), (5, 3)], .16)
    # the quote: held, quiet; then the crane up with a rising answer; the last chord
    chord(T.T_QUOTE, 'G', 1.0, .7)
    harp(T.T_QUOTE, deg(7), .10, 0)
    harp(T.T_QUOTE + 2 * BEAT, deg(6), .08, .1)
    chord(T.T_IDIOM, 'A', 1.0, .8)
    phrase(T.T_IDIOM, [(0, 5), (.5, 6), (1, 7), (1.5, 8), (2, 9), (3, 10)], .14, .1)
    chord(T.T_END, 'D', .75, 1.0)
    for k, n in enumerate((0, 2, 4, 7, 9)):
        harp(T.T_END + k * BEAT / 4, deg(n + 5), .13, -.4 + .2 * k)
    os.makedirs(OUT, exist_ok=True)
    wav = os.path.join(OUT, 'music.wav')
    S.render(wav, wav[:-4] + '.mp3')


if __name__ == '__main__':
    build()
