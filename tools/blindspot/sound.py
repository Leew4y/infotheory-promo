"""Music and effects for 《他从你眼前消失了》: three candidate scores on one structure, for the user to choose by ear.

    ~/envs/research/bin/python tools/blindspot/sound.py [pluck|box|piano ...]
        -> out/blindspot/music_<name>.wav (mastered, -16 LUFS) and out/blindspot/preview_<name>.mp4 (with the picture,
           when out/blindspot/blindspot_silent.mp4 exists)

Structure (tools/blindspot/timeline.py, 100 BPM, C major), the same for every candidate:
  bars 0-2   intro, light; a soft high "ding" under each instruction line
  bars 3-6   the walk: a quiet held chord, soft footsteps, a tick every half bar with the "+" blink
  bar 7      「走到半路，他是不是没了？」: three rising notes that stop on the second degree (a question)
  bars 8-9   a bubble "bloop" as the sign pops up; the dominant, light
  bars 10-16 the explanation: the theme back, C G Am F C G F
  bar 15.5   brush strokes while the wall is painted over him; bar 16 the stamp
  bar 17     F to C, three harp notes (VSCO 2 CE, CC0), faded to zero at the end (44.4 s)
Candidates differ only in the lead instrument: pluck (Karplus-Strong plucked strings), box (a music box), piano (felt
piano with a string bed). No sample library beyond the five harp notes in films/grow1/audio/samples.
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
from timeline import BPM, BAR, BEAT, DUR, T_HOP, T_INS, T_HOLD, T_TURN, T_GONE, T_SIGN, T_SIGN2, T_EYE, T_TOP, T_FILL, T_STAMP, T_END, BLINK  # noqa: E402

OUT = os.path.join(REPO, 'out', 'blindspot')
HARP = os.path.join(REPO, 'films', 'grow1', 'audio', 'samples', 'Strings', 'Harp')
CH = {'C': [60, 64, 67, 72], 'G': [55, 59, 62, 67], 'Am': [57, 60, 64, 69], 'F': [53, 57, 60, 65], 'Dm': [50, 53, 57, 62]}
ROOT = {'C': 36, 'G': 43, 'Am': 45, 'F': 41, 'Dm': 38}
INTRO = ['C', 'Am', 'F']                       # bars 0-2
THEME = ['C', 'G', 'Am', 'F', 'C', 'G', 'F']   # bars 9-15
PATTERN = [0, 1, 2, 1, 3, 2, 1, 2]             # chord-tone index per eighth note


def pluck(t0, m, gain=.08, dec=.9, pan=0.0, bright=.5):
    """Karplus-Strong plucked string."""
    f = S.midi(m)
    n = int((dec * 3) * S.SR)
    p = max(2, int(round(S.SR / f)))
    rng = np.random.default_rng(int(m * 100 + t0 * 10))
    buf = rng.uniform(-1, 1, p).astype(np.float32)
    out = np.zeros(n, np.float32)
    loss = np.exp(-1 / (dec * f)) ** 0.5
    b = bright
    for i in range(n):
        j = i % p
        x = buf[j]
        out[i] = x
        buf[j] = loss * (b * x + (1 - b) * buf[(j + 1) % p])
    out *= np.minimum(1, np.arange(n) / (.002 * S.SR))
    S.put(S.lp(out, 5000), t0, 'mus', gain, pan, hall=.35)


def bell(t0, m, gain=.05, dec=1.6, pan=0.0, bus='mus'):
    """A music-box tine: a sine with a slightly inharmonic overtone, a quick click."""
    f = S.midi(m)
    t = S.tv(dec * 3)
    s = np.sin(S.TAU * f * t) * np.exp(-t / dec) + .28 * np.sin(S.TAU * f * 3.97 * t) * np.exp(-t / (dec * .25)) \
        + .12 * np.sin(S.TAU * f * 2.0 * t) * np.exp(-t / (dec * .5))
    s *= np.minimum(1, t / .0015)
    S.put(s, t0, bus, gain, pan, hall=.55)


def harp(t0, name_semi, gain=.25, pan=0.0):
    """One of the five VSCO harp notes, shifted by a few semitones."""
    name, semi = name_semi
    sr, x = wavfile.read(os.path.join(HARP, f'KSHarp_{name}_mf.wav'))
    x = x.astype(np.float32) / (32768 if x.dtype == np.int16 else 1)
    if x.ndim > 1:
        x = x.mean(axis=1)
    if sr != S.SR:
        x = resample_poly(x, S.SR, sr).astype(np.float32)
    if semi:
        r = 2 ** (semi / 12)
        up, down = int(round(1000 / r)), 1000
        x = resample_poly(x, up, down).astype(np.float32)
    x = x[np.argmax(np.abs(x) > 0.01 * np.max(np.abs(x))):]
    S.put(x / (np.max(np.abs(x)) + 1e-9), t0, 'mus', gain, pan, hall=.6)


def lead(kind, t0, m, gain=1.0, pan=0.0):
    if kind == 'pluck':
        pluck(t0, m, .07 * gain, .7, pan)
    elif kind == 'box':
        bell(t0, m + 12, .045 * gain, 1.4, pan)
    else:
        S.felt(t0, m, .05 * gain, 1.6, pan)


def bar_music(kind, t, chord, density=1.0, bass=True, pad=True):
    notes = CH[chord]
    for k in range(8):
        if density < 1 and k % 2:
            continue
        m = notes[PATTERN[k]] + (12 if kind != 'piano' else 12)
        lead(kind, t + k * BEAT / 2, m, (1.0 if k % 2 == 0 else .7), pan=np.sin(k * 1.3) * .4)
    if bass:
        if kind == 'pluck':
            pluck(t, ROOT[chord], .10, 1.2, -.1, .4); pluck(t + 2 * BEAT, ROOT[chord] + 7, .08, 1.0, -.1, .4)
        else:
            S.felt(t, ROOT[chord] + 12, .05, 2.0, -.1)
    if pad:
        S.strings(t, [m for m in notes[:3]], BAR, .010 if kind != 'piano' else .016, att=.6, rel=1.2, cut=1800)


def fx_bloop(t):
    tt = S.tv(.07)
    f = 520 * (1250 / 520) ** (tt / .07)
    s = np.sin(S.TAU * np.cumsum(f) / S.SR) * np.sin(np.pi * tt / .07)
    S.put(s, t, 'sfx', .06, .1, wet=.2)


def fx_step(t, k):
    """A soft footstep: a short low thump with a little scuff, alternating left and right."""
    tt = S.tv(.08)
    s = np.sin(S.TAU * 95 * tt) * np.exp(-tt / .018) + S.bp(S.noise(len(tt)), 800, 3000) * np.exp(-tt / .01) * .3
    S.put(s, t, 'sfx', .03, .15 if k % 2 else -.05, wet=.1)


def fx_brush(t0, t1):
    n = int((t1 - t0) * S.SR)
    tt = np.arange(n) / S.SR
    env = (0.5 + 0.5 * np.abs(np.sin(np.pi * 4.0 * tt))) * np.minimum(1, tt / .05) * np.minimum(1, (t1 - t0 - tt) / .08)
    S.put(S.bp(S.noise(n), 1500, 6000) * env, t0, 'sfx', .03, .15, wet=.2)


def build(kind):
    S.init({'bpm': BPM, 'duration': DUR, 'scenes': [{'name': 'all', 'start': 0.0}]})
    # intro, bars 0-2; a little "boing" on his hop; a soft high "ding" under each instruction line
    for i, c in enumerate(INTRO):
        bar_music(kind, i * BAR, c, density=.5 if i == 0 else 1.0)
    bell(T_HOP + 0.15, 84, .03, .3, .4, bus='sfx'); bell(T_HOP + 0.22, 91, .02, .25, .4, bus='sfx')
    for t in T_INS[:3]:
        bell(t, 96, .02, .5, .3, bus='sfx')
    # the walk: one held chord a bar, soft footsteps on every half beat, a tick with every blink of the "+"
    for i, c in enumerate(('C', 'C', 'G', 'G')):
        S.strings(T_HOLD + i * BAR, [m for m in CH[c][:3]], BAR - .2, .012, att=.6, rel=.8, cut=1200)
        S.felt(T_HOLD + i * BAR, ROOT[c] + 12, .028, 2.4)
    t = T_HOLD
    while t < T_GONE - 1e-6:
        S.fx_tick(t, .9)
        t += BLINK
    t, k = T_HOLD, 0
    while t < T_GONE - 1e-6:
        fx_step(t, k)
        t += BEAT / 2
        k += 1
    bell(T_TURN, 88, .015, .4, .3, bus='sfx')
    # the question: G4 C5 D5, the last one held
    for i, m in enumerate((67, 72, 74)):
        lead(kind, T_GONE + i * BEAT / 2, m, 1.2, .2)
    S.strings(T_GONE + BEAT, [62, 67, 71], BAR - BEAT, .010, att=.3, rel=1.0)
    # the sign (two bars on the dominant), a soft chime when the explanation line comes in
    fx_bloop(T_SIGN)
    bar_music(kind, T_SIGN, 'G', density=.5, pad=False)
    bar_music(kind, T_SIGN + BAR, 'G', density=.5, pad=True)
    bell(T_SIGN2, 91, .02, .6, -.2, bus='sfx')
    # the explanation
    for i, c in enumerate(THEME):
        bar_music(kind, T_EYE + i * BAR, c, density=1.0 if i < 5 else .5)
    S.fx_tick(T_TOP + 0.8, 1.2)
    fx_brush(T_FILL, T_STAMP - 0.15)
    S.fx_stamp(T_STAMP)
    # the end: F to C and three harp notes
    S.felt(T_END, 41 + 12, .05, 2.5); S.felt(T_END, 48 + 12, .04, 2.5)
    S.felt(T_END + BAR, 48 + 12, .04, 2.5); S.felt(T_END + BAR, 52 + 12, .035, 2.5)
    for i, ns in enumerate((('C5', 0), ('A4', -2), ('D4', -2))):
        harp(T_END + i * BEAT / 2, ns, .22, .1 - i * .1)
    os.makedirs(OUT, exist_ok=True)
    wav = os.path.join(OUT, f'music_{kind}.wav')
    S.render(wav, wav[:-4] + '.mp3')
    silent = os.path.join(OUT, 'blindspot_silent.mp4')
    if os.path.exists(silent):
        prev = os.path.join(OUT, f'preview_{kind}.mp4')
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', silent, '-i', wav, '-map', '0:v', '-map', '1:a', '-c:v', 'copy',
                        '-c:a', 'aac', '-b:a', '192k', '-ar', '44100', '-shortest', prev], check=True)
        print(prev)


if __name__ == '__main__':
    for k in (sys.argv[1:] or ['pluck', 'box', 'piano']):
        build(k)
