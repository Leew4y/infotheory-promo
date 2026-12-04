"""The beats of 《他从你眼前消失了》 on the music's bar grid (100 BPM, 4/4: a beat 0.6 s, a bar 2.4 s).
film.py and sound.py both read this, so the picture's beats and the music's downbeats are the same numbers.
v3: the test is a walk. The viewer holds the phone still (about 15 cm), closes the left eye and keeps the right eye on
the "+"; 核算员 walks right and back, and vanishes each time he passes the blind spot (the user saw this work on a
phone with walk_test.py; the v2 test, moving the phone until a standing figure vanished, did not work for them)."""
BPM = 100
BEAT = 60 / BPM          # 0.6 s
BAR = 4 * BEAT           # 2.4 s


def b(bars):
    return round(bars * BAR, 6)


T_HOP = 0.6          # he hops once at the start
T_INS = (b(1), b(1.5), b(2), b(2.5))   # the three instruction lines and the note: 2.4, 3.6, 4.8, 6.0
T_FOCUS = T_INS[3]   # 6.0   「盯住 +，别看他」 replaces the opening line
T_HOLD = b(3)        # 7.2   he starts walking right; outside his walking band only the "+" changes until T_GONE
T_TURN = b(5)        # 12.0  he turns and walks back
T_GONE = b(7)        # 16.8  「走到半路，他是不是没了？」
T_SIGN = b(8)        # 19.2  the sign pops up: 「我一直在这儿」
T_SIGN2 = b(8.5)     # 20.4  「他一直都在——是你的眼睛把他弄丢了」
T_EYE = b(10)        # 24.0  the right eye from above
T_EYE2 = b(11)       # 26.4  「视神经从这里出去，这里没有感光细胞」
T_TOP = b(12.5)      # 30.0  the blind spot, 15 degrees outside the gaze
T_BOTH = b(14)       # 33.6  the left eye covers it
T_FILL = b(15.5)     # 37.2  the brain paints the wall over him (close-up)
T_STAMP = b(16)      # 38.4  「已补图」
T_END = b(17)        # 40.8  back to the first frame; the share line
DUR = b(18.5)        # 44.4
BLINK = BEAT * 2     # the "+" blinks red once every half bar during the walk (with the tick)
KEYFRAMES = (0.0, T_HOLD, T_TURN, T_GONE, T_SIGN, T_EYE, T_EYE2, T_TOP, T_BOTH, T_FILL, T_STAMP, T_END)
