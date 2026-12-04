"""The beats of 《盯住它 20 秒，停下的瀑布会往上爬》 (waterfall) on the music's bar grid (96 BPM, 4/4: a bar 2.5 s, so
the 20-second fall is exactly eight bars). film.py, sound.py and check.py read this.

The fall and the stop keep the phone test's stimulus (test_clip.py: the same texture, 9 page px per frame, the red
cross at the same place), which the user watched on a phone on 2026-12-01: 「Yes, it moved up」.
"""
import os

BPM = 96
BEAT = 60 / BPM          # 0.625 s
BAR = 4 * BEAT           # 2.5 s


def b(bars):
    return round(bars * BAR, 6)


# How long the viewer watches the falling water, in bars (8 bars = 20 s). The first film had 30 s; the user said 30 s
# hurt their eyes and that the illusion still works with 20 s (2026-12-02: 「20s会」). WATERFALL_ADAPT_BARS overrides
# it for trial renders; the later beats keep their distance from the stop. Times below are for 8 bars.
ADAPT_BARS = int(os.environ.get('WATERFALL_ADAPT_BARS', 8))
ADAPT_S = round(ADAPT_BARS * BAR)                  # the whole seconds said on screen

T_STOP = b(ADAPT_BARS)                 # 20.0  the water stops (the same frame held); 「停了 / 它是不是在往上爬？」
T_STILL = b(ADAPT_BARS + 2)            # 25.0  「画面其实一帧都没动 / 可你看见它在往上爬」
T_WHY = b(ADAPT_BARS + 3)              # 27.5  the card: up and down cells, 「平时」 | 「盯了 20 秒」; the down bar shrinks
T_WHY2 = b(ADAPT_BARS + 4)             # 30.0  the right panel's caption: 「往下」变弱 · 看着往上爬
T_SHARE = b(ADAPT_BARS + 6)            # 35.0  the water falls again; 「发给朋友 / 让 TA 也盯 20 秒」
DUR = b(ADAPT_BARS + 7)                # 37.5
KEYFRAMES = (0.0, T_STOP, T_WHY, T_WHY2, T_SHARE)   # one at the first held frame, none inside the hold
