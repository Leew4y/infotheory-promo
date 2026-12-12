/**
 * End-to-end cases for scripts/pack.ts:
 *
 *   bun scripts/test-pack.ts        (just test-pack)
 *
 * A package holds commits, so the fixtures need commits of their own: everything happens in a temporary clone of this
 * repository (with this working tree's changes on top), never here. Two films from templates/film/:
 *   pack-fixture  a title and a scene that shows a capture (a drifting gradient; its file name has a space) under one narrated
 *                 line (fake voice), mixed over a music file from outside the repository;
 *   pack-plain    the title alone, without narration: its sound is out/pack-plain/music.wav itself, or a small score.py's.
 * Cases:
 *   1. refused, naming the file, with nothing written and nothing left behind: an untracked file; a changed file, also one
 *      git was told not to look at; an ignored *.mp4 in the film's directory; a capture's source that is missing, or
 *      changed; the mix's music file missing; a voice prompt (--no-video too) or a line's
 *      audio the commit lacks; a shallow clone;
 *   2. the package: exactly its files (no ._ files of macOS tar), the source and the music byte for byte, a bundle that
 *      clones to the commit, the MP4's sha256; from a commit only a detached HEAD reaches too; dist/ is not touched;
 *   3. refused, the earlier package left as it was: an MP4 that is not the film at this commit; an MP4 exported from
 *      capture frames that are not the source's. --no-video packs without it; a new package takes the old one's proof away;
 *   4. the sound: a music file used without a mix is packed, an MP4 whose sound has no reference here is refused, a
 *      score that does not run is refused, a score's own output is not packed, another file in its place is;
 *   5. --from refuses a package with one byte changed, one cut short, and ones whose manifest is damaged or no longer lists
 *      RESTORE.md, the music or the source; and takes a whole one, through `just pack-check`, from a path with a space;
 *   6. --prove makes the film again in another directory and finds the delivered MP4 next to the package to be it; it fails
 *      when that MP4 is not there, and for a package that names another picture as the delivered MP4 (so it does compare);
 *      the film without a mix is proved too;
 *   7. the commands of RESTORE.md, run by bash as they are written, make the film and accept the MP4 (not on Windows);
 *   8. SIGTERM to pack alone ends what it started and removes its directories (not on Windows).
 * Needs git, just, uv, ffmpeg, the font library and the pinned browser in .cache/ (linked into the clone, --reuse-cache).
 * Several minutes. Exit code 0 when every case behaves as expected, 1 otherwise.
 */
import { appendFileSync, copyFileSync, cpSync, existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, realpathSync, renameSync, rmSync, symlinkSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { sha256 } from './lib/captures';

const HERE = path.resolve(import.meta.dir, '..');
const TMP = realpathSync(mkdtempSync(path.join(tmpdir(), 'test-pack-')));
const ROOT = path.join(TMP, 'repo'), ID = 'pack-fixture', PLAIN = 'pack-plain';
/** The temporary directory of every command here; left() lists pack's own directories in it: none after a run, unless a proof failed. */
const SCRATCH = path.join(TMP, 'scratch'), left = () => ls(SCRATCH).filter((f) => f.startsWith('film-pack-'));
const FILM = path.join(ROOT, 'films', ID), OUT = path.join(ROOT, 'out', ID), PACKS = path.join(OUT, 'pack');
const VIDEO = path.join(OUT, `${ID}.mp4`), SOURCE = path.join(OUT, 'sources', 'demo clip.mp4'), MUSIC = path.join(TMP, 'my tone.wav');
const POSIX = process.platform !== 'win32';

const ENV = { ...process.env, COPYFILE_DISABLE: '1', TMPDIR: SCRATCH, TEMP: SCRATCH, TMP: SCRATCH };
const run = (cmd: string[], cwd = ROOT) => {
  const p = Bun.spawnSync(cmd, { cwd, env: ENV, stdout: 'pipe', stderr: 'pipe' });
  return { code: p.exitCode ?? 1, out: p.stdout.toString(), err: p.stderr.toString() };
};
const step = (what: string, cmd: string[], cwd = ROOT): string => {
  const r = run(cmd, cwd);
  if (r.code !== 0) throw new Error(`${what} failed (${r.code}): ${(r.err || r.out).trim().split('\n').slice(-6).join('\n')}`);
  return r.out.trim();
};
const git = (...a: string[]) => step(`git ${a[0]}`, ['git', '-c', 'user.name=test', '-c', 'user.email=test@example.invalid', '-c', 'commit.gpgsign=false', '-c', 'core.hooksPath=/dev/null', ...a]);
const commit = (m: string) => { git('add', '-A'); git('commit', '-q', '-m', m); };
const pack = (film: string, ...a: string[]) => run(['bun', 'scripts/pack.ts', '--film', film, ...a]);
const from = (tar: string, ...a: string[]) => run(['bun', 'scripts/pack.ts', '--from', tar, ...a]);
const ls = (dir: string) => (existsSync(dir) ? readdirSync(dir).sort() : []);
const json = (f: string) => JSON.parse(readFileSync(f, 'utf8'));
const edit = (f: string, a: string | RegExp, b: string) => {
  const s = readFileSync(f, 'utf8'), t = s.replace(a, b);
  if (t === s) throw new Error(`${path.relative(ROOT, f)}: nothing to replace for ${a}; update this test`);
  writeFileSync(f, t);
};

const failures: string[] = [];
const check = (what: string, ok: boolean, detail = '') => { if (ok) console.log(`ok    ${what}`); else { failures.push(`${what}${detail ? `: ${detail}` : ''}`); console.log(`FAIL  ${what}`); } };
type Result = ReturnType<typeof run>;
const said = (r: Result) => `exit ${r.code}, said: ${(r.err || r.out).trim().slice(0, 700)}`;
/** Refused: exit 1, every one of `names` in the message, out/<film>/pack/ as it was, no temporary directory left. */
const refused = (what: string, film: string, args: string[], ...names: string[]) => {
  const dir = path.join(ROOT, 'out', film, 'pack'), state = () => JSON.stringify(ls(dir).map((f) => [f, Bun.hash(readFileSync(path.join(dir, f))).toString()]));
  const before = state(), r = pack(film, ...args);
  check(`refused: ${what}`, r.code === 1 && names.every((n) => r.err.includes(n)) && state() === before && !left().length, `${said(r)}; pack/ ${state() === before ? 'as it was' : `changed: ${ls(dir)}`}, temporary [${left()}]`);
};

const exportFilm = (film: string, ...a: string[]) => { step('build', ['just', 'build', film]); step(`export ${film}`, ['bun', 'scripts/export.ts', '--film', film, '--workers', '4', ...a]); };
const mix = (film: string, music: string) => {
  step('build', ['just', 'build', film]);
  step('placements', ['bun', 'scripts/export.ts', '--film', film, '--narration']);
  step('mix', ['uv', 'run', '--project', 'audio', 'python', 'audio/mix.py', '--film', film, '--music', music]);
};
/** Pack `dir` (an unpacked package) again as `to`, after `change` on its directory and manifest. */
const repack = (dir: string, to: string, change: (d: string, m: ReturnType<typeof json>) => void) => {
  const at = mkdtempSync(path.join(TMP, 'edit-')), d = path.join(at, path.basename(dir));
  cpSync(dir, d, { recursive: true });
  const m = json(path.join(d, 'manifest.json'));
  change(d, m);
  writeFileSync(path.join(d, 'manifest.json'), JSON.stringify(m));
  mkdirSync(path.dirname(to), { recursive: true });
  step('tar', ['tar', '-cf', to, path.basename(dir)], at);
};
const drop = (f: string) => (d: string, m: ReturnType<typeof json>) => { rmSync(path.join(d, f)); m.files = m.files.filter((x: { path: string }) => x.path !== f); };

try {
  mkdirSync(SCRATCH);
  // ---------- the clone, with this working tree's changes ----------
  step('clone', ['git', 'clone', '-q', HERE, ROOT], TMP);
  for (const f of step('ls-files', ['git', 'ls-files', '-z', '-m', '-o', '--exclude-standard'], HERE).split('\0').filter(Boolean)) {
    if (existsSync(path.join(HERE, f))) { mkdirSync(path.dirname(path.join(ROOT, f)), { recursive: true }); copyFileSync(path.join(HERE, f), path.join(ROOT, f)); }
    else rmSync(path.join(ROOT, f), { force: true });
  }
  const link = (repo: string) => {
    mkdirSync(path.join(repo, '.cache'), { recursive: true });
    for (const c of ['fonts', 'chrome', 'uv']) {
      const at = path.join(HERE, '.cache', c);
      if (existsSync(at)) symlinkSync(realpathSync(at), path.join(repo, '.cache', c), 'junction');
    }
  };
  link(ROOT);
  step('bun install', ['bun', 'install', '--frozen-lockfile']);

  // ---------- the films ----------
  const title = path.join(FILM, 'scenes', 'title.ts');
  for (const f of [ID, PLAIN]) {
    step('new-film', ['bun', 'scripts/new-film.ts', f, '--style', 'nebula']);
    const scenes = path.join(ROOT, 'films', f, 'scenes');
    for (const s of ['idea.ts', 'end.ts']) rmSync(path.join(scenes, s));
    writeFileSync(path.join(scenes, 'index.ts'), `import './title';\n${f === ID ? "import './clip';\n" : ''}`);
    edit(path.join(scenes, 'title.ts'), /dur: 6/, 'dur: 4');
    edit(path.join(ROOT, 'films', f, 'film.ts'), /chapters: 1/, 'chapters: 0');
  }
  writeFileSync(path.join(FILM, 'scenes', 'clip.ts'), `import { demoScene } from '../../../engine';\nimport clip from '../captures/clip.json';\n\ndemoScene({ name: 'clip', asset: clip as never, title: 'clip', narration: {} });\n`);
  mkdirSync(path.dirname(SOURCE), { recursive: true });
  step('source', ['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'gradients=size=1280x720:rate=30:duration=6:c0=0x204060:c1=0x90a8c0:nb_colors=2:seed=1:speed=0.01', '-c:v', 'libx264', '-crf', '16', '-pix_fmt', 'yuv420p', SOURCE]);
  step('import-capture', ['bun', 'scripts/import-capture.ts', '--film', ID, '--id', 'clip', SOURCE]);
  writeFileSync(path.join(FILM, 'narration.json'), JSON.stringify({ voice: 'cosyvoice-zero-shot', lines: [{ id: 'one', scene: 'clip', text: '熵是什么', read: '熵是什么这个问题我们从一枚硬币说起慢慢讲清楚' }] })); // long enough for the mix to reach its loudness
  step('narrate', ['bun', 'scripts/narrate.ts', '--film', ID, '--backend', 'fake']);
  edit(path.join(FILM, 'film.ts'), "import { defineFilm, selectStyle } from '../../engine';", "import { defineFilm, selectStyle, useNarration } from '../../engine';\nimport script from './narration.json';\nimport lock from './narration.lock.json';");
  edit(path.join(FILM, 'film.ts'), /(export default defineFilm\([^;]*\);)/, '$1\nuseNarration(script as never, lock as never);');
  for (const f of [ID, PLAIN]) step('fonts', ['bun', 'scripts/fonts.ts', '--film', f]);
  commit('fixtures');
  step('tone', ['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'sine=frequency=330:sample_rate=44100:duration=20', '-c:a', 'pcm_s16le', MUSIC]);
  mix(ID, MUSIC);
  exportFilm(ID);
  if (git('status', '--porcelain')) throw new Error(`the fixture is not clean after its export: ${git('status', '--porcelain')}`);
  const HEAD = git('rev-parse', 'HEAD'), NAME = `${ID}-${HEAD.slice(0, 7)}`, TAR = path.join(PACKS, `${NAME}.tar`);
  const GOOD = path.join(TMP, 'good.mp4');
  copyFileSync(VIDEO, GOOD);

  // ---------- 1. refusals ----------
  const stray = path.join(ROOT, 'note.txt');
  writeFileSync(stray, 'x');
  refused('an untracked file', ID, [], 'note.txt');
  rmSync(stray);
  const before = readFileSync(title, 'utf8');
  appendFileSync(title, '// changed\n');
  refused('a changed file', ID, [], `films/${ID}/scenes/title.ts`);
  git('update-index', '--assume-unchanged', `films/${ID}/scenes/title.ts`);
  refused('a changed file git was told not to look at', ID, [], `films/${ID}/scenes/title.ts`, 'assume-unchanged');
  git('update-index', '--no-assume-unchanged', `films/${ID}/scenes/title.ts`);
  writeFileSync(title, before);
  const ignored = path.join(FILM, 'assets', 'clip.mp4');
  mkdirSync(path.dirname(ignored));
  writeFileSync(ignored, 'x');
  refused('an ignored video in the film', ID, [], `films/${ID}/assets/clip.mp4`);
  rmSync(path.dirname(ignored), { recursive: true });
  const recorded = await sha256(SOURCE), aside = path.join(TMP, 'aside');
  renameSync(SOURCE, aside);
  refused("a capture's source missing", ID, [], 'demo clip.mp4', recorded);
  copyFileSync(aside, SOURCE);
  appendFileSync(SOURCE, 'x');
  refused("a capture's source changed", ID, [], 'demo clip.mp4', 'is another file');
  renameSync(aside, SOURCE);
  renameSync(MUSIC, aside);
  refused('the music of the mix missing', ID, [], 'my tone.wav', 'gone');
  renameSync(aside, MUSIC);
  // a voice whose prompt this machine has and the commit does not
  const voice = path.join(ROOT, 'voices', 'pack-voice'), exclude = path.join(ROOT, '.git', 'info', 'exclude');
  cpSync(path.join(ROOT, 'voices', 'cosyvoice-zero-shot'), voice, { recursive: true });
  const excluded = existsSync(exclude) ? readFileSync(exclude, 'utf8') : '';
  mkdirSync(path.dirname(exclude), { recursive: true });
  writeFileSync(exclude, `${excluded}\nvoices/pack-voice/prompt.wav\n`);
  edit(path.join(FILM, 'narration.json'), 'cosyvoice-zero-shot', 'pack-voice');
  step('narrate', ['bun', 'scripts/narrate.ts', '--film', ID, '--backend', 'fake']);
  commit('a voice without its prompt');
  refused('a voice prompt that is not in the commit, with --no-video', ID, ['--no-video'], 'pack-voice', 'prompt.wav');
  git('reset', '-q', '--hard', HEAD);
  rmSync(voice, { recursive: true, force: true });
  writeFileSync(exclude, excluded);
  // the mix and the MP4 are there, but the commit could not make the mix again
  git('rm', '-q', `films/${ID}/narration/one.flac`);
  git('commit', '-q', '-m', 'a narration file lost');
  refused("a line's audio that is not in the commit", ID, [], 'one.flac');
  git('reset', '-q', '--hard', HEAD);
  const shallow = path.join(TMP, 'shallow');
  step('shallow clone', ['git', 'clone', '-q', '--depth', '1', `file://${ROOT}`, shallow], TMP);
  const sh = run(['bun', 'scripts/pack.ts', '--film', ID], shallow);
  check('refused: a shallow clone', sh.code === 1 && sh.err.includes('shallow'), said(sh));

  // ---------- 2. the package ----------
  const marker = path.join(ROOT, 'dist', ID, 'marker');
  writeFileSync(marker, 'a build someone is looking at');
  const made = run(['just', 'pack', ID]);
  check('just pack', made.code === 0 && ls(PACKS).join() === `${NAME}.tar` && !left().length, `[${ls(PACKS)}] temporary [${left()}] ${said(made)}`);
  if (made.code !== 0) throw new Error('no package to go on with');
  check('the build in dist/ is left alone', existsSync(marker));
  const X = path.join(TMP, 'x'), D = path.join(X, NAME);
  mkdirSync(X);
  step('tar', ['tar', '-xf', TAR], X);
  const names = step('tar -t', ['tar', '-tf', TAR], X).split('\n').map((l) => l.trim()).filter((l) => !l.endsWith('/')).sort();
  const want = ['RESTORE.md', 'manifest.json', 'music/music.wav', 'repo.bundle', 'sources/demo clip.mp4'].map((f) => `${NAME}/${f}`).sort();
  check('it holds exactly its files', names.join('|') === want.join('|'), names.join(' | '));
  check('the source video and the music, byte for byte', (await sha256(path.join(D, 'sources', 'demo clip.mp4'))) === recorded && (await sha256(path.join(D, 'music', 'music.wav'))) === (await sha256(MUSIC)));
  const m = json(path.join(D, 'manifest.json'));
  check('the manifest names the commit and the MP4', m.commit === HEAD && m.video?.sha256 === (await sha256(VIDEO)), JSON.stringify({ commit: m.commit, video: m.video }));
  step('clone of the bundle', ['git', 'clone', '-q', path.join(D, 'repo.bundle'), path.join(X, 'repo')], X);
  check('its bundle clones to the commit', step('rev-parse', ['git', 'rev-parse', 'HEAD'], path.join(X, 'repo')) === HEAD && existsSync(path.join(X, 'repo', 'films', ID, 'main.ts')));

  git('checkout', '-q', '--detach');
  git('commit', '-q', '--allow-empty', '-m', 'on no branch');
  const loose = `${ID}-${git('rev-parse', '--short=7', 'HEAD')}.tar`, det = pack(ID, '--no-video');
  check('pack from a commit only a detached HEAD reaches', det.code === 0 && ls(PACKS).includes(loose) && from(path.join(PACKS, loose)).code === 0, said(det));
  rmSync(path.join(PACKS, loose), { force: true });
  git('checkout', '-q', '-');

  // ---------- 3. an MP4 of another state ----------
  const frames = path.join(ROOT, '.cache', 'captures', ID, 'clip'), count = ls(frames).length;
  rmSync(frames, { recursive: true });
  mkdirSync(frames);
  step('other frames', ['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc=size=1280x720:rate=30', '-frames:v', String(count), '-start_number', '0', '-q:v', '2', path.join(frames, '%05d.jpg')]);
  exportFilm(ID);
  const own = run(['just', 'verify', ID]);
  check("(just verify accepts an MP4 made from the frames in the cache, whichever they are)", own.code === 0, said(own));
  refused("an MP4 made from frames that are not the source's", ID, [], 'verify-picture', '--no-video');
  step('captures', ['just', 'captures', ID]);
  copyFileSync(GOOD, VIDEO);

  edit(title, /size: \d+/, 'size: 40');
  commit('the title smaller');
  refused('an MP4 that is not the film at this commit', ID, [], 'verify-picture', '--no-video');
  const nv = pack(ID, '--no-video');
  check('--no-video packs without it', nv.code === 0 && ls(PACKS).length === 2, said(nv));
  git('reset', '-q', '--hard', HEAD);
  for (const f of ls(PACKS)) if (f !== `${NAME}.tar`) rmSync(path.join(PACKS, f));

  // ---------- 4. the sound ----------
  const P = path.join(ROOT, 'out', PLAIN), PP = path.join(P, 'pack'), manifestOf = (film: string) => {
    const dir = path.join(ROOT, 'out', film, 'pack'), tar = ls(dir).filter((f) => f.endsWith('.tar'));
    return tar.length === 1 ? JSON.parse(step('tar -xO', ['tar', '-xOf', path.join(dir, tar[0]), `${tar[0].slice(0, -4)}/manifest.json`])) : { tar };
  };
  mkdirSync(P, { recursive: true });
  const bed = path.join(P, 'music.wav');
  // at the loudness the film is checked for (-16 LUFS): a music file used as it is
  step('bed', ['ffmpeg', '-v', 'error', '-y', '-i', MUSIC, '-t', '4', '-af', 'loudnorm=I=-16:TP=-1.5', '-ar', '44100', '-ac', '2', bed]);
  exportFilm(PLAIN);
  const direct = pack(PLAIN), dm = manifestOf(PLAIN);
  check('a music file used without a mix is packed', direct.code === 0 && dm.sound?.kind === 'file' && dm.sound.mixed === false && dm.files.some((f: { path: string }) => f.path === 'music/music.wav') && dm.video !== null, `${said(direct)} ${JSON.stringify(dm.sound)}`);
  const plainTar = path.join(PP, ls(PP)[0]), dp = from(plainTar, '--prove', '--reuse-cache');
  check('--prove of the film without a mix', dp.code === 0 && json(plainTar.replace(/tar$/, 'prove.json')).delivered?.worstAudioWindowDb > 12, said(dp));
  const replaced = pack(PLAIN, '--no-video');
  check('a new package takes the proof of the one it replaces away', replaced.code === 0 && ls(PP).join() === path.basename(plainTar), `${said(replaced)} [${ls(PP)}]`);
  renameSync(bed, aside);
  refused('an MP4 whose sound has nothing to be compared with', PLAIN, [], 'verify-audio-unchecked');
  const score = path.join(ROOT, 'films', PLAIN, 'score.py');
  writeFileSync(score, 'import no_such_module\n');
  commit('a score that does not run');
  refused('a score that does not run, never run here, with --no-video', PLAIN, ['--no-video'], 'no_such_module');
  // a score that writes the same file every time, and then another file in its place
  writeFileSync(score, `import os, subprocess\nROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))\nsubprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'sine=frequency=220:sample_rate=44100:duration=4', '-af', 'loudnorm=I=-16:TP=-1.5', '-ar', '44100', '-ac', '2', '-fflags', '+bitexact', os.path.join(ROOT, 'out', '${PLAIN}', 'music.wav')], check=True)\n`);
  step('music', ['just', 'music', PLAIN]);
  commit('a score');
  exportFilm(PLAIN);
  rmSync(PP, { recursive: true });
  const scored = pack(PLAIN), sm = manifestOf(PLAIN);
  check("a score's own output is not packed", scored.code === 0 && sm.sound?.kind === 'score' && sm.sound.mixed === false && !sm.files.some((f: { path: string }) => f.path.startsWith('music/')), `${said(scored)} ${JSON.stringify(sm.sound)}`);
  renameSync(aside, bed);
  exportFilm(PLAIN);
  rmSync(PP, { recursive: true });
  const swapped = pack(PLAIN), wm = manifestOf(PLAIN);
  check("another file in the place of the score's output is packed", swapped.code === 0 && wm.sound?.kind === 'file' && wm.files.some((f: { path: string }) => f.path === 'music/music.wav') && swapped.out.includes('score.py'), `${said(swapped)} ${JSON.stringify(wm.sound)}`);
  git('reset', '-q', '--hard', HEAD);

  // ---------- 5. damaged packages ----------
  const bytes = readFileSync(TAR), bad = path.join(TMP, 'bad');
  mkdirSync(bad);
  const b = Buffer.from(bytes);
  b[b.length >> 1] ^= 0xff;
  writeFileSync(path.join(bad, 'flipped.tar'), b);
  writeFileSync(path.join(bad, 'cut.tar'), bytes.subarray(0, Math.floor(bytes.length * 0.6)));
  repack(D, path.join(bad, 'no-restore.tar'), drop('RESTORE.md'));
  repack(D, path.join(bad, 'no-music.tar'), drop('music/music.wav'));
  repack(D, path.join(bad, 'no-source.tar'), (d, x) => { drop('sources/demo clip.mp4')(d, x); x.sources = []; });
  repack(D, path.join(bad, 'unlisted-source.tar'), (_, x) => { x.sources = []; });
  repack(D, path.join(bad, 'no-video-key.tar'), (_, x) => { x.videp = x.video; delete x.video; });
  for (const [f, what, name] of [['no-video-key', 'a damaged name in its manifest', 'manifest.json'], ['flipped', 'one byte changed', ''], ['cut', 'its end cut off', ''], ['no-restore', 'no RESTORE.md', 'RESTORE.md'], ['no-music', 'no music', 'music/music.wav'], ['no-source', 'no source video', 'demo clip.mp4'], ['unlisted-source', 'a source its manifest does not list', 'demo clip.mp4']]) {
    const r = from(path.join(bad, `${f}.tar`));
    check(`--from refuses a package with ${what}`, r.code === 1 && r.err.includes('not a usable package') && r.err.includes(name) && !left().length, said(r));
  }

  // ---------- 6. the film made again ----------
  // the package and its MP4 moved to a backup place whose name has a space; the checkout's own MP4 is another file by now
  const BACKUP = path.join(TMP, 'My Drive'), kept = path.join(BACKUP, `${NAME}.tar`), recFile = path.join(BACKUP, `${NAME}.prove.json`);
  mkdirSync(BACKUP);
  copyFileSync(TAR, kept);
  writeFileSync(VIDEO, 'another export');
  check('just pack-check takes a whole package from a path with a space', run(['just', 'pack-check', kept]).code === 0);
  const lost = from(kept, '--prove', '--reuse-cache');
  check('--prove fails without the MP4 the package names', lost.code === 1 && lost.err.includes(`${ID}.mp4`) && lost.err.includes('--video') && !existsSync(recFile), said(lost));
  copyFileSync(GOOD, path.join(BACKUP, `${ID}.mp4`));
  const proved = run(['just', 'pack-check', kept, '--prove', '--reuse-cache']), rec = existsSync(recFile) ? json(recFile) : null;
  check('--prove makes the film again, and the MP4 next to the package is it', proved.code === 0 && rec?.comparedWithDelivered === true && rec.commit === HEAD && rec.delivered.sha256 === m.video.sha256 && rec.delivered.scenes === 2 && rec.restored.scenes === 2 && rec.sha256 === (await sha256(kept)) && !left().length, `${said(proved)} ${JSON.stringify(rec)}`);
  if (proved.code === 0) console.log(proved.out.split('\n').filter((l) => /^\s+ok |^proved/.test(l)).map((l) => `      ${l.trim()}`).join('\n'));

  // the same package, naming a delivered MP4 with a patch on its picture
  const O = path.join(TMP, 'other'), patched = path.join(O, 'patched cut.mp4');
  mkdirSync(O);
  step('patch', ['ffmpeg', '-v', 'error', '-y', '-i', GOOD, '-vf', 'drawbox=x=300:y=300:w=64:h=64:color=white:t=fill', '-c:v', 'libx264', '-crf', '18', '-pix_fmt', 'yuv420p', '-c:a', 'copy', patched]);
  const hash = await sha256(patched);
  repack(D, path.join(O, 'other.tar'), (_, x) => { x.video = { ...x.video, sha256: hash }; });
  const other = run(['just', 'pack-check', path.join(O, 'other.tar'), '--prove', '--reuse-cache', '--video', patched]);
  check('--prove fails for an MP4 with another picture', other.code === 1 && other.err.includes('delivered.mp4') && other.err.includes('verify-picture') && other.err.includes('(kept') && !existsSync(path.join(O, 'other.prove.json')), said(other));
  check('a failed proof keeps its directory, with the log', left().length === 1 && existsSync(path.join(SCRATCH, left()[0] ?? '', 'prove.log')), `[${left()}]`);
  for (const f of left()) rmSync(path.join(SCRATCH, f), { recursive: true, force: true });

  if (POSIX) {
    // ---------- 7. RESTORE.md as written ----------
    const blocks = [...readFileSync(path.join(D, 'RESTORE.md'), 'utf8').matchAll(/```bash\n([\s\S]*?)```/g)].map((x) => x[1]);
    const R = path.join(TMP, 'by hand');
    mkdirSync(R);
    cpSync(D, path.join(R, NAME), { recursive: true });
    const first = run(['bash', '-euc', blocks[0]], R), repo = path.join(R, `${NAME}-repo`);
    if (first.code === 0) link(repo);
    const second = first.code === 0 && blocks.length === 2 ? run(['bash', '-euc', blocks[1].replace(`<原来的 ${ID}.mp4>`, GOOD)], repo) : first;
    check('the commands of RESTORE.md make the film and accept the MP4', second.code === 0 && existsSync(path.join(repo, 'out', ID, `${ID}.mp4`)) && json(path.join(repo, 'out', ID, 'verify', 'verify.json')).sha256 === m.video.sha256, `${blocks.length} blocks; ${second.err.trim().split('\n').slice(-8).join('\n')}`);

    // ---------- 8. interrupted ----------
    copyFileSync(GOOD, VIDEO);
    const p = Bun.spawn(['bun', 'scripts/pack.ts', '--film', ID], { cwd: ROOT, env: ENV, stdout: 'pipe', stderr: 'pipe' });
    // what runs with a path of this test in its command (the browsers' profiles are in SCRATCH)
    const busy = () => step('ps', ['ps', '-axo', 'pid=,command=']).split('\n').filter((l) => l.includes(TMP));
    const browsers = () => busy().filter((l) => l.includes('puppeteer_dev_chrome_profile')).map((l) => +l.trim().split(' ')[0]);
    const t0 = performance.now();
    while (p.exitCode === null && performance.now() - t0 < 120_000 && !browsers().length) await Bun.sleep(50);
    const seen = browsers();
    p.kill('SIGTERM');
    const ended = await p.exited;
    await Bun.sleep(500);
    check('SIGTERM to pack ends the browsers it started and removes its directories', seen.length > 0 && ended === 130 && !busy().length && !left().length && !ls(PACKS).some((f) => f.startsWith('.work-')), `browsers ${seen}, exit ${ended}, left ${JSON.stringify(busy())} [${left()}] [${ls(PACKS)}]`);
  }
} catch (e) {
  failures.push(e instanceof Error ? e.message : String(e));
} finally {
  rmSync(TMP, { recursive: true, force: true });
}
if (failures.length) { console.error(`\nFAIL test-pack: ${failures.length}\n${failures.map((f) => `- ${f}`).join('\n')}`); process.exit(1); }
console.log('PASS test-pack');
