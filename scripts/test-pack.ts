/**
 * End-to-end cases for scripts/pack.ts:
 *
 *   bun scripts/test-pack.ts        (just test-pack)
 *
 * A package holds commits, so the fixture needs commits of its own: everything happens in a temporary clone of this
 * repository (with this working tree's changes on top), never here. In it, a film from templates/film/ with a capture
 * (a numbered video whose name has a space) and a music file from outside the repository is exported, then:
 *   1. refused, naming the file, and nothing written: an untracked file; a changed file; an ignored *.mp4 in the film's
 *      directory; a capture's source that is missing, or changed; the mix's music file missing; a shallow clone;
 *   2. the package: exactly its files (no ._ files of macOS tar), the source and the music byte for byte, a bundle that
 *      clones to the commit, the MP4's sha256; from a detached HEAD too;
 *   3. an MP4 that is not the film at this commit is refused; --no-video packs without it;
 *   4. --from refuses a package with one byte changed, and one cut short;
 *   5. --prove makes the film again in another directory and finds the delivered MP4 to be it; given a package that names
 *      another picture as the delivered MP4, it fails (so it does compare).
 * Needs git, just, uv, ffmpeg, the font library and the pinned browser in .cache/ (linked into the clone, --reuse-cache).
 * A few minutes. Exit code 0 when every case behaves as expected, 1 otherwise.
 */
import { appendFileSync, copyFileSync, cpSync, existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, realpathSync, renameSync, rmSync, symlinkSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { makeNumberedVideo } from './lib/barcode';
import { sha256 } from './lib/captures';

const HERE = path.resolve(import.meta.dir, '..');
const TMP = realpathSync(mkdtempSync(path.join(tmpdir(), 'test-pack-')));
const ROOT = path.join(TMP, 'repo'), ID = 'pack-fixture';
const FILM = path.join(ROOT, 'films', ID), OUT = path.join(ROOT, 'out', ID), PACKS = path.join(OUT, 'pack');
const VIDEO = path.join(OUT, `${ID}.mp4`), SOURCE = path.join(OUT, 'sources', 'demo clip.mp4'), MUSIC = path.join(TMP, 'my tone.wav');

const run = (cmd: string[], cwd = ROOT) => {
  const p = Bun.spawnSync(cmd, { cwd, env: { ...process.env, COPYFILE_DISABLE: '1' }, stdout: 'pipe', stderr: 'pipe' });
  return { code: p.exitCode ?? 1, out: p.stdout.toString(), err: p.stderr.toString() };
};
const step = (what: string, cmd: string[], cwd = ROOT): string => {
  const r = run(cmd, cwd);
  if (r.code !== 0) throw new Error(`${what} failed (${r.code}): ${(r.err || r.out).trim().split('\n').slice(-6).join('\n')}`);
  return r.out.trim();
};
const git = (...a: string[]) => step(`git ${a[0]}`, ['git', '-c', 'user.name=test', '-c', 'user.email=test@example.invalid', '-c', 'commit.gpgsign=false', '-c', 'core.hooksPath=/dev/null', ...a]);
const commit = (m: string) => { git('add', '-A'); git('commit', '-q', '-m', m); };
const pack = (...a: string[]) => run(['bun', 'scripts/pack.ts', '--film', ID, ...a]);
const tars = () => (existsSync(PACKS) ? readdirSync(PACKS).filter((f) => f.endsWith('.tar')) : []);

const failures: string[] = [];
const check = (what: string, ok: boolean, detail = '') => { if (ok) console.log(`ok    ${what}`); else failures.push(`${what}${detail ? `: ${detail}` : ''}`); };
/** Refused: exit 1, every one of `names` in the message, no package written and no working directory left. */
const refused = (what: string, r: ReturnType<typeof pack>, ...names: string[]) => {
  const left = existsSync(PACKS) ? readdirSync(PACKS) : [];
  check(`refused: ${what}`, r.code === 1 && names.every((n) => r.err.includes(n)) && !left.length, `exit ${r.code}, left [${left}], said: ${r.err.trim().slice(0, 400)}`);
};

try {
  // ---------- the clone, with this working tree's changes ----------
  step('clone', ['git', 'clone', '-q', HERE, ROOT], TMP);
  for (const f of step('ls-files', ['git', 'ls-files', '-z', '-m', '-o', '--exclude-standard'], HERE).split('\0').filter(Boolean)) {
    if (existsSync(path.join(HERE, f))) { mkdirSync(path.dirname(path.join(ROOT, f)), { recursive: true }); copyFileSync(path.join(HERE, f), path.join(ROOT, f)); }
    else rmSync(path.join(ROOT, f), { force: true });
  }
  mkdirSync(path.join(ROOT, '.cache'));
  for (const c of ['fonts', 'chrome', 'uv']) {
    const from = path.join(HERE, '.cache', c);
    if (existsSync(from)) symlinkSync(realpathSync(from), path.join(ROOT, '.cache', c), 'junction');
  }
  step('bun install', ['bun', 'install', '--frozen-lockfile']);

  // ---------- the film ----------
  step('new-film', ['bun', 'scripts/new-film.ts', ID, '--style', 'nebula']);
  mkdirSync(path.dirname(SOURCE), { recursive: true });
  await makeNumberedVideo(SOURCE, 1);
  step('import-capture', ['bun', 'scripts/import-capture.ts', '--film', ID, '--id', 'clip', SOURCE]);
  step('fonts', ['bun', 'scripts/fonts.ts', '--film', ID]);
  commit('fixture');
  step('tone', ['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'sine=frequency=330:sample_rate=44100:duration=8', '-c:a', 'pcm_s16le', MUSIC]);
  step('build', ['just', 'build', ID]);
  step('placements', ['bun', 'scripts/export.ts', '--film', ID, '--narration']);
  step('mix', ['uv', 'run', '--project', 'audio', 'python', 'audio/mix.py', '--film', ID, '--music', MUSIC]);
  step('export', ['bun', 'scripts/export.ts', '--film', ID, '--workers', '4']);
  if (git('status', '--porcelain')) throw new Error(`the fixture is not clean after its export: ${git('status', '--porcelain')}`);
  const HEAD = git('rev-parse', 'HEAD'), NAME = `${ID}-${HEAD.slice(0, 7)}`;

  // ---------- 1. refusals ----------
  const stray = path.join(ROOT, 'note.txt');
  writeFileSync(stray, 'x');
  refused('an untracked file', pack(), 'note.txt');
  rmSync(stray);
  const title = path.join(FILM, 'scenes', 'title.ts'), before = readFileSync(title, 'utf8');
  appendFileSync(title, '// changed\n');
  refused('a changed file', pack(), `films/${ID}/scenes/title.ts`);
  writeFileSync(title, before);
  const ignored = path.join(FILM, 'assets', 'clip.mp4');
  mkdirSync(path.dirname(ignored));
  writeFileSync(ignored, 'x');
  refused('an ignored video in the film', pack(), `films/${ID}/assets/clip.mp4`);
  rmSync(path.dirname(ignored), { recursive: true });
  const recorded = await sha256(SOURCE), aside = path.join(TMP, 'aside');
  renameSync(SOURCE, aside);
  refused("a capture's source missing", pack(), 'demo clip.mp4', recorded);
  copyFileSync(aside, SOURCE);
  appendFileSync(SOURCE, 'x');
  refused("a capture's source changed", pack(), 'demo clip.mp4', 'is another file');
  renameSync(aside, SOURCE);
  renameSync(MUSIC, aside);
  refused('the music of the mix missing', pack(), 'my tone.wav', 'gone');
  renameSync(aside, MUSIC);
  const shallow = path.join(TMP, 'shallow');
  step('shallow clone', ['git', 'clone', '-q', '--depth', '1', `file://${ROOT}`, shallow], TMP);
  const sh = run(['bun', 'scripts/pack.ts', '--film', ID], shallow);
  check('refused: a shallow clone', sh.code === 1 && sh.err.includes('shallow'), `exit ${sh.code}: ${sh.err.trim().slice(0, 300)}`);

  // ---------- 2. the package ----------
  const made = pack(), TAR = path.join(PACKS, `${NAME}.tar`);
  check('pack', made.code === 0 && tars().join() === `${NAME}.tar` && readdirSync(PACKS).length === 1, `exit ${made.code} [${tars()}] ${made.err.trim().slice(0, 600)}`);
  if (made.code !== 0) throw new Error('no package to go on with');
  const X = path.join(TMP, 'x');
  mkdirSync(X);
  step('tar', ['tar', '-xf', TAR], X);
  const D = path.join(X, NAME);
  const names = step('tar -t', ['tar', '-tf', TAR], X).split('\n').map((l) => l.trim()).filter((l) => !l.endsWith('/')).sort();
  const want = ['RESTORE.md', 'manifest.json', 'music/music.wav', 'repo.bundle', 'sources/demo clip.mp4'].map((f) => `${NAME}/${f}`).sort();
  check('it holds exactly its files', names.join('|') === want.join('|'), names.join(' | '));
  check('the source video and the music, byte for byte', (await sha256(path.join(D, 'sources', 'demo clip.mp4'))) === recorded && (await sha256(path.join(D, 'music', 'music.wav'))) === (await sha256(MUSIC)));
  const m = JSON.parse(readFileSync(path.join(D, 'manifest.json'), 'utf8'));
  check('the manifest names the commit and the MP4', m.commit === HEAD && m.video?.sha256 === (await sha256(VIDEO)), JSON.stringify({ commit: m.commit, video: m.video }));
  step('clone of the bundle', ['git', 'clone', '-q', path.join(D, 'repo.bundle'), path.join(X, 'repo')], X);
  check('its bundle clones to the commit', step('rev-parse', ['git', 'rev-parse', 'HEAD'], path.join(X, 'repo')) === HEAD && existsSync(path.join(X, 'repo', 'films', ID, 'main.ts')));

  git('checkout', '-q', '--detach');
  rmSync(TAR);
  const det = pack('--no-video');
  check('pack from a detached HEAD', det.code === 0 && existsSync(TAR), det.err.trim().slice(0, 400));
  git('checkout', '-q', '-');
  rmSync(PACKS, { recursive: true });

  // ---------- 3. an MP4 of another state ----------
  const changed = before.replace(/size: \d+/, 'size: 40');
  if (changed === before) throw new Error('templates/film/scenes/title.ts: no "size: <n>" to change; update this case');
  writeFileSync(title, changed);
  commit('the title smaller');
  refused('an MP4 that is not the film at this commit', pack(), 'verify-picture', '--no-video');
  const nv = pack('--no-video');
  check('--no-video packs without it', nv.code === 0 && tars().length === 1, nv.err.trim().slice(0, 400));
  git('reset', '-q', '--hard', HEAD);
  rmSync(PACKS, { recursive: true });

  // ---------- 4. damaged packages ----------
  const again = pack();
  if (again.code !== 0) throw new Error(`pack again: ${again.err.trim()}`);
  const bytes = readFileSync(TAR);
  const flipped = path.join(TMP, 'flipped.tar'), cut = path.join(TMP, 'cut.tar');
  const b = Buffer.from(bytes);
  b[b.length >> 1] ^= 0xff;
  writeFileSync(flipped, b);
  writeFileSync(cut, bytes.subarray(0, Math.floor(bytes.length * 0.6)));
  for (const [what, f] of [['one byte changed', flipped], ['cut short', cut]]) {
    const r = pack('--from', f);
    check(`--from refuses a package with ${what}`, r.code === 1 && r.err.includes('not a usable package'), `exit ${r.code}: ${r.err.trim().slice(0, 300)}`);
  }
  check('--from accepts the package itself', pack('--from', TAR).code === 0);

  // ---------- 5. the film made again ----------
  const proved = pack('--from', TAR, '--prove', '--reuse-cache');
  const recFile = path.join(PACKS, `${NAME}.prove.json`);
  const rec = existsSync(recFile) ? JSON.parse(readFileSync(recFile, 'utf8')) : null;
  check('--prove makes the film again and the delivered MP4 is it', proved.code === 0 && rec?.comparedWithDelivered === true && rec?.commit === HEAD, `exit ${proved.code}: ${proved.err.trim().slice(0, 1200)}`);
  if (proved.code === 0) console.log(proved.out.split('\n').filter((l) => /^\s+ok |^proved/.test(l)).map((l) => `      ${l.trim()}`).join('\n'));

  // the same package, naming a delivered MP4 with a patch on its picture
  const good = path.join(TMP, 'good.mp4');
  copyFileSync(VIDEO, good);
  step('patch', ['ffmpeg', '-v', 'error', '-y', '-i', good, '-vf', 'drawbox=x=300:y=300:w=64:h=64:color=white:t=fill', '-c:v', 'libx264', '-crf', '18', '-pix_fmt', 'yuv420p', '-c:a', 'copy', VIDEO]);
  const O = path.join(TMP, 'other');
  cpSync(D, path.join(O, NAME), { recursive: true });
  writeFileSync(path.join(O, NAME, 'manifest.json'), JSON.stringify({ ...m, video: { ...m.video, sha256: await sha256(VIDEO) } }));
  step('tar', ['tar', '-cf', 'other.tar', NAME], O);
  const other = pack('--from', path.join(O, 'other.tar'), '--prove', '--reuse-cache');
  const kept = /in (\S+)[\\/]repo \(kept\)/.exec(other.err)?.[1];
  if (kept && path.basename(kept).startsWith(`pack-${ID}-`)) rmSync(kept, { recursive: true, force: true });
  check('--prove fails for an MP4 with another picture', other.code === 1 && other.err.includes('delivered.mp4') && other.err.includes('verify-picture') && !existsSync(path.join(O, 'other.prove.json')), `exit ${other.code}: ${other.err.trim().slice(0, 600)}`);
} catch (e) {
  failures.push(e instanceof Error ? e.message : String(e));
} finally {
  rmSync(TMP, { recursive: true, force: true });
}
if (failures.length) { console.error(`\nFAIL test-pack: ${failures.length}\n${failures.map((f) => `- ${f}`).join('\n')}`); process.exit(1); }
console.log('PASS test-pack');
