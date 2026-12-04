"""The beats of 《有样东西一直在变，你发现了吗》 on the music's bar grid (96 BPM, 4/4: a beat 0.625 s, a bar 2.5 s, so
the 20-second challenge is exactly eight bars). film.py and sound.py both read this.

The challenge (0-20 s) keeps test_v1's timing, which the user watched on a phone without catching the change
(2026-11-29: 「没抓到」): the wall changes linearly from 1 s to 19 s, everything else keeps moving.
"""
BPM = 96
BEAT = 60 / BPM          # 0.625 s
BAR = 4 * BEAT           # 2.5 s


def b(bars):
    return round(bars * BAR, 6)


CH0, CH1 = 1.0, 19.0     # the wall changes linearly over these seconds (as in test_v1)
T_UP = b(8)              # 20.0  「时间到 / 哪里变了？」, the picture freezes
T_REW = b(9)             # 22.5  「倒回去看」: 1.25 s of fast rewind, the wall goes back to cream
T_SPLIT = b(9.5)         # 23.75 before | after, 「整面墙换了颜色」
T_WHY = b(10.5)          # 26.25 the two lines of explanation, the source
T_SHARE = b(12.5)        # 31.25 back to the office as it started; 「发给朋友，看 TA 能不能抓到」
DUR = b(13.5)            # 33.75
STAMP_EVERY = 2 * BEAT   # she stamps every two beats (1.25 s; test_v1 had 1.2 s)
KEYFRAMES = (0.0, T_UP, T_REW, T_SPLIT, T_WHY, T_SHARE)
