"""The beats of 《他从你眼前消失了》 on the music's bar grid (100 BPM, 4/4: a beat 0.6 s, a bar 2.4 s).
film.py and sound.py both read this, so the picture's beats and the music's downbeats are the same numbers."""
BPM = 100
BEAT = 60 / BPM          # 0.6 s
BAR = 4 * BEAT           # 2.4 s


def b(bars):
    return round(bars * BAR, 6)


T_INS = (b(1), b(1.5), b(2), b(2.5))   # the three instruction lines and the pause note: 2.4, 3.6, 4.8, 6.0
T_HOLD = b(3)        # 7.2   the test: nothing near the figure changes until T_GONE
T_GONE = b(7)        # 16.8  「他不见了吧？」
T_SIGN = b(8)        # 19.2  the sign goes up: he was there all along
T_EYE = b(9)         # 21.6  the right eye from above
T_EYE2 = b(10)       # 24.0  「视神经从这里出去，这里没有感光细胞」
T_TOP = b(11)        # 26.4  the blind spot, 15 degrees outside the gaze
T_BOTH = b(12.5)     # 30.0  the left eye covers it
T_FILL = b(13.5)     # 32.4  the brain paints the wall over him
T_STAMP = b(14)      # 33.6  「已补图」
T_END = b(15)        # 36.0  back to the first frame; share line
DUR = b(16)          # 38.4
BLINK = BEAT * 2     # the "+" blinks red once every half bar during the test (with the tick)
