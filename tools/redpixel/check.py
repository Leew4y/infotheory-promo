"""Checks on 《这张图里没有一个红色像素》 (redpixel) as delivered.

    ~/envs/research/bin/python tools/redpixel/check.py [mp4, default films/redpixel/delivery/redpixel.mp4] [--quick]

1. The file: H.264 1080x1920 at 30 fps, the timeline's frame count, AAC audio as long as the picture, under 10.4 MB
   (the creator center's upload limit as we met it).
2. No red pixel in the decoded file: every pixel of every frame has R <= min(G, B) (red is the smallest channel). The
   rendered frames were checked by film.py at R <= min(G, B) - 16; yuv420p and rounding take a few levels.
3. The same pixels: the apples are drawn from the same art pixels in the scene and under the mask, so the apple pixels
   of a masked frame equal those of a scene frame. Rendered: exactly; decoded: mean difference under 2 levels.
4. A harsher encoder than ours (the platform re-encodes; its settings are not known): the file re-encoded three ways
   (x264 crf 32; scaled to 720x1280 with lanczos and x264 crf 28; x265 crf 32). Reported only, not pass/fail: pixels
   where red is above the smaller of green and blue, where red is the largest channel (how many in the apples), and
   the colour of the worst one. As of 2026-12-02 (look E, the user's pick): the 1080p x264 copy has none where red is the
   largest channel; the x265 copy up to 16 per frame on the apples (grey to the eye, worst (147, 138, 140)); the 720p
   copy about 30 per frame in the scene and up to 290 while the apples are alone on the card (worst (139, 80, 100)).
   --quick skips this.
Nothing here can check what the platform's own encoder does.
"""
import importlib.util
import json
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import film as F  # noqa: E402

REPO = F.REPO
W, H = F.W, F.H
FAIL = []


def ok(cond, msg):
    print(('ok    ' if cond else 'FAIL  ') + msg)
    if not cond:
        FAIL.append(msg)


def frames(path, w=W, h=H, extra=()):
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', path, *extra, '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                         stdout=subprocess.PIPE)
    n = w * h * 3
    while True:
        b = p.stdout.read(n)
        if len(b) < n:
            break
        yield np.frombuffer(b, np.uint8).reshape(h, w, 3)
    p.wait()


def margins(a):
    a = a.astype(np.int16)
    gb_min = np.minimum(a[..., 1], a[..., 2])
    gb_max = np.maximum(a[..., 1], a[..., 2])
    return gb_min - a[..., 0], gb_max - a[..., 0]


def main():
    path = next((a for a in sys.argv[1:] if not a.startswith('--')), os.path.join(REPO, 'films', 'redpixel', 'delivery', 'redpixel.mp4'))
    quick = '--quick' in sys.argv
    print(f'{os.path.relpath(path, REPO)}  (variant {F.VARIANT})')

    # 1. the file
    pr = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', path],
                                   capture_output=True, text=True, check=True).stdout)
    v = next(s for s in pr['streams'] if s['codec_type'] == 'video')
    a = next((s for s in pr['streams'] if s['codec_type'] == 'audio'), None)
    ok(v['codec_name'] == 'h264' and (v['width'], v['height']) == (W, H) and v['r_frame_rate'] == '30/1',
       f"video {v['codec_name']} {v['width']}x{v['height']} {v['r_frame_rate']}")
    nfr = int(v.get('nb_frames', 0))
    ok(nfr == F.NFR, f'{nfr} frames (timeline {F.NFR})')
    ok(a is not None and abs(float(a['duration']) - F.DUR) < .05, f"audio {a and a['codec_name']} {a and float(a['duration']):.2f} s")
    size = os.path.getsize(path) / 1e6
    ok(size < 10.4, f'{size:.1f} MB')

    # 2 and 3. decoded: no red pixel; the same apple pixels in the scene and under the mask
    am = F.page(F.AMASK)
    keep = am.copy()
    keep[:F.BAND_Y[1] + 10] = False                       # nothing of the band
    t_scene, t_mask = F.START['r2'] + .2, F.START['r5'] + .2
    r_scene, r_mask = np.asarray(F.frame(t_scene)), np.asarray(F.frame(t_mask))
    ok(F.lens_state(t_scene) is None and F.lens_state(t_mask) is None, 'no magnifier at the compared moments')
    ok(np.array_equal(r_scene[keep], r_mask[keep]), f'rendered: apple pixels at {t_scene:.2f} s and (masked) {t_mask:.2f} s are identical')
    worst, worst_at, dec = 255, None, {}
    want = {round(t_scene * F.FPS), round(t_mask * F.FPS)}
    for i, f in enumerate(frames(path)):
        m, _ = margins(f)
        w = int(m.min())
        if w < worst:
            worst, worst_at = w, i
        if i in want:
            dec[i] = f.copy()
    ok(worst >= 0, f'decoded: every pixel has red at most min(green, blue); worst margin {worst} (frame {worst_at})')
    ds, dm = dec[round(t_scene * F.FPS)][keep].astype(int), dec[round(t_mask * F.FPS)][keep].astype(int)
    diff = np.abs(ds - dm)
    ok(diff.mean() < 2, f'decoded: apple pixels scene vs mask differ by {diff.mean():.2f} levels on average (max {diff.max()})')

    # 4. harsher encoders
    if not quick:
        tmp = os.path.join(REPO, 'out', 'redpixel', 'harsh')
        os.makedirs(tmp, exist_ok=True)
        ways = {'x264 crf 32': (['-c:v', 'libx264', '-crf', '32', '-preset', 'veryfast'], W, H),
                '720p lanczos, x264 crf 28': (['-vf', 'scale=720:1280:flags=lanczos', '-c:v', 'libx264', '-crf', '28',
                                               '-preset', 'veryfast'], 720, 1280),
                'x265 crf 32': (['-c:v', 'libx265', '-crf', '32', '-preset', 'fast', '-x265-params', 'log-level=error'], W, H)}
        for k, (args, w, h) in ways.items():
            out = os.path.join(tmp, k.replace(' ', '_').replace(',', '') + '.mp4')
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', path, *args, '-pix_fmt', 'yuv420p', '-an', out], check=True)
            amk = am if w == W else np.asarray(__import__('PIL.Image', fromlist=['Image']).fromarray(am.astype(np.uint8) * 255)
                                                .resize((w, h))) > 127
            above_min = red_max = red_max_apple = 0
            worst_min, worst_px, worst_by = 255, None, 0
            for f in frames(out, w, h):
                m, mx = margins(f)
                above_min = max(above_min, int((m < 0).sum()))
                worst_min = min(worst_min, int(m.min()))
                red_max = max(red_max, int((mx < 0).sum()))
                red_max_apple = max(red_max_apple, int(((mx < 0) & amk).sum()))
                if mx.min() < -worst_by:
                    worst_by = -int(mx.min())
                    y, x = np.unravel_index(np.argmin(mx), mx.shape)
                    worst_px = f[y, x].tolist()
            print(f'      {k}: worst frame has {above_min} pixels with red above min(G, B) (worst by {-worst_min}), '
                  f'{red_max} with red the largest channel ({red_max_apple} in the apples)'
                  + (f'; the most so: RGB {worst_px}' if worst_px else ''))
    print('PASS' if not FAIL else f'{len(FAIL)} FAILED')
    sys.exit(1 if FAIL else 0)


if __name__ == '__main__':
    main()
