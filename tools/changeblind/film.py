"""《有样东西一直在变，你发现了吗》 (changeblind): the film. The 20-second challenge is test_v1's (office.py), then
time's up, a fast rewind, before | after, two lines on why, the source, and the share line over the office as it
started (so the last frame leads back into the first).

    ~/envs/research/bin/python tools/changeblind/film.py --shots 0,20.5,23,25,28,32  -> out/changeblind/shots/
    ~/envs/research/bin/python tools/changeblind/film.py --silent                     -> out/changeblind/changeblind_silent.mp4
    ~/envs/research/bin/python tools/changeblind/film.py --final                      -> films/changeblind/delivery/changeblind.mp4
                                                                                       (needs out/changeblind/music.wav)

What the film says rests on the abstract of Simons, Franconeri & Reimer 2000, Perception 29(10):1143-54 (PMID
11220207, read on PubMed): when changes are sufficiently gradual, the visible change signal does not seem to draw
attention, and large changes can go undetected. Nothing beyond that is claimed (no detection rates: the main text was
not read). frame(t) is a pure function of t. Display lines drop a trailing ，。：；、 (AGENTS.md).
"""
import math
import os
import subprocess
import sys

from PIL import ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import office  # noqa: E402
from timeline import CH0, CH1, T_UP, T_REW, T_SPLIT, T_WHY, T_SHARE, DUR, STAMP_EVERY, KEYFRAMES  # noqa: E402

office.STAMP_EVERY = STAMP_EVERY          # stamping on every second beat of the score
assert (office.CH0, office.CH1, office.T_UP) == (CH0, CH1, T_UP)

W, H, FPS = office.W, office.H, office.FPS
INK, RED, GREY = office.INK, office.RED, office.GREY
WALL0, WALL1 = office.WALL0, office.WALL1
REPO = office.REPO
say, disp, lerp = office.say, office.disp, office.lerp
SPLIT_X = 63 * office.S     # before | after divide between the monitor (ends at art column 58) and her (starts at 68)


def wall_k(t):
    """0 = cream, 1 = mint: the change during the challenge, held at time's up."""
    return min(1.0, max(0.0, (t - CH0) / (CH1 - CH0))) if t < T_REW else 1.0


def rewound(t):
    """During the rewind, the moment of the challenge shown: 20 s back to 0 in 1.25 s."""
    k = (t - T_REW) / (T_SPLIT - T_REW)
    return max(0.0, T_UP * (1 - k * k * (3 - 2 * k)))


def office_at(t_scene):
    im, d = office.page(t_scene, lerp(WALL0, WALL1, wall_k(min(t_scene, T_UP - 1e-6) if t_scene < T_UP else T_UP)))
    return im, d


def rewind_marks(d, t):
    """Two ◀ triangles and a few horizontal tape lines that run up the frame."""
    cx, cy = W // 2, 470
    for dx in (-34, 22):
        d.polygon([(cx + dx + 40, cy - 26), (cx + dx + 40, cy + 26), (cx + dx, cy)], fill=INK)
    for i in range(3):
        y = int((H - ((t - T_REW) * 1900 + i * 640)) % H)
        d.rectangle([0, y, W, y + 6], fill=(255, 255, 255))


def frame(t):
    if t < T_UP:                                   # the challenge (test_v1 exactly, but stamping every 1.25 s)
        im, d = office.page(t, lerp(WALL0, WALL1, wall_k(t)))
        say(d, (W // 2, 200), disp('这 20 秒里，'), 68)
        say(d, (W // 2, 290), '有一样东西会整个变掉', 68)
        say(d, (W // 2, 380), '你能抓到吗？', 68, fill=RED)
        say(d, (W // 2, 488), f'还剩 {math.ceil(T_UP - t)} 秒', 44, fill=GREY, weight=700)
    elif t < T_REW:                                # time's up: frozen
        im, d = office.page(t, WALL1)
        say(d, (W // 2, 240), '时间到', 76)
        say(d, (W // 2, 340), '哪里变了？', 76, fill=RED)
    elif t < T_SPLIT:                              # fast rewind to the start
        tr = rewound(t)
        im, d = office.page(tr, lerp(WALL0, WALL1, wall_k(tr)))
        rewind_marks(d, t)
        say(d, (W // 2, 290), '倒回去看', 76)
    elif t < T_SHARE:                              # before | after, then why
        a, _ = office.page(0.0, WALL0)
        b, _ = office.page(T_UP, WALL1)
        im = a.copy()
        im.paste(b.crop((SPLIT_X, 0, W, H)), (SPLIT_X, 0))
        d = ImageDraw.Draw(im)
        d.rectangle([SPLIT_X - 3, 560, SPLIT_X + 3, (office.FLOOR + office.DY) * office.S], fill=INK)
        say(d, (SPLIT_X // 2, 580), '开头', 52)
        say(d, ((SPLIT_X + W) // 2, 580), '第 20 秒', 52)
        say(d, (W // 2, 190), '整面墙换了颜色', 76, fill=RED)
        if t >= T_WHY:
            say(d, (W // 2, 308), '变得够慢，就没有「一闪」', 54)
            say(d, (W // 2, 380), '大的变化也可能看不见', 54)
            say(d, (W // 2, 470), 'Simons 等，2000，《Perception》', 34, fill=GREY, weight=500)
    else:                                          # the office as it started, the share line
        im, d = office.page(0.0, WALL0)
        say(d, (W // 2, 230), '发给朋友', 68)
        say(d, (W // 2, 320), '看 TA 能不能抓到', 68, fill=RED)
    return im.convert('RGB')


def main():
    if '--shots' in sys.argv:
        sd = os.path.join(REPO, 'out', 'changeblind', 'shots')
        os.makedirs(sd, exist_ok=True)
        for t in [float(x) for x in sys.argv[sys.argv.index('--shots') + 1].split(',')]:
            p = os.path.join(sd, f'film_t{t:06.2f}.png')
            frame(t).save(p)
            print(p)
        return
    final = '--final' in sys.argv
    out_dir = os.path.join(REPO, 'films', 'changeblind', 'delivery') if final else os.path.join(REPO, 'out', 'changeblind')
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, 'changeblind.mp4' if final else 'changeblind_silent.mp4')
    kf = ','.join(f'{x:.3f}' for x in KEYFRAMES)
    audio = ['-i', os.path.join(REPO, 'out', 'changeblind', 'music.wav')] if final else ['-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=stereo']
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                           '-r', str(FPS), '-i', '-', *audio, '-map', '0:v', '-map', '1:a', '-t', f'{DUR:.6f}',
                           '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '16', '-preset', 'medium',
                           '-x264-params', 'keyint=900:min-keyint=1:scenecut=0', '-force_key_frames', kf,
                           '-c:a', 'aac', '-b:a', '192k', '-ar', '44100', '-movflags', '+faststart', out],
                          stdin=subprocess.PIPE)
    for i in range(round(DUR * FPS)):
        ff.stdin.write(frame(i / FPS).tobytes())
    ff.stdin.close()
    if ff.wait() != 0:
        raise SystemExit('ffmpeg failed')
    print(out)


if __name__ == '__main__':
    main()
