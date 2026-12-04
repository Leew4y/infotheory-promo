"""《苏轼把一个月的钱挂上了房梁》: what every frame of the 3D film shows, worked out outside Blender and written to
out/dongpo/film/state.json for bl_film.py to apply. state(t) is a pure function of t (no randomness, no clock).

    ~/envs/research/bin/python tools/dongpo/anim.py      -> out/dongpo/film/state.json, rule_sheet.png

Shots, lines and times come from timeline.py; the room's measurements from bl_3d.py (repeated in ROOM below and
checked against it in bl_film.py); the figure's from rig.py.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rig  # noqa: E402
from rig import add, sub, mul, norm, lerp  # noqa: E402
import timeline as T  # noqa: E402

REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
OUT = os.path.join(REPO, 'out', 'dongpo', 'film')
FPS = T.FPS
NF = round(T.DUR * FPS)

# the room (bl_3d.py)
ROOM = {'beam_y': -0.55, 'str_top': 2.66, 'pitch': 0.072, 'n': 30, 'desk_y': -1.72, 'desk_top': 0.80, 'post_x': 1.41}
STR_X = [-ROOM['pitch'] * 14.5 + ROOM['pitch'] * i for i in range(30)]
TAKEN = 29                                  # the string he lifts down on screen (the rightmost)
DAY_TAKEN = [28, 27, 26, 25, 24]            # taken during the days montage
TUBE = (-1.02, -2.36)                       # the bamboo tube on the floor, front left of the desk
TUBE_TOP = 0.62
PILE_C = (-0.02, -1.86)                     # centre of the heap of coins on the desk
N_PILE = 60


def clamp01(x):
    return min(1.0, max(0.0, x))


def ss(t, t0, t1):
    """Smoothstep from 0 at t0 to 1 at t1."""
    k = clamp01((t - t0) / (t1 - t0)) if t1 > t0 else float(t >= t1)
    return k * k * (3 - 2 * k)


def keys(t, ks):
    """Interpolate a list of (time, value) keys with smoothstep between neighbours; holds outside."""
    if t <= ks[0][0]:
        return ks[0][1]
    for (t0, v0), (t1, v1) in zip(ks, ks[1:]):
        if t <= t1:
            return lerp(v0, v1, ss(t, t0, t1))
    return ks[-1][1]


def shot(t):
    i = max(k for k, s in enumerate(T.SHOTS) if s <= t + 1e-9)
    return T.SHOTS[i]


# ---------------------------------------------------------------- camera: per shot, (time, (cam, aim, lens)) keys
BEAM_VIEW = ((0, -3.35, 1.55), (0, -0.55, 2.10), 26.0)
CAMS = {
    T.T_HOOK: [(0.0, ((0, -3.35, 1.55), (0, -0.55, 2.12), 26.0)), (T.T_WHO, ((0, -3.02, 1.60), (0, -0.55, 2.12), 26.0))],
    T.T_WHO: [(T.T_WHO, ((0, -3.20, 1.22), (0, -1.25, 1.12), 34.0)), (T.T_RULE, ((0, -3.02, 1.22), (0, -1.25, 1.14), 40.0))],
    T.T_RULE: [(T.T_RULE, ((0.28, -2.95, 1.45), (0.04, -1.55, 1.04), 30.0)), (T.T_PILE, ((0.24, -2.84, 1.44), (0.04, -1.55, 1.04), 31.0))],
    T.T_PILE: [(T.T_PILE, ((0, -3.05, 1.30), (0, -1.68, 0.98), 32.0)), (T.T_HANG, ((0, -2.98, 1.29), (0, -1.68, 0.98), 33.0))],
    T.T_HANG: [(T.T_HANG, ((0, -2.98, 1.29), (0, -1.68, 0.98), 33.0)), (T.T_HANG + 2.4, BEAM_VIEW),
               (T.T_FORK, ((0, -3.25, 1.56), (0, -0.55, 2.10), 26.0))],
    T.T_FORK: [(T.T_FORK, ((0.35, -3.30, 1.45), (0.85, -0.80, 1.85), 28.0)), (T.T_HIDE, ((0.38, -3.20, 1.45), (0.85, -0.80, 1.82), 28.0))],
    T.T_HIDE: [(T.T_HIDE, ((0.38, -3.20, 1.45), (0.85, -0.80, 1.82), 28.0)), (T.T_DAYS, ((0.38, -3.15, 1.45), (0.85, -0.80, 1.80), 28.5))],
    T.T_DAYS: [(T.T_DAYS, ((0, -3.30, 1.50), (0, -0.55, 2.15), 24.0)), (T.T_TUBE, ((0, -3.12, 1.52), (0, -0.55, 2.15), 24.0))],
    T.T_TUBE: [(T.T_TUBE, ((-0.75, -3.65, 1.08), (-0.60, -1.95, 0.80), 26.0)), (T.T_EASE, ((-0.72, -3.52, 1.08), (-0.60, -1.95, 0.80), 27.0))],
    T.T_EASE: [(T.T_EASE, ((0, -3.10, 1.25), (0, -1.25, 1.18), 36.0)), (T.T_QUOTE, ((0, -2.98, 1.25), (0, -1.25, 1.18), 38.0))],
    T.T_QUOTE: [(T.T_QUOTE, ((0, -2.98, 1.25), (0, -1.25, 1.18), 38.0)), (T.T_IDIOM, ((0, -2.88, 1.25), (0, -1.25, 1.18), 40.0))],
    T.T_IDIOM: [(T.T_IDIOM, ((0, -3.20, 1.22), (0, -1.25, 1.10), 38.0)), (T.T_END, BEAM_VIEW)],
    T.T_END: [(T.T_END, BEAM_VIEW), (T.DUR, ((0, -3.15, 1.58), (0, -0.55, 2.10), 26.0))],
}
FSTOP = 2.8


def camera(t):
    cam, aim, lens = keys(t, CAMS[shot(t)])
    return {'cam': list(cam), 'aim': list(aim), 'lens': lens, 'fstop': FSTOP}


def hidden_fork_xy():
    """Behind the right post on the line from the hiding shot's camera through the post: the post covers it."""
    cam = CAMS[T.T_HIDE][0][1][0]
    px, py = ROOM['post_x'], ROOM['beam_y']
    y = -0.36
    k = (y - cam[1]) / (py - cam[1])
    return (cam[0] + (px - cam[0]) * k, y)


HIDE_XY = hidden_fork_xy()


# ---------------------------------------------------------------- strings, pile, fork, tube coins
def appear_time(i):
    return T.STR_APPEAR0 + (T.STR_APPEAR1 - T.STR_APPEAR0) * i / 29


def day_time(k):
    return T.T_DAYS + 0.30 + 0.45 * k


def fork_pose(t):
    """(shown, crotch C, unit direction D from butt to crotch, grip G for the +x hand) or None."""
    if not (T.T_FORK <= t < T.T_DAYS):
        return None
    side_g = (1.12, -1.00, 0.98)
    side_c = add(side_g, (0.0, 0.0, 1.0))
    loop = (STR_X[TAKEN], ROOM['beam_y'], ROOM['str_top'] - 0.03)
    if t < T.T_HIDE:
        g = keys(t, [(T.FORK_UP0, side_g), (T.FORK_HOOK, (1.18, -1.02, 1.32)), (T.FORK_LIFT + 0.4, (1.18, -1.02, 1.36)),
                     (T.FORK_DOWN, (1.20, -1.05, 0.95)), (T.FORK_DOWN + 0.6, side_g)])
        c = keys(t, [(T.FORK_UP0, side_c), (T.FORK_HOOK, add(loop, (0, -0.08, -0.07))), (T.FORK_HOOK + 0.25, loop),
                     (T.FORK_LIFT, add(loop, (0, -0.01, 0.07))), (T.FORK_LIFT + 0.4, add(loop, (-0.01, -0.16, 0.03))),
                     (T.FORK_DOWN, (1.05, -1.30, 1.32)), (T.FORK_DOWN + 0.6, side_c)])
        return c, norm(sub(c, g)), g
    # tucking it away: the fork stays upright and slides to behind the post, its butt down to the floor
    k = ss(t, T.TUCK0, T.TUCK1)
    butt0 = sub(side_c, (0, 0, rig.FORK_LEN))
    butt1 = (HIDE_XY[0], HIDE_XY[1], 0.0)
    butt = lerp(butt0, butt1, k)
    c = add(butt, (0, 0, rig.FORK_LEN))
    g = (butt[0], butt[1], 0.98 - 0.03 * k)
    return c, (0.0, 0.0, 1.0), g


def strings(t):
    out = []
    for i in range(30):
        s = {'show': True, 'scale': 1.0, 'pos': None, 'band': True}
        if T.T_WHO <= t < T.T_HANG:                      # before he hangs them (the opening is a look ahead)
            s['show'] = s['band'] = False
        elif T.T_HANG <= t < T.STR_APPEAR1 + 0.3:
            ta = appear_time(i)
            if t < ta:
                s['show'] = s['band'] = False
            else:
                k = clamp01((t - ta) / 0.22)
                s['scale'] = k * (1.0 + 0.12 * math.sin(math.pi * k))   # unrolls down from the beam, a little overshoot
        if i == TAKEN and t >= T.FORK_HOOK + 0.25 and t >= T.T_FORK:
            s['band'] = False
            fp = fork_pose(t)
            if t < T.FORK_DOWN and fp:
                s['pos'] = list(fp[0])                    # hangs from the fork's crotch
            elif t < T.T_DAYS:
                s['pos'] = None                           # in his hand: set from the hand below
                s['in_hand'] = True
            else:
                s['show'] = False
        if i in DAY_TAKEN and t >= T.T_DAYS:
            td = day_time(DAY_TAKEN.index(i))
            if t >= td + 0.15:
                s['show'] = s['band'] = False
            elif t >= td:
                s['scale'] = 1.0 - clamp01((t - td) / 0.15)
                s['band'] = False
        out.append(s)
    return out


def pile_targets():
    """60 coins in a low heap: golden-angle spiral, higher at the centre, each tilted with the slope."""
    out = []
    for k in range(N_PILE):
        u = (k + 0.5) / N_PILE
        r = 0.12 * math.sqrt(u)
        a = k * 2.39996
        x, y = PILE_C[0] + r * math.cos(a), PILE_C[1] + r * math.sin(a) * 0.8
        z = ROOM['desk_top'] + 0.003 + (0.12 - r) * 0.33 + (k % 3) * 0.0015
        tilt = 0.30 * (r / 0.12)
        out.append((x, y, z, -tilt * math.sin(a), tilt * math.cos(a), a * 1.7))
    return out


PILE = pile_targets()
PILE_ORDER = sorted(range(N_PILE), key=lambda k: -PILE[k][2])     # taken from the top of the heap first


def pile(t):
    if not (T.T_PILE <= t < T.STR_APPEAR1 + 0.3):
        return []
    coins = []
    for k in range(N_PILE):
        x, y, z, rx, ry, rz = PILE[k]
        t0 = T.PILE_DROP0 + (T.PILE_DROP1 - T.PILE_DROP0) * ((k * 37) % N_PILE) / N_PILE
        if t < t0:
            continue
        fall = 0.32
        dt = t - t0
        if dt < fall:
            h = 0.75 * (1 - (dt / fall) ** 2)
            z, spin = z + h, (1 - dt / fall) * 3.0
        else:
            h = 0.012 * max(0.0, math.sin(math.pi * (dt - fall) / 0.12)) if dt < fall + 0.12 else 0.0
            z, spin = z + h, 0.0
        gone = PILE_ORDER.index(k) // 2                  # two coins leave the heap for each string hung
        if t >= appear_time(gone):
            continue
        coins.append([x, y, z, rx + spin, ry, rz + spin])
    return coins


def toss(t):
    """Coins flying from his hand into the bamboo tube."""
    out = []
    for k, t0 in enumerate(T.TOSSES):
        dt = t - t0
        if 0 <= dt < 0.5:
            k_ = dt / 0.45
            a = TOSS_FROM
            b = (TUBE[0] + 0.01 * k, TUBE[1], TUBE_TOP - 0.05)
            p = lerp(a, b, min(k_, 1.0))
            p = (p[0], p[1], p[2] + 0.30 * math.sin(math.pi * min(k_, 1.0)) - (0.08 * (k_ - 1) if k_ > 1 else 0))
            out.append([p[0], p[1], p[2], dt * 14.0, dt * 9.0, 0.3 * k])
    return out


TOSS_FROM = (-0.42, -1.70, 1.02)
HOLD = (0.80, -1.16, 1.20)              # where he holds the string he took down


# ---------------------------------------------------------------- the figure
def blink(t):
    """1 = open, 0 = shut: a blink every 3.4 s (shifted so none falls on a cut)."""
    ph = (t + 0.9) % 3.4
    return 1.0 - math.sin(math.pi * ph / 0.16) if ph < 0.16 else 1.0


def figure(t):
    sh = shot(t)
    standing = sh in (T.T_FORK, T.T_HIDE)
    root = rig.STAND if standing else rig.SEAT
    hip = rig.HIP_STAND if standing else rig.HIP_SEAT
    yaw, lean = 0.0, 0.0                        # lean: rotation about x of the upper body, positive towards the camera
    head = [0.0, 0.0, 0.0]                      # pitch (+ looks up), yaw (+ turns to screen right), roll
    eyes, brows, sweat, brush = 'open', 0.0, None, False
    desk_y, top = ROOM['desk_y'], ROOM['desk_top']
    rest = {1: (0.16, desk_y + 0.16, top + 0.035), -1: (-0.16, desk_y + 0.16, top + 0.035)}
    hands = dict(rest)
    poles = {s: (s * 0.35, 0.12, -0.25) for s in (1, -1)}
    breathe = 0.004 * math.sin(2 * math.pi * t / 3.2)
    if sh == T.T_HOOK:
        head[0] = 0.25                          # looking up at the strings
    elif sh == T.T_WHO:
        brows = 0.38
        head[0] = keys(t, [(T.T_WHO, -0.05), (T.T_WHO + 1.0, -0.16)])
        head[2] = 0.06 * math.sin(2 * math.pi * (t - T.T_WHO) / 2.6)
        # one hand up scratching the side of his cap
        k = ss(t, T.T_WHO + 0.6, T.T_WHO + 1.2)
        scratch = (0.21, -1.31 + 0.01 * math.sin(2 * math.pi * t * 3), 1.30 + 0.012 * math.sin(2 * math.pi * t * 6))
        hands[1] = lerp(rest[1], scratch, k)
        poles[1] = (0.45, 0.05, -0.05)
        sweat = (t - T.T_WHO) % 2.0 / 2.0
    elif sh == T.T_RULE:
        brows = keys(t, [(T.T_RULE, 0.0), (T.T_RULE + 0.8, -0.32)])
        head[0] = keys(t, [(T.T_RULE, -0.10), (T.T_RULE + 0.6, -0.28), (T.T_RULE + 3.0, -0.28), (T.T_RULE + 3.5, 0.0)])
        brush = T.T_RULE + 0.15 <= t < T.T_PILE - 0.2
        # writing with his right hand (side -1: he faces the camera, so his right is screen left): short strokes down
        # a column, columns right to left, on the left part of the sheet (the sheet spans x -0.05..0.25)
        w0, w1 = T.T_RULE + 0.5, T.T_RULE + 2.7
        if w0 <= t < w1:
            k = (t - w0) / (w1 - w0)
            col = int(k * 3)
            f = (k * 3) % 1.0
            x = 0.08 - 0.05 * col
            y = desk_y + 0.0 + 0.06 * f
            lift = 0.015 * abs(math.sin(math.pi * f * 4))
            hands[-1] = (x, y, top + 0.05 + lift)
        elif t >= w1:
            hands[-1] = keys(t, [(w1, (-0.08, desk_y + 0.06, top + 0.07)), (w1 + 0.5, (-0.22, desk_y + 0.08, top + 0.16))])
        else:
            hands[-1] = keys(t, [(T.T_RULE, rest[-1]), (w0, (0.08, desk_y, top + 0.06))])
        poles[-1] = (-0.40, 0.05, -0.20)
    elif sh == T.T_PILE:
        head[0] = keys(t, [(T.T_PILE, 0.0), (T.PILE_DROP0 + 0.3, -0.30)])
        eyes = 'wide'
    elif sh == T.T_HANG:
        head[0] = keys(t, [(T.T_HANG, -0.30), (T.T_HANG + 1.6, 0.30)])
        head[1] = 0.25 * math.sin(math.pi * clamp01((t - T.STR_APPEAR0) / (T.STR_APPEAR1 - T.STR_APPEAR0)) - math.pi / 2)
    elif standing:
        fp = fork_pose(t)
        if sh == T.T_FORK:
            head[0] = keys(t, [(T.T_FORK, 0.1), (T.FORK_UP0 + 0.4, 0.42), (T.FORK_DOWN - 0.3, 0.30), (T.FORK_DOWN + 0.4, -0.05)])
            head[1] = keys(t, [(T.T_FORK, 0.0), (T.FORK_UP0 + 0.4, 0.22), (T.FORK_DOWN, 0.10)])
            c, d, g = fp
            hands[1] = g
            # the other hand: free, then on the shaft below the first, then to the string's loop at the crotch, which it
            # takes and carries down in front of him
            free = (0.80, -1.16, 1.00)
            shaft = add(g, mul(d, -0.26))
            if t < T.FORK_DOWN - 0.35:
                hands[-1] = lerp(free, shaft, ss(t, T.FORK_UP0, T.FORK_UP0 + 0.4))
            elif t < T.FORK_DOWN:
                hands[-1] = lerp(shaft, c, ss(t, T.FORK_DOWN - 0.35, T.FORK_DOWN))
            else:
                c_down = fork_pose(T.FORK_DOWN - 1e-6)[0]
                hands[-1] = lerp(c_down, HOLD, ss(t, T.FORK_DOWN, T.FORK_DOWN + 0.6))
            poles[-1] = (-0.40, 0.0, -0.3)
            poles[1] = (0.45, 0.10, -0.2)
        else:
            head[1] = keys(t, [(T.T_HIDE, 0.0), (T.LOOK_L, 0.0), (T.LOOK_L + 0.25, 0.65), (T.LOOK_R, 0.65), (T.LOOK_R + 0.3, -0.6),
                               (T.TUCK0, -0.55), (T.TUCK0 + 0.3, 0.0), (T.TURN, 0.0)])
            brows = keys(t, [(T.T_HIDE, 0.0), (T.LOOK_L, 0.25), (T.TURN - 0.1, 0.25), (T.TURN + 0.1, 0.0)])
            eyes = 'happy' if t >= T.TURN else 'open'
            c, d, g = fp
            hands[1] = g if t < T.TUCK1 + 0.05 else keys(t, [(T.TUCK1 + 0.05, g), (T.TUCK1 + 0.5, (1.13, -1.02, 0.88))])
            hands[-1] = HOLD
            poles[1] = (0.45, 0.10, -0.2)
            poles[-1] = (-0.40, 0.0, -0.3)
        lean = 0.0
    elif sh == T.T_DAYS:
        pass
    elif sh == T.T_TUBE:
        eyes = 'happy'
        head[1] = -0.30
        head[0] = -0.08
        ks = [(T.T_TUBE, rest[-1])]
        for t0 in T.TOSSES:
            ks += [(t0 - 0.28, (-0.28, -1.48, 1.08)), (t0, TOSS_FROM), (t0 + 0.2, (-0.40, -1.70, 0.98))]
        ks += [(T.TOSSES[-1] + 0.6, rest[-1])]
        hands[-1] = keys(t, ks)
        poles[-1] = (-0.45, 0.10, -0.15)
    elif sh in (T.T_EASE, T.T_QUOTE, T.T_IDIOM, T.T_END):
        k = ss(t, T.T_EASE + 0.2, T.T_EASE + 1.2)
        lean = -0.20 * k                        # leaning back (positive leans towards the camera)
        eyes = 'happy' if t >= T.T_EASE + 0.8 else 'open'
        head[0] = 0.10 * k
        hc = rig.head_centre(root, yaw, hip, lean)
        for s in (1, -1):
            behind = add(hc, (s * 0.15, 0.07, -0.02))
            hands[s] = lerp(rest[s], behind, k)
            poles[s] = lerp(poles[s], (s * 0.45, 0.05, 0.20), k)
        if sh == T.T_IDIOM or sh == T.T_END:
            head[0] = 0.10 + 0.25 * ss(t, T.T_IDIOM + 0.5, T.T_END)
    arms = {}
    for s in (1, -1):
        sp = rig.shoulder(root, yaw, hip, lean, s)
        e, h = rig.ik(sp, hands[s], add(sp, poles[s]))
        arms[str(s)] = [list(sp), list(e), list(h)]
    blink_k = blink(t) if eyes in ('open', 'wide') else 1.0
    return {'root': list(root), 'yaw': yaw, 'hip': hip + breathe, 'lean': lean, 'head': head, 'arms': arms,
            'eyes': eyes, 'blink': blink_k, 'brows': brows, 'sweat': sweat, 'brush': brush, 'standing': standing}


def light(t):
    """Multiplier on the sun and the window: dips to night between the montage's days."""
    if not (T.T_DAYS <= t < T.T_TUBE):
        return 1.0
    for k in range(len(DAY_TAKEN)):
        td = day_time(k)
        if td - 0.45 <= t < td:
            ph = (t - (td - 0.45)) / 0.45
            return 1.0 - 0.75 * math.sin(math.pi * ph)
    return 1.0


def state(t):
    fig = figure(t)
    fp = fork_pose(t)
    strs = strings(t)
    for s in strs:
        if s.pop('in_hand', False):
            s['pos'] = add(fig['arms']['-1'][2], (0.0, -0.02, 0.03))
            s['pos'] = list(s['pos'])
    return {'t': t, 'cam': camera(t), 'fig': fig,
            'fork': None if fp is None else {'c': list(fp[0]), 'd': list(fp[1])},
            'strings': strs, 'pile': pile(t), 'toss': toss(t), 'light': light(t),
            'sheet_written': t >= T.T_RULE + 2.7, 'brush_held': fig['brush']}


def rule_sheet(path):
    """The paper he writes on, once written: his rule in one vertical column (the letter's words)."""
    from PIL import Image, ImageDraw, ImageFont
    w, h = 600, 440
    im = Image.new('RGB', (w, h), (236, 226, 200))
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype(os.path.join(REPO, '.cache', 'fonts', 'NotoSerifSC[wght].ttf'), 46)
    f.set_variation_by_axes([700])
    for i, ch in enumerate('日用不得过百五十'):
        col, row = divmod(i, 4)
        d.text((w - 130 - col * 90, 40 + row * 92), ch, font=f, fill=(24, 20, 22), anchor='la')
    im.save(path)


def main():
    os.makedirs(OUT, exist_ok=True)
    frames = [state(i / FPS) for i in range(NF)]
    json.dump({'fps': FPS, 'n': NF, 'hide_xy': list(HIDE_XY), 'tube': list(TUBE), 'tube_top': TUBE_TOP,
               'frames': frames}, open(os.path.join(OUT, 'state.json'), 'w'))
    rule_sheet(os.path.join(OUT, 'rule_sheet.png'))
    print(os.path.join(OUT, 'state.json'), NF, 'frames; fork hidden at', [round(v, 3) for v in HIDE_XY])


if __name__ == '__main__':
    main()
