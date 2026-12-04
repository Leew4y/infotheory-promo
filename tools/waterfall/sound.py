"""Music and effects for 《盯住它 20 秒，停下的瀑布会往上爬》 (waterfall), on the film's grid (tools/waterfall/
timeline.py, 96 BPM, C major).

    ~/envs/research/bin/python tools/waterfall/sound.py   -> out/waterfall/music.wav (mastered, -16 LUFS)
                                                             and out/waterfall/preview.mp4 (with the silent picture)

  0-20 s     the fall: the waterfall's roar (two decorrelated noise beds, low rumble and hiss), a quiet music box over
             C Am F G twice, a soft clock tick on each whole second of the countdown
  20 s       the stop: the roar and the music cut at once; the stopwatch's click, one chime, a held suspended chord
             (a question) until 25 s
  25 s       「画面其实一帧都没动」: a soft bloop
  27.5 s     why: a chime, the theme back (C G Am F); a small bell when the right panel's caption appears (30 s)
  35 s       the water falls again: the roar fades back in under F to C and three harp notes (VSCO 2 CE, CC0)
(times for timeline.ADAPT_BARS = 8; every cue follows the timeline.)
The cue functions bell, harp, bar_music, fx_clock and fx_bloop are copied from tools/changeblind/sound.py (importing
it would import that film's timeline). I cannot hear the result; levels are set by measurement only.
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
from timeline import ADAPT_BARS, BPM, BAR, BEAT, DUR, T_STOP, T_STILL, T_WHY, T_WHY2, T_SHARE  # noqa: E402

OUT = os.path.join(REPO, 'out', 'waterfall')
HARP = os.path.join(REPO, 'films', 'grow1', 'audio', 'samples', 'Strings', 'Harp')
CH = {'C': [60, 64, 67, 72], 'G': [55, 59, 62, 67], 'Am': [57, 60, 64, 69], 'F': [53, 57, 60, 65]}
ROOT = {'C': 36, 'G': 43, 'Am': 45, 'F': 41}
PATTERN = [0, 1, 2, 1, 3, 2, 1, 2]


def bell(t0, m, gain=.05, dec=1.6, pan=0.0, bus='mus'):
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


def fx_clock(t, gain=.012, pan=.35):
    tt = S.tv(.03)
    s = S.bp(S.noise(len(tt)), 2500, 7000) * np.exp(-tt / .004)
    S.put(s, t, 'sfx', gain, pan, wet=.05)


def fx_bloop(t):
    tt = S.tv(.07)
    f = 520 * (1250 / 520) ** (tt / .07)
    s = np.sin(S.TAU * np.cumsum(f) / S.SR) * np.sin(np.pi * tt / .07)
    S.put(s, t, 'sfx', .06, .1, wet=.2)


def fx_click(t):
    """The stopwatch's button: a short bright click and a lower clack 25 ms later."""
    for dt, lo, hi, g in ((0.0, 3000, 9000, .06), (.025, 900, 3000, .045)):
        tt = S.tv(.02)
        s = S.bp(S.noise(len(tt)), lo, hi) * np.exp(-tt / .003)
        S.put(s, t + dt, 'sfx', g, -.35, wet=.05)


def roar(t0, t1, fade_in=0.0, gain=1.0):
    """The waterfall: a low rumble and a hiss, each from its own noise on each side, slowly breathing; cut hard at t1
    (a 30 ms fade, so the stop is heard as sudden silence)."""
    n = int((t1 - t0) * S.SR)
    tt = np.arange(n) / S.SR
    env = np.minimum(1, tt / max(fade_in, .03)) * np.minimum(1, (t1 - t0 - tt) / .03)
    env *= 1 + .08 * np.sin(S.TAU * .23 * tt) + .05 * np.sin(S.TAU * .61 * tt + 1)
    for pan in (-.6, .6):
        rumble = S.lp(S.noise(n), 260, 2)
        hiss = S.bp(S.noise(n), 900, 6500)
        S.put((rumble * 1.6 + hiss * .55) * env, t0, 'sfx', .05 * gain, pan, wet=.08)


def build():
    S.init({'bpm': BPM, 'duration': DUR, 'scenes': [{'name': 'all', 'start': 0.0}]})
    # the fall: ADAPT_BARS bars, the roar, ticks on each whole second
    roar(0.0, T_STOP)
    for i, c in enumerate((('C', 'Am', 'F', 'G') * 4)[:ADAPT_BARS]):
        bar_music(i * BAR, c, density=.5 if i == 0 else 1.0, gain=.75)
    for s in range(1, int(T_STOP)):
        fx_clock(float(s))
    # the stop: everything cut (the bars' tails are cut by muting the music bus after T_STOP), click, chime, question
    i0 = int(T_STOP * S.SR)
    fade = np.minimum(1, np.arange(int(.06 * S.SR)) / (.06 * S.SR))[::-1].astype(np.float32)
    for bus in ('mus', 'pad', 'hall', 'plate', 'room'):
        S.BUS[bus][:, i0:i0 + len(fade)] *= fade
        S.BUS[bus][:, i0 + len(fade):] = 0
    fx_click(T_STOP)
    S.fx_chime(T_STOP + .6, 84)
    S.strings(T_STOP + .6, [55, 60, 62, 67], T_STILL - T_STOP, .014, att=.25, rel=.8, cut=2200)
    bell(T_STOP + 2 * BEAT, 79, .028, 1.2, .2)
    bell(T_STOP + 4 * BEAT, 74, .028, 1.6, .2)
    fx_bloop(T_STILL)
    bell(T_STILL + BEAT, 72, .03, 1.4, -.1)
    # why: the theme back, a small bell for the caption
    S.fx_chime(T_WHY, 79)
    for i, c in enumerate(('C', 'G', 'Am')):
        bar_music(T_WHY + i * BAR, c, density=.5 if i == 0 else .9, gain=.85)
    bell(T_WHY2, 84, .035, 1.0, .25)
    # the water falls again: the roar back, F to C, three harp notes; render() fades the last 3 s
    roar(T_SHARE, DUR + .5, fade_in=.4, gain=.8)
    S.felt(T_SHARE, 41 + 12, .05, 2.5); S.felt(T_SHARE, 48 + 12, .04, 2.5)
    S.strings(T_SHARE, [53, 57, 60], BAR / 2, .012, att=.3, rel=.8)
    S.felt(T_SHARE + BAR / 2, 48 + 12, .04, 2.0); S.felt(T_SHARE + BAR / 2, 52 + 12, .035, 2.0)
    for i, ns in enumerate((('C5', 0), ('A4', -2), ('D4', -2))):
        harp(T_SHARE + i * BEAT / 2, ns, .2, .1 - i * .1)
    os.makedirs(OUT, exist_ok=True)
    wav = os.path.join(OUT, 'music.wav')
    S.render(wav, wav[:-4] + '.mp3')
    silent = os.path.join(OUT, 'waterfall_silent.mp4')
    if os.path.exists(silent):
        prev = os.path.join(OUT, 'preview.mp4')
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', silent, '-i', wav, '-map', '0:v', '-map', '1:a', '-c:v', 'copy',
                        '-c:a', 'aac', '-b:a', '192k', '-ar', '44100', '-shortest', prev], check=True)
        print(prev)


if __name__ == '__main__':
    build()
