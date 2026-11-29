"""The beats of 《他从你眼前消失了》 on the music's bar grid (100 BPM, 4/4: a beat 0.6 s, a bar 2.4 s).
film.py and sound.py both read this, so the picture's beats and the music's downbeats are the same numbers.
v2 (after review_v1.md): every line stays long enough to read (5-7 characters a second plus 0.5 s), the still test
is three bars, and nothing but the "+" changes from T_HOLD to T_GONE."""
BPM = 100
BEAT = 60 / BPM          # 0.6 s
BAR = 4 * BEAT           # 2.4 s


def b(bars):
    return round(bars * BAR, 6)


T_HOP = 0.6          # he hops once at the start (before the still test)
T_INS = (b(1), b(1.5), b(2), b(2.5))   # the three instruction lines and the pause note: 2.4, 3.6, 4.8, 6.0
T_FOCUS = T_INS[3]   # 6.0   「盯住 +，别看他」 replaces the opening line (before the still part starts)
T_HOLD = b(3)        # 7.2   the still test: only the "+" changes until T_GONE
T_GONE = b(6)        # 14.4  「他不见了吧？」
T_SIGN = b(7)        # 16.8  the sign pops up: 「我一直在这儿」
T_SIGN2 = b(7.5)     # 18.0  「他一帧都没动——是你的眼睛把他弄丢了」
T_EYE = b(9)         # 21.6  the right eye from above
T_EYE2 = b(10)       # 24.0  「视神经从这里出去，这里没有感光细胞」
T_TOP = b(11.5)      # 27.6  the blind spot, 15 degrees outside the gaze
T_BOTH = b(13)       # 31.2  the left eye covers it
T_FILL = b(14.5)     # 34.8  the brain paints the wall over him (close-up)
T_STAMP = b(15)      # 36.0  「已补图」
T_END = b(16)        # 38.4  back to the first frame; the share line
DUR = b(17.5)        # 42.0
BLINK = BEAT * 2     # the "+" blinks red once every half bar during the test (with the tick)
KEYFRAMES = (0.0, T_GONE, T_SIGN, T_EYE, T_EYE2, T_TOP, T_BOTH, T_FILL, T_STAMP, T_END)   # none inside the test
