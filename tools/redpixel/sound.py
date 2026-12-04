"""Music and effects for 《这张图里没有一个红色像素》 (redpixel), on the narration's timeline (tools/redpixel/
timeline.py); audio/mix.py then puts the voice over it, ducks the music under each line and masters to -16 LUFS.

    ~/envs/research/bin/python tools/redpixel/sound.py   -> out/redpixel/music.wav
    ~/envs/research/bin/python audio/mix.py --film redpixel --music out/redpixel/music.wav   -> out/redpixel/master.wav

  0 s        a quiet music box over C G Am F (90 BPM), until the mask
  loupe      a bloop when the magnifier appears; fast soft ticks while the pixel count runs; a bell at 「红的 0 个」
  mask       a soft swell into the cut to the card and a low bloop on it; a held suspended chord while only the apples
             are left; five small blips as the swatches appear
  unmask     a chime on the cut back (「放回去」), the music box back to the end; the last 3 s fade (synth.render)
The cue functions bell, bar_music, fx_clock and fx_bloop are copied from tools/waterfall/sound.py (importing it would
import that film's timeline). I cannot hear the result; levels are set by measurement only.
"""
import importlib.util
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, os.path.join(REPO, 'audio'))
import synth as S  # noqa: E402
_spec = importlib.util.spec_from_file_location('redpixel_timeline', os.path.join(HERE, 'timeline.py'))
TL = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(TL)

OUT = os.path.join(REPO, 'out', 'redpixel')
BPM = 90
BEAT = 60 / BPM
BAR = 4 * BEAT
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


def fx_bloop(t, f0=520, f1=1250, gain=.06, pan=.1):
    tt = S.tv(.07)
    f = f0 * (f1 / f0) ** (tt / .07)
    s = np.sin(S.TAU * np.cumsum(f) / S.SR) * np.sin(np.pi * tt / .07)
    S.put(s, t, 'sfx', gain, pan, wet=.2)


def build():
    S.init({'bpm': BPM, 'duration': TL.DUR, 'scenes': [{'name': 'all', 'start': 0.0}]})
    prog = ('C', 'G', 'Am', 'F')
    # the scene: music box until the mask
    k, t = 0, 0.0
    while t + BAR <= TL.MASK[0] + .5:
        bar_music(t, prog[k % 4], density=.5 if k == 0 else 1.0, gain=.75)
        k += 1
        t += BAR
    # the magnifier: appears, counts, finds no red pixel
    fx_bloop(TL.LOUPE[0])
    c0, c1 = TL.COUNT
    n = int((c1 - c0) / .06)
    for j in range(n):
        fx_clock(c0 + j * .06, gain=.008 + .006 * j / n, pan=.2 * np.sin(j))
    bell(c1, 84, .04, 1.2, .2)
    fx_bloop(TL.LOUPE[1] - .2, 1250, 520, .04)
    # the mask: a swell as the scene dissolves, a held question, the swatches
    S.fx_swell(TL.MASK[0] - .9, 1.1)
    fx_bloop(TL.MASK[0], 700, 260, .05, 0.0)
    S.strings(TL.MASK[0] + .1, [55, 60, 62, 67], TL.UNMASK[0] - TL.MASK[0] - .1, .013, att=.4, rel=.8, cut=2200)
    for j in range(5):
        fx_bloop(TL.SWATCH + .08 * j, 700 + 60 * j, 900 + 60 * j, .03, -.2 + .1 * j)
    # back: a chime, the music box to the end
    S.fx_chime(TL.UNMASK[0], 84)
    k, t = 0, TL.UNMASK[0] + BEAT
    while t < TL.DUR:
        bar_music(t, prog[k % 4], density=.5 if k == 0 else 1.0, gain=.7)
        k += 1
        t += BAR
    bell(TL.end('r9') + .1, 79, .035, 1.4, .1)
    os.makedirs(OUT, exist_ok=True)
    wav = os.path.join(OUT, 'music.wav')
    S.render(wav, wav[:-4] + '.mp3')


if __name__ == '__main__':
    build()
    subprocess.run([sys.executable, os.path.join(HERE, 'timeline.py')], check=True)
