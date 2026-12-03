"""《苏轼把一个月的钱挂上了房梁》 (dongpo): beats and on-screen lines on the music's bar grid (96 BPM, 4/4: a beat
0.625 s, a bar 2.5 s). anim.py (the 3D state per frame), film.py (text) and sound.py (music, effects) all read this.

Every line rests on 苏轼《答秦太虚书》 as printed on zh.wikisource (东坡全集本) and in 教育部《成語典》's 典源 for 水到渠成
(《蘇軾文集》卷五二), both opened 2026-11-30:
  初到黄，廪入既绝，人口不少，私甚忧之。但痛自节俭，日用不得过百五十，每月朔便取四千五百钱，断为三十块，挂屋梁上，
  平旦用画叉挑取一块，即藏去叉，仍以大竹筒别贮用不尽者，以待宾客……度囊中尚可支一岁有馀，至时，别作经画，水到渠成，
  不须预虑。以此，胸中都无一事。
and 《宋史》卷338 (以黄州团练副使安置) for 「被贬到黄州」. The 成語典 says 水到渠成 「語或出」 this letter and notes it
already appears in 《景德傳燈錄》, so the film says only that the phrase is written in this letter, not that it began there.
Display lines drop a trailing ，。：；、 (AGENTS.md, display punctuation).
"""
BPM = 96
BEAT = 60 / BPM          # 0.625 s
BAR = 4 * BEAT           # 2.5 s
FPS = 30


def b(bars):
    return round(bars * BAR, 6)


# shots (start times)
T_HOOK = 0.0             # the beam with thirty strings, a slow push in
T_WHO = b(1.5)           # 3.75   down to him at the desk, worried
T_RULE = b(3.5)          # 8.75   he writes his rule
T_PILE = b(5.5)          # 13.75  a month's coins land on the desk
T_HANG = b(6.5)          # 16.25  up to the beam while the thirty strings appear
T_FORK = b(8.5)          # 21.25  dawn: he stands, lifts one string down with the fork
T_HIDE = b(10)           # 25.0   looks around, tucks the fork behind the post
T_DAYS = b(11)           # 27.5   days pass: a string a day
T_TUBE = b(12)           # 30.0   what is left over goes into the bamboo tube
T_EASE = b(13.5)         # 33.75  enough for a year and more; he leans back
T_QUOTE = b(15)          # 37.5   水到渠成，不须预虑
T_IDIOM = b(16)          # 40.0   the phrase is in this letter; up to the beam
T_END = b(17)            # 42.5   胸中都无一事
DUR = b(17.75)           # 44.375
SHOTS = (T_HOOK, T_WHO, T_RULE, T_PILE, T_HANG, T_FORK, T_HIDE, T_DAYS, T_TUBE, T_EASE, T_QUOTE, T_IDIOM, T_END)

# text cards: (start, end, kind, lines). kind 'say' = one or two display lines (second in the accent colour when
# marked with a leading '!'); 'quote' = the letter's own words on a paper card, a gloss under it; 'end' = last line
# and the source.
CARDS = [
    (T_HOOK, T_WHO, 'say', ['苏轼把一个月的钱', '!挂上了房梁']),
    (T_WHO, b(2.5), 'say', ['那年，他刚被贬到黄州']),
    (b(2.5), T_RULE, 'say', ['俸禄断了', '家里人口又多']),
    (T_RULE, b(4.5), 'say', ['他给自己定了条规矩']),
    (b(4.5), T_PILE, 'quote', ['日用不得过百五十', '每天花销不超过 150 钱']),
    (T_PILE, T_HANG, 'say', ['每月初一', '!取出 4500 钱']),
    (T_HANG, T_FORK, 'say', ['分成 30 份', '!挂上房梁']),
    (T_FORK, T_HIDE, 'say', ['每天天亮', '用画叉挑下一份']),
    (T_HIDE, T_DAYS, 'say', ['挑完', '!马上把画叉藏起来']),
    (T_DAYS, T_TUBE, 'say', ['一天一份']),
    (T_TUBE, b(12.75), 'say', ['当天用不完的', '另外存进大竹筒']),
    (b(12.75), T_EASE, 'say', ['留着招待客人']),
    (T_EASE, b(14.25), 'say', ['算下来', '钱还够用一年多']),
    (b(14.25), T_QUOTE, 'say', ['到时候', '再另想办法']),
    (T_QUOTE, T_IDIOM, 'quote', ['水到渠成，不须预虑', '到时自有办法，不必提前发愁']),
    (T_IDIOM, T_END, 'say', ['「水到渠成」这四个字', '!就写在这封信里']),
    (T_END, DUR, 'end', ['胸中都无一事', '苏轼《答秦太虚书》']),
]

# the action, on the same clock
STR_APPEAR0, STR_APPEAR1 = T_HANG + 0.5, T_HANG + 3.5     # the thirty strings appear left to right
PILE_DROP0, PILE_DROP1 = T_PILE + 0.2, T_PILE + 1.6       # the coins land, staggered
FORK_UP0, FORK_HOOK, FORK_LIFT, FORK_DOWN = T_FORK + 0.4, T_FORK + 1.6, T_FORK + 2.0, T_FORK + 3.3
LOOK_L, LOOK_R, TUCK0, TUCK1, TURN = T_HIDE + 0.15, T_HIDE + 0.65, T_HIDE + 1.0, T_HIDE + 1.7, T_HIDE + 1.9
DAY_STEPS = 5                                              # strings taken during the days montage (29 -> 24)
TOSSES = (T_TUBE + 0.6, T_TUBE + 1.25, T_TUBE + 1.9)       # three coins go into the tube
