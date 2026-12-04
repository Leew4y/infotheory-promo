"""The beats of 《这张图里没有一个红色像素》 (redpixel), timed by the approved narration (films/redpixel/
narration.lock.json: nine lines in voice H). film.py, sound.py and check.py read this; `python timeline.py` writes
the placements audio/mix.py needs (out/redpixel/narration.cues.json).

Each line starts after the one before plus a pause; the pauses are ordinary speech gaps except where the picture needs
time: after 「其实是灰的，还有点发青」 the masked apples stay up a second longer, and after 「又红了」 the scene is
back for most of a second before the explanation.
"""
import hashlib
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
LOCK = json.load(open(os.path.join(REPO, 'films', 'redpixel', 'narration.lock.json'), encoding='utf-8'))['lines']
FPS = 30
LEAD = 0.25                 # the question is on frame 0; the voice starts a moment later
PAUSE = {'r1': 0.5, 'r2': 0.45, 'r3': 0.6, 'r4': 0.45, 'r5': 1.0, 'r6': 0.9, 'r7': 0.5, 'r8': 0.5}
TAIL = 1.6


def _starts():
    t, out = LEAD, {}
    for i in LOCK:
        out[i] = round(t, 3)
        t += LOCK[i]['duration'] + PAUSE.get(i, 0.0)
    return out, t


START, _END = _starts()
NFR = round((_END + TAIL) * FPS)
DUR = NFR / FPS


def end(i):
    return START[i] + LOCK[i]['duration']


def span(i, k):
    """Where the k-th stretch of speech of line i (between its pauses) is said, in film seconds."""
    a, b = LOCK[i]['spans'][k]
    return START[i] + a, START[i] + b


def speaking(t):
    """True while a line's speech (not its pauses) is playing."""
    return any(START[i] + a <= t < START[i] + b for i in LOCK for a, b in LOCK[i]['spans'])


# beats
LOUPE = (START['r3'] + 0.1, end('r3') + 0.35)         # the magnifier over the apples
COUNT = span('r3', 1)                                  # 「我一个一个查过了」: the pixel count runs to the whole frame
# 「把周围全遮住」 and 「放回去」 are hard cuts (one frame). A ring wipe over 0.8 s looked fine, but in check.py's harsher
# re-encodes the errors made while the ring moved stayed in the held masked frames (static blocks are copied forward)
# and put reddish pixels on the apples' outline for the whole beat. With cuts the 1080p x264 and x265 copies are clean in
# the held frames; the 720p copy still has about 40 such pixels per masked frame (check.py's note).
CUT = 1 / FPS
MASK = (span('r4', 0)[1] - 0.15, span('r4', 0)[1] - 0.15 + CUT)   # just before 「遮住」 ends
SWATCH = span('r5', 0)[0]                              # 「其实是灰的」: the apples' colours as swatches
UNMASK = (START['r6'] + 0.35, START['r6'] + 0.35 + CUT)   # on 「回去」
KEYFRAMES = (0.0, LOUPE[0], MASK[0], UNMASK[0], START['r7'], START['r8'], START['r9'])


def placements():
    pl = [{'id': i, 't': START[i], 'dur': LOCK[i]['duration']} for i in LOCK]
    digest = hashlib.sha256(json.dumps(pl, sort_keys=True).encode()).hexdigest()
    return {'film': 'redpixel', 'frames': NFR, 'fps': FPS, 'bar': 0, 'duration': DUR, 'digest': digest, 'placements': pl}


if __name__ == '__main__':
    out = os.path.join(REPO, 'out', 'redpixel', 'narration.cues.json')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    json.dump(placements(), open(out, 'w'), indent=1)
    for i in LOCK:
        print(f'{i}  {START[i]:6.2f} - {end(i):6.2f}  {LOCK[i]["text"]}')
    print(f'{NFR} frames, {DUR:.2f} s -> {os.path.relpath(out, REPO)}')
