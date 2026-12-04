"""Takes of redpixel's narration in voice H, made the way grow1's picked voice was (2026-11-28, the user's pick F:
IndexTTS2 with the calm preset at 0.6, cloned from grow1's committed voice-H lines s1-4 + g5b, natural pace).

    ~/envs/research/bin/python tools/redpixel/voice_takes.py <out dir> [rates, default 1,2,3,4] [--ids a,b]

Uses tools/grow1/voice_takes.py for the prompt, synthesis, trimming and the speech-recognition check (Qwen3-ASR 1.7B);
the "seed" picks IndexTTS2's speaking rate (1: 1.0, 2: 0.95, 3: 0.9, 4: 1.05). One JSON line per take goes to
<out dir>/takes.jsonl. Then voice_pick.py joins one take per line into an audition file.

The script (the 核算员 speaking, deadpan; about 116 syllables):
the opening question is on frame 0; the claim is checked by test_clip.py / check.py on the decoded file (every pixel's
red below its green and its blue); r7 is the definition of colour constancy on Foster's page (Vision Research 2011:
"the perceived or apparent color of a surface remains constant despite changes in the intensity and spectral
composition of the illumination", "less commonly ... tending to remain constant"). No mechanism is named: Bach's page
lists three, and the "brain subtracts the light" quote was only seen in a search summary.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'grow1'))
import voice_takes as G  # noqa: E402

LINES = {
    'r1': '桌上这盘苹果，是什么颜色？',
    'r2': '红的，对吧。',
    'r3': '可这张图里，没有一个像素是红的。我一个一个查过了。',
    'r4': '把周围全遮住，只留下苹果。',
    'r5': '其实是灰的，还有点发青。',
    'r6': '放回去，又红了。',
    'r7': '这叫颜色恒常性：灯光换了颜色，你看到的东西，颜色却尽量不变。',
    'r8': '不信就截图，放大苹果，找一个红像素出来。',
    'r9': '你看到的是红，还是灰？',
}


def main():
    out_dir = os.path.abspath(sys.argv[1])
    rates = [int(s) for s in sys.argv[2].split(',')] if len(sys.argv) > 2 and not sys.argv[2].startswith('--') else [1, 2, 3, 4]
    ids = sys.argv[sys.argv.index('--ids') + 1].split(',') if '--ids' in sys.argv else list(LINES)
    os.makedirs(out_dir, exist_ok=True)
    ref = G.prompt(out_dir)
    tag = 'indextts2-calm'
    with open(os.path.join(out_dir, 'takes.jsonl'), 'a', encoding='utf-8') as log:
        for i in ids:
            for r in rates:
                f = os.path.join(out_dir, f'{i}_{tag}_{r}.wav')
                G.synth(LINES[i], r, 'indextts2', 'calm', ref, f)
                secs = G.trim(f)
                text = G.asr(f)
                rec = dict(id=i, seed=r, style=tag, file=f, seconds=round(secs, 2), asr=text,
                           match=G.bare(text) == G.bare(LINES[i]))
                log.write(json.dumps(rec, ensure_ascii=False) + '\n'); log.flush()
                print(f"{i:4s} rate {G.INDEX_RATES[r]:.2f}  {secs:5.2f} s  {'OK ' if rec['match'] else 'BAD'} {text}", flush=True)


if __name__ == '__main__':
    main()
