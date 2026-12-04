"""Route B (HD-2D, pixel layers in a 3D room) next to route D (a real 3D model), at phone size, for the user to pick.

    ~/envs/research/bin/python tools/dongpo/compare_bd.py
      -> films/dongpo/docs/routes_BD_side_by_side.mp4 (1080 x 1020, played twice), routes_BD_sheet.jpg (frames 1/45/90)
"""
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', 'grow1', 'pixel'))
import art  # noqa: E402
from route_flat import N  # noqa: E402
from scenes import font  # noqa: E402

DOCS = os.path.join(art.REPO, 'films', 'dongpo', 'docs')
LABEL = {'B': 'B  HD-2D（像素画立在 3D 房间里）', 'D': 'D  真 3D（立体模型）'}
BG, FG = (24, 22, 28), (245, 242, 234)


def frame(r, i, w=540, h=960):
    return Image.open(os.path.join(art.OUT, r, f'f{i:04d}.png')).convert('RGB').resize((w, h), Image.LANCZOS)


def main():
    out = os.path.join(DOCS, 'routes_BD_side_by_side.mp4')
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '1080x1020', '-r', '30',
                           '-i', '-', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '17', out], stdin=subprocess.PIPE)
    for _ in range(2):
        for i in range(1, N + 1):
            im = Image.new('RGB', (1080, 1020), BG)
            d = ImageDraw.Draw(im)
            for col, r in enumerate('BD'):
                im.paste(frame(r, i), (col * 540, 60))
                d.text((col * 540 + 270, 14), LABEL[r], font=font(26, 800), fill=FG, anchor='ma')
            ff.stdin.write(np.asarray(im).tobytes())
    ff.stdin.close()
    if ff.wait():
        sys.exit('ffmpeg failed')
    print(out)

    sheet = Image.new('RGB', (3 * 360 + 4 * 12, 2 * (640 + 60) + 12), BG)
    d = ImageDraw.Draw(sheet)
    for row, r in enumerate('BD'):
        y = 12 + row * (640 + 60)
        d.text((12, y + 8), LABEL[r], font=font(30, 900), fill=FG)
        for col, i in enumerate((1, 45, 90)):
            sheet.paste(frame(r, i, 360, 640), (12 + col * 372, y + 52))
    p = os.path.join(DOCS, 'routes_BD_sheet.jpg')
    sheet.save(p, quality=90)
    print(p)


if __name__ == '__main__':
    main()
