/**
 * The source package of a film: one file that, together with the tools this repository installs, makes the film again.
 *
 *   bun scripts/pack.ts --film <id> [--no-video] [--prove [--reuse-cache]]      (just pack <film> [...])
 *   bun scripts/pack.ts --film <id> --from <package.tar> [--prove [--reuse-cache]]   check (and prove) an existing one
 *
 * Writes out/<film>/pack/<film>-<commit>.tar, holding one directory of the same name:
 *   repo.bundle     the whole git history of the current commit: the film and the engine, styles, synthesizer, tools and
 *                   lock files at the version that made it. It needs no remote.
 *   sources/        the source videos of the film's captures. They stay outside the repository (AGENTS.md) and cannot be
 *                   made again; each must have the sha256 its manifest records.
 *   music/          the music file of the final mix, when the mix used a file instead of the film's score.py.
 *   manifest.json   film, commit, every file's sha256, the delivered MP4's sha256, the tool versions.
 *   RESTORE.md      the commands that make the film again (the same list --prove runs).
 * Not in it, because pinned versions are downloaded again: the browser, node_modules, the Python environment, the font
 * library (the film's subsets are committed) and the narration model (the narration's audio is committed). The MP4 is
 * not in it either: keep it next to the package.
 *
 * Refused (exit 1, nothing written), because the package would not make this film:
 *   - uncommitted or untracked files: a bundle holds commits only;
 *   - ignored files in films/<film>/ (.gitignore drops every *.mp4, *.mov, ...), except captures/sources/ and caches;
 *   - a capture's source, or the mix's music file, that is missing or is not the recorded one;
 *   - a shallow clone;
 *   - an out/<film>/<film>.mp4 that just verify does not accept as the film at this commit. --no-video packs without
 *     looking at it (and records no MP4).
 * Before the package is renamed into place it is unpacked again and checked: the list of files and their sha256, a clone
 * of the bundle that is at the recorded commit, and the capture manifests of that clone against sources/.
 *
 * --prove does what RESTORE.md says in a temporary directory outside this repository: clone, just setup (downloads the
 * browser and the packages), captures, music, mix, export, verify, and verify of the delivered MP4 (out/<film>/<film>.mp4)
 * against the restored build and mix. "The same film" is what verify means by it: every scene's middle frame and the
 * sound within its limits, not the same bytes. Writes <package>.prove.json and .prove.log next to the package.
 * --reuse-cache links this checkout's downloaded browser and Python packages into the restored one instead of
 * downloading them; the record says so. Captured frames are never shared: they come from sources/.
 * Exit code 0 done, 1 refused or a check failed, 2 bad arguments.
 */
import { appendFileSync, copyFileSync, existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, realpathSync, renameSync, rmSync, statSync, symlinkSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { requireFilm } from './film-arg';
import { CHROME_VERSION, PLATFORM_ID } from './lib/browser-pin';
import { capturesDir, manifestNames, mb, outSourcesDir, readManifest, sha256 } from './lib/captures';

const ROOT = path.resolve(import.meta.dir, '..');
const argv = Bun.argv.slice(2);
const usage = (m: string): never => { console.error(m); process.exit(2); };
for (let i = 0; i < argv.length; i++) {
  if (['--film', '--from'].includes(argv[i])) { if (argv[++i] === undefined) usage(`${argv[i - 1]}: no value`); }
  else if (!['--no-video', '--prove', '--reuse-cache'].includes(argv[i])) usage(`unknown argument: ${argv[i]}`);
}
const FILM = requireFilm(argv);
const FROM = argv.includes('--from') ? path.resolve(ROOT, argv[argv.indexOf('--from') + 1]) : undefined;
const NO_VIDEO = argv.includes('--no-video'), PROVE = argv.includes('--prove'), REUSE = argv.includes('--reuse-cache');
if (REUSE && !PROVE) usage('--reuse-cache belongs to --prove');
if (FROM && NO_VIDEO) usage('--no-video belongs to making a package, not to --from');
if (FROM && !existsSync(FROM)) usage(`--from ${FROM} not found`);

const FORMAT = 1;
const OUT = path.join(ROOT, 'out', FILM), PACKS = path.join(OUT, 'pack');
const VIDEO = path.join(OUT, `${FILM}.mp4`);
const rel = (p: string) => path.relative(ROOT, p).replaceAll('\\', '/');

interface Entry { path: string; bytes: number; sha256: string }
/** Where the film's sound comes from: its score.py, a music file in music/, narration without music, or no sound. */
type Sound = { kind: 'score' } | { kind: 'file'; path: string; original: string } | { kind: 'none' } | { kind: 'silent' };
interface Manifest {
  format: number; film: string; commit: string; branch: string | null; created: string;
  sound: Sound; sources: string[];
  /** The delivered MP4 this package belongs to (checked by verify against this commit), or null (--no-video, no export). */
  video: { file: string; bytes: number; sha256: string } | null;
  tools: Record<string, string>; files: Entry[];
}

class Refused extends Error {}
const refuse = (m: string): never => { throw new Refused(m); };

/** The environment of every child: without variables that point git elsewhere or change what the film's tools do. */
const ENV = Object.fromEntries(Object.entries(process.env).filter(([k]) =>
  !/^(GIT_(DIR|WORK_TREE|INDEX_FILE|COMMON_DIR|OBJECT_DIRECTORY|ALTERNATE_OBJECT_DIRECTORIES)|FILM|SCORE|CHROME_PATH|EXPORT_\w+)$/.test(k))) as Record<string, string>;
async function run(cmd: string[], cwd = ROOT): Promise<{ code: number; out: string; err: string }> {
  // COPYFILE_DISABLE: macOS tar would add a ._ file for every file with extended attributes
  const p = Bun.spawn(cmd, { cwd, env: { ...ENV, COPYFILE_DISABLE: '1' }, stdin: 'ignore', stdout: 'pipe', stderr: 'pipe' });
  const [out, err, code] = await Promise.all([new Response(p.stdout).text(), new Response(p.stderr).text(), p.exited]);
  return { code, out, err };
}
async function must(cmd: string[], cwd = ROOT): Promise<string> {
  const r = await run(cmd, cwd);
  if (r.code !== 0) throw new Error(`${cmd.slice(0, 3).join(' ')} failed (${r.code}): ${(r.err || r.out).trim().split('\n').slice(-5).join('\n')}`);
  return r.out.trim();
}
const list = (xs: string[], max = 12) => xs.slice(0, max).map((x) => `  ${x}`).join('\n') + (xs.length > max ? `\n  ... and ${xs.length - max} more` : '');

// ---------- what goes in ----------

/** Files a bundle would leave out: changes and untracked files anywhere, ignored ones in the film's directory. */
async function requireCommitted(): Promise<void> {
  const st = async (...a: string[]) => {
    const r = await run(['git', 'status', '--porcelain', '-z', '--no-renames', '--untracked-files=all', ...a]);
    if (r.code !== 0) throw new Error(`git status failed: ${r.err.trim()}`);
    return r.out.split('\0').filter(Boolean);
  };
  const open = await st();
  if (open.length) refuse(`uncommitted changes: a package holds commits only. Commit them first (or put them away):\n${list(open)}`);
  const own = /(^|\/)(__pycache__|\.DS_Store|Thumbs\.db)(\/|$)/, sources = `films/${FILM}/captures/sources/`;
  const ignored = (await st('--ignored', '--', `films/${FILM}`)).filter((l) => l.startsWith('!! ')).map((l) => l.slice(3)).filter((f) => !own.test(f) && !f.startsWith(sources));
  if (ignored.length) refuse(`files in films/${FILM}/ that .gitignore keeps out of the repository, and so out of the package:\n${list(ignored)}\nCommit them if the film uses them (git add -f), or move them out of films/${FILM}/.`);
}

/** The source video of every capture, found by name in out/<film>/sources/ or films/<film>/captures/sources/. */
async function captureSources(): Promise<string[]> {
  const found = new Map<string, { file: string; sha256: string }>(), missing: string[] = [];
  for (const n of manifestNames(FILM)) {
    const { id, source } = readManifest(FILM, n);
    const tried: string[] = [];
    let file: string | undefined;
    for (const dir of [outSourcesDir(FILM), path.join(capturesDir(FILM), 'sources')]) {
      const f = path.join(dir, source.file);
      if (!existsSync(f)) continue;
      if ((await sha256(f)) === source.sha256) { file = f; break; }
      tried.push(`${rel(f)} is another file`);
    }
    if (!file) { missing.push(`${source.file} (capture "${id}", sha256 ${source.sha256})${tried.length ? `: ${tried.join(', ')}` : ''}`); continue; }
    const same = found.get(source.file);
    if (same && same.sha256 !== source.sha256) refuse(`two captures name different source videos "${source.file}"; they cannot both go into sources/`);
    found.set(source.file, { file, sha256: source.sha256 });
  }
  if (missing.length) refuse(`source videos of captures that are not on this machine:\n${list(missing)}\nThey cannot be made again (a new recording is a new source). Put them into ${rel(outSourcesDir(FILM))}/ and pack again.`);
  return [...found.values()].map((f) => f.file);
}

async function sound(): Promise<{ sound: Sound; file?: string }> {
  const score = existsSync(path.join(ROOT, 'films', FILM, 'score.py')), meta = path.join(OUT, 'master.json');
  if (!existsSync(meta)) {
    if (!score && existsSync(path.join(ROOT, 'films', FILM, 'narration.lock.json'))) refuse(`films/${FILM} has narration and no score.py, and there is no final mix to say which music it uses: run just mix ${FILM} --music <file|none> first`);
    return { sound: { kind: score ? 'score' : 'silent' } };
  }
  const m: { music: 'none' | { path: string; sha256: string } } = JSON.parse(readFileSync(meta, 'utf8'));
  if (m.music === 'none') return { sound: { kind: 'none' } };
  if (score && m.music.path === `out/${FILM}/music.wav`) return { sound: { kind: 'score' } };
  const file = path.resolve(ROOT, m.music.path);
  if (!existsSync(file) || (await sha256(file)) !== m.music.sha256) refuse(`the final mix was made with ${m.music.path}, which is ${existsSync(file) ? 'another file now' : 'gone'}: the package could not make the sound again. Put it back, or mix again (just mix ${FILM} --music <file>).`);
  return { sound: { kind: 'file', path: `music/music${path.extname(file).toLowerCase()}`, original: path.basename(file) }, file };
}

const errorLines = (json: string): string[] => {
  try { return (JSON.parse(json) as { level: string; code: string; message: string }[]).filter((d) => d.level === 'error').map((d) => `${d.code}: ${d.message}`); } catch { return []; }
};
/** The delivered MP4, if verify accepts it as this commit's film. */
async function deliveredVideo(s: Sound, work: string): Promise<Manifest['video']> {
  if (NO_VIDEO) return null;
  if (!existsSync(VIDEO)) { console.log(`no ${rel(VIDEO)}: packing without a delivered MP4 to compare with`); return null; }
  console.log(`checking ${rel(VIDEO)} against this commit ...`);
  const hash = await sha256(VIDEO);
  const build = await run(['just', 'build', FILM]);
  if (build.code !== 0) refuse(`just build ${FILM} failed:\n${build.err.trim().split('\n').slice(-8).join('\n')}`);
  const v = await run(['bun', 'scripts/verify.ts', '--film', FILM, '--out', path.join(work, 'verify'), '--json', ...(s.kind === 'silent' ? ['--noaudio'] : [])]);
  if (v.code !== 0) refuse(`${rel(VIDEO)} is not the film at this commit, or could not be checked:\n${list(errorLines(v.out).concat(errorLines(v.out).length ? [] : v.err.trim().split('\n').slice(-5)))}\nExport again (just export ${FILM}), or pack without it: just pack ${FILM} --no-video`);
  if ((await sha256(VIDEO)) !== hash) refuse(`${rel(VIDEO)} changed while it was being checked`);
  return { file: path.basename(VIDEO), bytes: statSync(VIDEO).size, sha256: hash };
}

async function toolVersions(): Promise<Record<string, string>> {
  const first = async (...cmd: string[]) => { try { return (await must(cmd)).split('\n')[0]; } catch { return 'not found'; } };
  return { platform: PLATFORM_ID, bun: Bun.version, just: await first('just', '--version'), git: await first('git', '--version'), ffmpeg: (await first('ffmpeg', '-version')).replace(/ Copyright.*/, ''), uv: await first('uv', '--version'), 'chrome-for-testing': CHROME_VERSION };
}

// ---------- making the film again ----------

/** One step after cloning, run in the clone: a command, or files put into out/<film>/ first. */
type Step = { what: string; cmd: string[] } | { what: string; copy: { from: string; to: string } };
/** `pack` is the unpacked package, as seen from the clone. */
function restoreSteps(m: Manifest, pack: string, video: string | null): Step[] {
  const f = m.film, out = `out/${f}`, quiet = m.sound.kind === 'silent' ? ['--noaudio'] : [];
  const steps: Step[] = [{ what: '安装依赖和固定版本的浏览器', cmd: ['just', 'setup'] }];
  if (m.sources.length) steps.push(
    { what: '放回录屏源视频', copy: { from: `${pack}/sources`, to: `${out}/sources` } },
    { what: '从源视频重建素材帧', cmd: ['just', 'captures', f] });
  if (m.sound.kind === 'score') steps.push({ what: '合成配乐', cmd: ['just', 'music', f] }, { what: '最终混音', cmd: ['just', 'mix', f] });
  if (m.sound.kind === 'file') steps.push(
    { what: `放回配乐文件（原名 ${m.sound.original}）`, copy: { from: `${pack}/music`, to: `${out}/pack-music` } },
    { what: '最终混音', cmd: ['just', 'mix', f, '--music', `${out}/pack-music/${path.posix.basename(m.sound.path)}`] });
  if (m.sound.kind === 'none') steps.push({ what: '最终混音（没有配乐）', cmd: ['just', 'mix', f, '--music', 'none'] });
  steps.push({ what: '导出成片', cmd: ['just', 'export', f, '4', '18', ...quiet] }, { what: '检查新导出的成片', cmd: ['just', 'verify', f, ...quiet] });
  if (video) steps.push(
    { what: '放入原来交付的 MP4', copy: { from: video, to: `${out}/delivered.mp4` } },
    { what: '用恢复出来的片子核对原来的 MP4', cmd: ['just', 'verify', f, '--file', `${out}/delivered.mp4`, ...quiet] });
  return steps;
}

function restoreDoc(m: Manifest, name: string): string {
  const video = m.video ? `<原来的 ${m.video.file}>` : null;
  const body = restoreSteps(m, `../${name}`, video).map((s, i) => {
    if ('cmd' in s) return `# ${i + 1}. ${s.what}\n${s.cmd.join(' ')}`;
    const dir = !s.copy.to.endsWith('.mp4');
    return `# ${i + 1}. ${s.what}\n${dir ? `mkdir -p ${s.copy.to}\ncp ${s.copy.from}/* ${s.copy.to}/` : `cp "${s.copy.from}" ${s.copy.to}`}`;
  }).join('\n\n');
  return `# 恢复 ${m.film}

这个包是片子 \`${m.film}\` 在提交 \`${m.commit}\` 的完整源码（${m.created.slice(0, 10)} 打包），由 \`just pack ${m.film}\` 生成。
各文件的 sha256、当时的工具版本和交付 MP4 的 sha256 在 \`manifest.json\`。

需要先装好 git、just、bun、uv、ffmpeg（macOS 可以用仓库里的 \`Brewfile\`：\`brew bundle --no-upgrade\`），并且能联网：
浏览器、依赖包按固定版本重新下载，不在包里。

在这个包解开后的目录旁边运行：

\`\`\`bash
git clone ${name}/repo.bundle ${name}-repo
cd ${name}-repo${m.branch ? '' : `\ngit checkout ${m.commit}`}
\`\`\`

然后依次运行：

\`\`\`bash
${body}
\`\`\`

成片在 \`out/${m.film}/${m.film}.mp4\`。它和原来的 MP4 不会逐字节相同；\`just verify\` 比较的是每个场景的中间帧和声音。
${m.video ? '' : '\n打包时没有登记交付的 MP4。手上有的话，放到 `out/' + m.film + '/delivered.mp4`，再运行 `just verify ' + m.film + ' --file out/' + m.film + '/delivered.mp4`。\n'}
接着改片子：仓库的规则在 \`AGENTS.md\`，做片流程在 \`.claude/skills/make-film/SKILL.md\`。
`;
}

// ---------- the package ----------

function walk(dir: string, at = ''): string[] {
  return readdirSync(path.join(dir, at), { withFileTypes: true }).flatMap((e) => {
    const p = at ? `${at}/${e.name}` : e.name;
    return e.isDirectory() ? walk(dir, p) : [p];
  }).sort();
}
const entries = async (dir: string, files: string[]): Promise<Entry[]> => {
  const out: Entry[] = [];
  for (const f of files) out.push({ path: f, bytes: statSync(path.join(dir, f)).size, sha256: await sha256(path.join(dir, f)) });
  return out;
};

/** Unpack `tar` into `work` and check it; returns the manifest, the unpacked directory and a clone of its bundle. */
async function checkPackage(tar: string, work: string): Promise<{ m: Manifest; dir: string; repo: string; name: string }> {
  const bad = (m: string): never => { throw new Refused(`${path.basename(tar)} is not a usable package: ${m}`); };
  const into = path.join(work, 'unpacked'), repo = path.join(work, 'repo');
  mkdirSync(into, { recursive: true });
  const x = await run(['tar', '-xf', tar], into);
  if (x.code !== 0) bad(`tar cannot unpack it: ${x.err.trim().split('\n').slice(-2).join(' ')}`);
  const top = readdirSync(into), name = top[0], dir = path.join(into, name ?? '');
  if (top.length !== 1 || !existsSync(path.join(dir, 'manifest.json'))) bad('it does not hold one directory with a manifest.json');
  const m: Manifest = JSON.parse(readFileSync(path.join(dir, 'manifest.json'), 'utf8'));
  if (m.format !== FORMAT) bad(`package format ${m.format}, this tool reads ${FORMAT}`);
  if (m.film !== FILM) bad(`it is the film "${m.film}", not "${FILM}"`);
  const have = await entries(dir, walk(dir).filter((f) => f !== 'manifest.json')), want = new Map(m.files.map((f) => [f.path, f]));
  const wrong = [...have.filter((h) => want.get(h.path)?.sha256 !== h.sha256).map((h) => `${h.path}: ${want.has(h.path) ? 'changed' : 'not in the manifest'}`),
    ...m.files.filter((f) => !have.some((h) => h.path === f.path)).map((f) => `${f.path}: missing`)];
  if (wrong.length) bad(`\n${list(wrong)}`);
  await must(['git', 'clone', '-q', path.join(dir, 'repo.bundle'), repo], work);
  if (!m.branch) await must(['git', 'checkout', '-q', m.commit], repo);
  const at = await must(['git', 'rev-parse', 'HEAD'], repo);
  if (at !== m.commit) bad(`its repository is at ${at}, the manifest says ${m.commit}`);
  // the film's own manifests, read from the clone, against the videos in the package
  const caps = path.join(repo, 'films', FILM, 'captures'), got = new Map(have.map((h) => [h.path, h.sha256]));
  for (const n of existsSync(caps) ? readdirSync(caps).filter((f) => f.endsWith('.json')) : []) {
    const { source } = JSON.parse(readFileSync(path.join(caps, n), 'utf8')) as { source: { file: string; sha256: string } };
    if (got.get(`sources/${source.file}`) !== source.sha256) bad(`the source video of captures/${n} (${source.file}) is not in it`);
  }
  return { m, dir, repo, name };
}

async function makePackage(work: string): Promise<string> {
  if ((await must(['git', 'rev-parse', '--is-shallow-repository'])) === 'true') refuse('this is a shallow clone: its history cannot be bundled. Run git fetch --unshallow first.');
  const commit = await must(['git', 'rev-parse', 'HEAD']);
  const branch = (await run(['git', 'symbolic-ref', '-q', '--short', 'HEAD'])).out.trim() || null;
  await requireCommitted();
  const sources = await captureSources(), { sound: snd, file: music } = await sound();
  const video = await deliveredVideo(snd, work);

  const name = `${FILM}-${commit.slice(0, 7)}`, dir = path.join(work, 'new', name);
  mkdirSync(dir, { recursive: true });
  await must(['git', 'bundle', 'create', path.join(dir, 'repo.bundle'), 'HEAD', ...(branch ? [`refs/heads/${branch}`] : [])]);
  if (sources.length) mkdirSync(path.join(dir, 'sources'));
  for (const s of sources) copyFileSync(s, path.join(dir, 'sources', path.basename(s)));
  if (snd.kind === 'file') { mkdirSync(path.join(dir, 'music')); copyFileSync(music!, path.join(dir, snd.path)); }
  // the checks above took a while: the package must be of the state they saw
  await requireCommitted();
  if ((await must(['git', 'rev-parse', 'HEAD'])) !== commit) refuse('a commit was made while packing: run just pack again');

  const m: Manifest = { format: FORMAT, film: FILM, commit, branch, created: new Date().toISOString(), sound: snd, sources: sources.map((s) => path.basename(s)), video, tools: await toolVersions(), files: [] };
  writeFileSync(path.join(dir, 'RESTORE.md'), restoreDoc(m, name));
  m.files = await entries(dir, walk(dir));
  writeFileSync(path.join(dir, 'manifest.json'), JSON.stringify(m, null, 1) + '\n');

  const made = path.join(work, `${name}.tar`), tar = path.join(PACKS, `${name}.tar`);
  await must(['tar', '-cf', path.basename(made), '-C', 'new', name], work);
  await checkPackage(made, path.join(work, 'check'));
  renameSync(made, tar);
  console.log(`${m.files.length + 1} files, commit ${commit.slice(0, 7)}${branch ? ` (${branch})` : ''}: full history${sources.length ? `, ${sources.length} source video(s)` : ''}${snd.kind === 'file' ? `, music ${snd.original}` : ''}${video ? `, goes with ${video.file} (sha256 ${video.sha256})` : ''}`);
  return tar;
}

/** The directory --prove works in, removed on Ctrl+C; kept when a step failed, to look at. */
let proving: string | null = null;
/** Make the film again from the package alone, and compare it with the delivered MP4. */
async function prove(tar: string): Promise<void> {
  const base = tar.replace(/\.tar$/, ''), log = `${base}.prove.log`;
  writeFileSync(log, '');
  // outside the repository, so that nothing is found in a parent directory (node_modules, tsconfig.json, .git)
  const work = proving = realpathSync(mkdtempSync(path.join(tmpdir(), `pack-${FILM}-`)));
  console.log(`proving in ${work} (log: ${rel(log)})`);
  const took: Record<string, number> = {};
  const { m, dir, repo } = await checkPackage(tar, work);
  if (REUSE) for (const c of ['chrome', 'uv']) {
    const from = path.join(ROOT, '.cache', c);
    if (!existsSync(from)) continue;
    mkdirSync(path.join(repo, '.cache'), { recursive: true });
    symlinkSync(realpathSync(from), path.join(repo, '.cache', c), 'junction');
  }
  let video: string | null = null;
  if (m.video) {
    if (existsSync(VIDEO) && (await sha256(VIDEO)) === m.video.sha256) video = VIDEO;
    else console.log(`${rel(VIDEO)} is not here or is not the MP4 the package names: the film is made again but not compared with it`);
  }
  for (const s of restoreSteps(m, dir, video)) {
    if ('copy' in s) {
      const to = path.join(repo, s.copy.to), file = statSync(s.copy.from).isFile();
      mkdirSync(file ? path.dirname(to) : to, { recursive: true });
      if (file) copyFileSync(s.copy.from, to);
      else for (const f of readdirSync(s.copy.from)) copyFileSync(path.join(s.copy.from, f), path.join(to, f));
      continue;
    }
    const t0 = performance.now(), what = s.cmd.join(' ');
    const r = await run(s.cmd, repo);
    took[what] = Math.round((performance.now() - t0) / 100) / 10;
    appendFileSync(log, `$ ${what}\n${r.out}${r.err}\n`);
    if (r.code !== 0) {
      throw new Refused(`the package does not make the film: ${what} failed (${r.code}) in ${repo} (kept):\n${(r.err || r.out).trim().split('\n').slice(-12).join('\n')}`);
    }
    console.log(`  ok ${what}  ${took[what]} s`);
  }
  const v = JSON.parse(readFileSync(path.join(repo, 'out', FILM, 'verify', 'verify.json'), 'utf8'));
  const worst = Math.max(...v.picture.map((p: { difference: number }) => p.difference)), snr: number | null = v.audio?.worstWindow?.snr ?? null;
  const record = {
    package: path.basename(tar), sha256: await sha256(tar), film: FILM, commit: m.commit, proved: new Date().toISOString(),
    comparedWithDelivered: video !== null, scenes: v.picture.length, largestBlockDifference: worst, worstAudioWindowDb: snr === null ? null : Math.round(snr * 10) / 10,
    limits: v.limits, reusedCaches: REUSE ? ['.cache/chrome', '.cache/uv'] : [], tools: await toolVersions(), seconds: took,
  };
  writeFileSync(`${base}.prove.json`, JSON.stringify(record, null, 1) + '\n');
  rmSync(work, { recursive: true, force: true });
  console.log(`proved: ${video ? 'the delivered MP4 is the film this package makes' : 'the package makes the film (no delivered MP4 to compare with)'}; ${v.picture.length} scenes, largest block difference ${worst} (limit ${v.limits.picture})${snr === null ? '' : `, worst audio window ${record.worstAudioWindowDb} dB (limit ${v.limits.snr})`} -> ${rel(`${base}.prove.json`)}`);
}

mkdirSync(PACKS, { recursive: true });
const work = path.join(PACKS, `.work-${process.pid}`);
const clean = () => rmSync(work, { recursive: true, force: true });
for (const s of ['SIGINT', 'SIGTERM'] as const) process.on(s, () => { clean(); if (proving) rmSync(proving, { recursive: true, force: true }); process.exit(130); });
let code = 0;
try {
  mkdirSync(work);
  let tar = FROM;
  if (tar) { await checkPackage(tar, work); console.log(`${path.basename(tar)}: the package is whole`); }
  else tar = await makePackage(work);
  if (PROVE) { clean(); await prove(tar); }
  console.log(`${tar}\n${mb(statSync(tar).size)}, sha256 ${await sha256(tar)}`);
} catch (e) {
  console.error(e instanceof Refused ? e.message : e instanceof Error ? `pack failed: ${e.message}` : String(e));
  code = 1;
} finally { clean(); }
process.exit(code);
