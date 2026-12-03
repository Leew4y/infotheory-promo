"""Music and effects for 《有样东西一直在变，你发现了吗》: the blindspot film's music box (the user kept it there,
「可以可以就这样吧」), on this film's grid (tools/changeblind/timeline.py, 96 BPM, C major).

    ~/envs/research/bin/python tools/changeblind/sound.py   -> out/changeblind/music.wav (mastered, -16 LUFS)
                                                               and out/changeblind/preview.mp4 (with the silent picture)

  bars 0-8      the challenge: a quiet music box over C Am F G, the same four bars twice, nothing that marks a moment;
                a soft thud on every stamp, a soft clock tick every second (both are what the picture shows)
  bar 8         time's up: the music stops, one chime, a held G suspended chord (a question) until the rewind
  bar 9         the rewind: a falling tape sweep with fast reversed ticks (1.25 s)
  bar 9.5       before | after: a bloop, the theme back (C G Am)
  bar 10.5      the two lines: a soft chime
  bars 12.5-13.5 the share line: F to C, three harp notes (VSCO 2 CE, CC0), faded out by the end
The cue functions bell, harp and bar_music are copied from tools/blindspot/sound.py (importing it would import that
film's timeline).
"""
import os
import subprocess
import sys

import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, os.path.join(REPO, 'audio'))
sys.path.insert(0, HERE)
import synth as S  # noqa: E402
from timeline import BPM, BAR, BEAT, DUR, T_UP, T_REW, T_SPLIT, T_WHY, T_SHARE, STAMP_EVERY  # noqa: E402

OUT = os.path.join(REPO, 'out', 'changeblind')
HARP = os.path.join(REPO, 'films', 'grow1', 'audio', 'samples', 'Strings', 'Harp')
CH = {'C': [60, 64, 67, 72], 'G': [55, 59, 62, 67], 'Am': [57, 60, 64, 69], 'F': [53, 57, 60, 65]}
ROOT = {'C': 36, 'G': 43, 'Am': 45, 'F': 41}
PATTERN = [0, 1, 2, 1, 3, 2, 1, 2]


def bell(t0, m, gain=.05, dec=1.6, pan=0.0, bus='mus'):
    """A music-box tine: a sine with a slightly inharmonic overtone, a quick click."""
    f = S.midi(m)
    t = S.tv(dec * 3)
    s = np.sin(S.TAU * f * t) * np.exp(-t / dec) + .28 * np.sin(S.TAU * f * 3.97 * t) * np.exp(-t / (dec * .25)) \
        + .12 * np.sin(S.TAU * f * 2.0 * t) * np.exp(-t / (dec * .5))
    s *= np.minimum(1, t / .0015)
    S.put(s, t0, bus, gain, pan, hall=.55)


def harp(t0, name_semi, gain=.25, pan=0.0):
    name, semi = name_semi
    sr, x = wavfile.read(os.path.join(HARP, f'KSHarp_{name}_mf.wav'))
    x = x.astype(np.float32) / (32768 if x.dtype == np.int16 else 1)
    if x.ndim > 1:
        x = x.mean(axis=1)
    if sr != S.SR:
        x = resample_poly(x, S.SR, sr).astype(np.float32)
    if semi:
        r = 2 ** (semi / 12)
        x = resample_poly(x, int(round(1000 / r)), 1000).astype(np.float32)
    x = x[np.argmax(np.abs(x) > 0.01 * np.max(np.abs(x))):]
    S.put(x / (np.max(np.abs(x)) + 1e-9), t0, 'mus', gain, pan, hall=.6)


def bar_music(t, chord, density=1.0, gain=1.0, pad=True):
    notes = CH[chord]
    for k in range(8):
        if density < 1 and k % 2:
            continue
        bell(t + k * BEAT / 2, notes[PATTERN[k]] + 24, .045 * gain * (1.0 if k % 2 == 0 else .7), 1.4,
             pan=float(np.sin(k * 1.3) * .4))
    S.felt(t, ROOT[chord] + 12, .05 * gain, 2.0, -.1)
    if pad:
        S.strings(t, notes[:3], BAR, .010 * gain, att=.6, rel=1.2, cut=1800)


def fx_thud(t):
    """The stamp coming down on paper: a short low knock."""
    tt = S.tv(.09)
    s = np.sin(S.TAU * 110 * tt) * np.exp(-tt / .02) + S.bp(S.noise(len(tt)), 300, 2500) * np.exp(-tt / .008) * .5
    S.put(s, t, 'sfx', .035, .15, wet=.1)


def fx_clock(t, gain=.012, pan=.35):
    tt = S.tv(.03)
    s = S.bp(S.noise(len(tt)), 2500, 7000) * np.exp(-tt / .004)
    S.put(s, t, 'sfx', gain, pan, wet=.05)


def fx_rewind(t0, t1):
    """A tape running backwards: a band of noise sweeping down, with fast reversed clock ticks over it."""
    n = int((t1 - t0) * S.SR)
    tt = np.arange(n) / S.SR
    k = tt / (t1 - t0)
    noise = S.noise(n)
    lo = S.bp(noise, 400, 1500) * (1 - k) + S.bp(noise, 150, 600) * k
    env = np.minimum(1, tt / .05) * np.minimum(1, (t1 - t0 - tt) / .1)
    S.put(lo * env, t0, 'sfx', .05, 0.0, wet=.15)
    t = t0
    while t < t1 - .05:
        fx_clock(t, .01, -.2)
        t += .06


def fx_bloop(t):
    tt = S.tv(.07)
    f = 520 * (1250 / 520) ** (tt / .07)
    s = np.sin(S.TAU * np.cumsum(f) / S.SR) * np.sin(np.pi * tt / .07)
    S.put(s, t, 'sfx', .06, .1, wet=.2)


def build():
    S.init({'bpm': BPM, 'duration': DUR, 'scenes': [{'name': 'all', 'start': 0.0}]})
    # the challenge: eight even bars, nothing that marks a moment (the change must not get a cue)
    for i, c in enumerate(('C', 'Am', 'F', 'G') * 2):
        bar_music(i * BAR, c, density=.5 if i == 0 else 1.0, gain=.8)
    t = 0.6
    while t < T_UP - 1e-6:                       # stamps: office.stamps() puts the first at 0.6 s
        fx_thud(t)
        t += STAMP_EVERY
    for s in range(1, int(T_UP)):                # the second hand ticks on each whole second
        fx_clock(float(s))
    # time's up: one chime, a suspended chord held until the rewind
    S.fx_chime(T_UP, 84)
    S.strings(T_UP, [55, 60, 62, 67], T_REW - T_UP, .016, att=.15, rel=.6, cut=2200)
    bell(T_UP + BEAT, 79, .03, 1.2, .2)
    bell(T_UP + 2 * BEAT, 74, .03, 1.6, .2)
    fx_rewind(T_REW, T_SPLIT)
    # the reveal and the why: the theme back
    fx_bloop(T_SPLIT)
    for i, c in enumerate(('C', 'G', 'Am')):
        bar_music(T_SPLIT + i * BAR, c, density=1.0 if i else .5)
    S.fx_chime(T_WHY, 79)
    # the share line: F to C, three harp notes; the film's last frame is the first frame's office
    S.felt(T_SHARE, 41 + 12, .05, 2.5); S.felt(T_SHARE, 48 + 12, .04, 2.5)
    S.strings(T_SHARE, [53, 57, 60], BAR / 2, .012, att=.3, rel=.8)
    S.felt(T_SHARE + BAR / 2, 48 + 12, .04, 2.0); S.felt(T_SHARE + BAR / 2, 52 + 12, .035, 2.0)
    for i, ns in enumerate((('C5', 0), ('A4', -2), ('D4', -2))):
        harp(T_SHARE + i * BEAT / 2, ns, .2, .1 - i * .1)
    os.makedirs(OUT, exist_ok=True)
    wav = os.path.join(OUT, 'music.wav')
    S.render(wav, wav[:-4] + '.mp3')
    silent = os.path.join(OUT, 'changeblind_silent.mp4')
    if os.path.exists(silent):
        prev = os.path.join(OUT, 'preview.mp4')
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', silent, '-i', wav, '-map', '0:v', '-map', '1:a', '-c:v', 'copy',
                        '-c:a', 'aac', '-b:a', '192k', '-ar', '44100', '-shortest', prev], check=True)
        print(prev)


if __name__ == '__main__':
    build()
