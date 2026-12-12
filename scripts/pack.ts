/**
 * The source package of a film: one file that, together with the tools this repository installs, makes the film again.
 *
 *   bun scripts/pack.ts --film <id> [--video <mp4>|--no-video] [--prove [--reuse-cache]]       (just pack <film> [...])
 *   bun scripts/pack.ts --from <package.tar> [--prove [--video <mp4>|--no-video] [--reuse-cache]]   check (and prove) an
 *                       existing package, of any film, also one this checkout does not have    (just pack-check <tar> [...])
 *
 * Writes out/<film>/pack/<film>-<commit>.tar, holding one directory of the same name:
 *   repo.bundle     the whole git history of the current commit: the film and the engine, styles, synthesizer, tools and
 *                   lock files at the version that made it. It needs no remote.
 *   sources/        the source videos of the film's captures. They stay outside the repository (AGENTS.md) and cannot be
 *                   made again; each must have the sha256 its manifest records.
 *   music/          the music file the sound was made from, unless the film's score.py makes exactly that file.
 *   manifest.json   film, commit, every file's sha256, the delivered MP4's sha256, this machine's tool versions.
 *   RESTORE.md      the commands that make the film again (the same list --prove runs).
 * Not in it: the browser, node_modules and the Python environment, whose pinned versions are downloaded again; the font
 * library and the narration model, needed only to change text or lines (the film's font subsets and the narration's audio
 * are committed). The MP4 is not in it either: keep it next to the package.
 *
 * Refused (exit 1, nothing written), because the package would not make this film:
 *   - uncommitted or untracked files, and files git was told not to look at (assume-unchanged, skip-worktree): a bundle
 *     holds commits only;
 *   - ignored files in films/<film>/ (.gitignore drops every *.mp4, *.mov, ...), except captures/sources/ and caches;
 *   - a capture's source, or the music file of the sound, that is missing or is not the recorded one;
 *   - a shallow clone;
 *   - a commit that does not give the film: the bundle is cloned into a temporary directory, and everything RESTORE.md does
 *     before the export is done there: the captures' frames from the packaged sources, score.py, the final mix from the
 *     committed narration. Nothing of this checkout's dist/, .cache/captures/ or working tree is used or changed (downloads
 *     the clone lacks may be added to the package caches: .cache/uv here, and bun's);
 *   - an out/<film>/<film>.mp4 (or --video) that verify, run in that clone, does not accept as the film: its picture
 *     against the clone's build, its sound against the clone's; sound in the MP4 of a film that has none is refused too.
 *     --no-video packs without looking at it (and records no MP4). Only the default export is looked at: other styles,
 *     sizes and --no-captions copies come from the same source, but the package does not name or compare them.
 * The finished package is unpacked again and checked before it is moved into place: exactly the files it should have with
 * their sha256, a clone of the bundle that is at the recorded commit, and that clone's capture manifests against sources/.
 * An earlier package of the same commit is replaced only then, and the record of its proof goes with it. Not done without
 * --prove: the export itself.
 *
 * --prove does what RESTORE.md says in a temporary directory outside this repository: clone, just setup (downloads the
 * browser and the packages), captures, music, mix, export, verify, and verify of the delivered MP4 against the restored
 * build and mix. The MP4 is --video, else the one next to the package, else out/<film>/<film>.mp4; when the package names
 * one that is not found, the proof fails (--no-video: only make the film again). "The same film" is what verify means by
 * it: every scene's middle frame, and the sound (mono, 8 kHz), within its limits; not the same bytes. Writes
 * <package>.prove.json and .prove.log next to the package; a package being made is put there only once it is proved.
 * The proof runs the package's own code: prove only packages you trust.
 * --reuse-cache links this checkout's downloaded browser and Python packages into the restored one, and uses bun's package
 * cache, instead of downloading them; the record says what came from this machine. Captured frames are never shared.
 * Exit code 0 done, 1 refused or a check failed, 2 bad arguments, 130 interrupted.
 */
import { appendFileSync, copyFileSync, existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, realpathSync, renameSync, rmSync, statSync, symlinkSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { killTree } from './chrome';
import { FILM_ID, requireFilm } from './film-arg';
import { CHROME_CACHE, CHROME_VERSION, PLATFORM_ID, pinnedChrome } from './lib/browser-pin';
import { capturesDir, manifestNames, mb, outSourcesDir, readManifest, sha256 } from './lib/captures';

const ROOT = path.resolve(import.meta.dir, '..');
const argv = Bun.argv.slice(2);
const usage = (m: string): never => { console.error(m); process.exit(2); };
const VALUED = ['--film', '--from', '--video'], opts = new Map<string, string>();
for (let i = 0; i < argv.length; i++) {
  if (opts.has(argv[i])) usage(`${argv[i]} given twice`);
  if (VALUED.includes(argv[i])) {
    const v = argv[i + 1];
    if (v === undefined || v.startsWith('--')) usage(`${argv[i]}: no value`);
    opts.set(argv[i++], v);
  } else if (['--no-video', '--prove', '--reuse-cache'].includes(argv[i])) opts.set(argv[i], '');
  else usage(`unknown argument: ${argv[i]}`);
}
const file = (k: string): string | undefined => {
  const v = opts.get(k), f = v === undefined ? undefined : path.resolve(ROOT, v);
  if (f && !(existsSync(f) && statSync(f).isFile())) usage(`${k} ${f}: no such file`);
  return f;
};
const FROM = file('--from'), VIDEO_ARG = file('--video');
const NO_VIDEO = opts.has('--no-video'), PROVE = opts.has('--prove'), REUSE = opts.has('--reuse-cache');
if (REUSE && !PROVE) usage('--reuse-cache belongs to --prove');
if (NO_VIDEO && VIDEO_ARG) usage('--video or --no-video, not both');
if (FROM && !PROVE && (NO_VIDEO || VIDEO_ARG)) usage('with --from, --video and --no-video belong to --prove');
/** The film to pack; with --from the package says which it is. */
const FILM = FROM ? (opts.get('--film') ?? '') : requireFilm(argv);

const FORMAT = 1;
const rel = (p: string) => (path.relative(ROOT, p).startsWith('..') ? p : path.relative(ROOT, p).replaceAll('\\', '/'));
const outDir = (film: string) => path.join(ROOT, 'out', film);
const defaultVideo = (film: string) => path.join(outDir(film), `${film}.mp4`);

interface Entry { path: string; bytes: number; sha256: string }
/**
 * Where the film's sound comes from: its score.py, a music file in music/, narration without music, or no sound.
 * mixed: false when the export took the music itself (out/<film>/music.wav) and there is no final mix (just mix).
 */
type Sound = ({ kind: 'score' } | { kind: 'file'; path: string; original: string } | { kind: 'none' } | { kind: 'silent' }) & { mixed?: false };
interface Manifest {
  format: number; film: string; commit: string; branch: string | null; created: string;
  sound: Sound; sources: string[];
  /** The delivered MP4 this package belongs to (verify accepted it as this commit's film), or null (--no-video, no export). */
  video: { file: string; bytes: number; sha256: string } | null;
  tools: Record<string, string>; files: Entry[];
}

class Refused extends Error {}
const refuse = (m: string): never => { throw new Refused(m); };

/**
 * The environment of every child: without variables that point git, uv or tar elsewhere (UV_PROJECT_ENVIRONMENT would have
 * uv sync change an environment of the user's) or change what the film's tools do.
 */
const ENV = Object.fromEntries(Object.entries(process.env).filter(([k]) =>
  !/^(GIT_(DIR|WORK_TREE|INDEX_FILE|COMMON_DIR|OBJECT_DIRECTORY|ALTERNATE_OBJECT_DIRECTORIES)|UV_PROJECT(_ENVIRONMENT)?|VIRTUAL_ENV|TAR_OPTIONS|FILM|SCORE|CHROME_PATH|EXPORT_\w+)$/.test(k))) as Record<string, string>;
const POSIX = process.platform !== 'win32';
const children = new Set<number>();
let stopping = false;
async function run(cmd: string[], cwd = ROOT, env: Record<string, string> = {}): Promise<{ code: number; out: string; err: string }> {
  // COPYFILE_DISABLE: macOS tar would add a ._ file for every file with extended attributes. detached: a process group of
  // its own, so that an interrupt reaches everything the command started (stop() below)
  const p = Bun.spawn(cmd, { cwd, env: { ...ENV, COPYFILE_DISABLE: '1', ...env }, stdin: 'ignore', stdout: 'pipe', stderr: 'pipe', detached: POSIX });
  children.add(p.pid);
  const [out, err, code] = await Promise.all([new Response(p.stdout).text(), new Response(p.stderr).text(), p.exited]);
  if (stopping) await new Promise(() => {}); // stop() ends the process
  children.delete(p.pid);
  return { code, out, err };
}
const tail = (r: { out: string; err: string }, n: number) => (r.err || r.out).trim().split('\n').slice(-n).join('\n');
async function must(cmd: string[], cwd = ROOT): Promise<string> {
  const r = await run(cmd, cwd);
  if (r.code !== 0) throw new Error(`${cmd.slice(0, 3).join(' ')} failed (${r.code}): ${tail(r, 5)}`);
  return r.out.trim();
}
const list = (xs: string[], max = 12) => xs.slice(0, max).map((x) => `  ${x}`).join('\n') + (xs.length > max ? `\n  ... and ${xs.length - max} more` : '');

// ---------- what goes in ----------

/** Files a bundle would leave out: changes (hidden ones too) and untracked files anywhere, ignored ones in the film's directory. */
async function requireCommitted(): Promise<void> {
  const st = async (...a: string[]) => {
    const r = await run(['git', '--no-optional-locks', 'status', '--porcelain', '-z', '--no-renames', '--untracked-files=all', ...a]);
    if (r.code !== 0) throw new Error(`git status failed: ${r.err.trim()}`);
    return r.out.split('\0').filter(Boolean);
  };
  const open = await st();
  if (open.length) refuse(`uncommitted changes: a package holds commits only. Commit them first (or put them away):\n${list(open)}`);
  // a lowercase tag: assume-unchanged; S: skip-worktree (a sparse checkout's absent files are in the commit, and fine)
  const hidden = (await must(['git', 'ls-files', '-v', '-z'])).split('\0').filter((l) => /^([a-z]|S) /.test(l)).map((l) => l.slice(2)).filter((f) => existsSync(path.join(ROOT, f)));
  if (hidden.length) refuse(`files git was told not to look at (assume-unchanged or skip-worktree), so a change in them would not show:\n${list(hidden)}\nUndo it first: git update-index --no-assume-unchanged --no-skip-worktree <file>`);
  const own = /(^|\/)(__pycache__|\.DS_Store|Thumbs\.db)(\/|$)/, sources = `films/${FILM}/captures/sources/`;
  const ignored = (await st('--ignored', '--', `films/${FILM}`)).filter((l) => l.startsWith('!! ')).map((l) => l.slice(3)).filter((f) => !own.test(f) && !f.startsWith(sources));
  if (ignored.length) refuse(`files in films/${FILM}/ that .gitignore keeps out of the repository, and so out of the package:\n${list(ignored)}\nCommit them if the film uses them (git add -f), or move them out of films/${FILM}/.`);
}

/** The source video of every capture, found by name in out/<film>/sources/ or films/<film>/captures/sources/. */
async function captureSources(): Promise<{ file: string; sha256: string }[]> {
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
  return [...found.values()];
}

/** The sound as the export picks it: the final mix, else out/<film>/music.wav; and the music file it was made from. */
interface Found { sound: Sound; music?: { file: string; sha256: string } }
async function sound(): Promise<Found> {
  const film = path.join(ROOT, 'films', FILM), out = outDir(FILM), own = path.join(out, 'music.wav');
  const score = existsSync(path.join(film, 'score.py')), narrated = existsSync(path.join(film, 'narration.lock.json'));
  const asFile = (f: string, mixed?: false): Sound => {
    const ext = path.extname(f).toLowerCase();
    return { kind: 'file', path: `music/music${/^\.[a-z0-9]+$/.test(ext) ? ext : ''}`, original: path.basename(f), ...(mixed === false ? { mixed } : {}) };
  };
  if (!existsSync(path.join(out, 'master.json')) && !existsSync(path.join(out, 'master.wav'))) {
    const mixed = narrated ? {} : { mixed: false as const }; // a film with narration exports only from a final mix
    if (existsSync(own)) return { sound: score ? { kind: 'score', ...mixed } : asFile(own, mixed.mixed), music: { file: own, sha256: await sha256(own) } };
    if (!score && narrated) refuse(`films/${FILM} has narration and no score.py, and there is no final mix to say which music it uses: run just mix ${FILM} --music <file|none> first`);
    return { sound: { kind: score ? 'score' : 'silent' } };
  }
  if (!existsSync(path.join(out, 'master.json')) || !existsSync(path.join(out, 'master.wav'))) refuse(`the final mix in out/${FILM}/ is not complete (master.wav and master.json): run just mix ${FILM} again`);
  const m: { music: 'none' | { path: string; sha256: string } } = JSON.parse(readFileSync(path.join(out, 'master.json'), 'utf8'));
  if (m.music === 'none') return { sound: { kind: 'none' } };
  const f = path.resolve(ROOT, m.music.path);
  if (!existsSync(f) || (await sha256(f)) !== m.music.sha256) refuse(`the final mix was made with ${m.music.path}, which is ${existsSync(f) ? 'another file now' : 'gone'}: the package could not make the sound again. Put it back, or mix again (just mix ${FILM}${f === own ? '' : ' --music <file>'}).`);
  return { sound: score && f === own ? { kind: 'score' } : asFile(f), music: { file: f, sha256: m.music.sha256 } };
}

// ---------- the film as the package has it ----------

const clone = async (bundle: string, to: string, commit: string, branch: string | null) => {
  await must(['git', 'clone', '-q', bundle, to], path.dirname(to));
  if (!branch) await must(['git', 'checkout', '-q', commit], to);
};
/** Link this checkout's downloads into a clone: the pinned browser, if complete (another version gets a place of its own), and uv's cache. */
function shareCaches(repo: string): string[] {
  const links = [...(pinnedChrome() ? [path.join('chrome', CHROME_VERSION)] : []), 'uv'].filter((c) => existsSync(path.join(path.dirname(CHROME_CACHE), c)));
  for (const c of links) {
    const to = path.join(repo, '.cache', c);
    mkdirSync(path.dirname(to), { recursive: true });
    symlinkSync(realpathSync(path.join(path.dirname(CHROME_CACHE), c)), to, 'junction');
  }
  return links.map((c) => `.cache/${c.replaceAll('\\', '/')}`);
}

type Diag = { level: string; code: string; message: string };
/** What verify must not have said: its errors, and that it had nothing to compare the sound with. */
const faults = (ds: Diag[]) => ds.filter((d) => d.level === 'error' || d.code === 'verify-audio-unchecked').map((d) => `${d.code}: ${d.message}`);

/**
 * Make what the export needs in `tree`, from the bundle and the packaged sources alone (the steps of RESTORE.md up to the
 * export), and have verify compare the delivered MP4 there. The music file goes into the package (`put`) unless score.py
 * makes exactly that file. Returns the sound and the MP4.
 */
async function openFilm(dir: string, tree: string, at: Pick<Manifest, 'film' | 'commit' | 'branch' | 'sources'>, found: Found, put: (from: string, to: string, hash: string) => Promise<void>): Promise<{ sound: Sound; video: Manifest['video'] }> {
  console.log(`opening ${FILM} from commit ${at.commit.slice(0, 7)} in a clone ...`);
  await clone(path.join(dir, 'repo.bundle'), tree, at.commit, at.branch);
  shareCaches(tree);
  const need = async (...cmd: string[]) => {
    const r = await run(cmd, tree);
    if (r.code !== 0) refuse(`commit ${at.commit.slice(0, 7)} alone does not give the film: ${cmd.slice(0, 3).join(' ')} failed in a clone of it:\n${tail(r, 8)}`);
  };
  await need('bun', 'install', '--frozen-lockfile');
  const out = path.join(tree, 'out', FILM);
  let snd = found.sound;
  if (snd.kind === 'score') {
    await need('just', 'music', FILM);
    if (found.music && (await sha256(path.join(out, 'music.wav'))) !== found.music.sha256) {
      console.log(`${rel(found.music.file)} is not what films/${FILM}/score.py makes at this commit: the file goes into the package`);
      snd = { kind: 'file', path: 'music/music.wav', original: 'music.wav', ...(snd.mixed === false ? { mixed: false } : {}) };
    }
  }
  if (snd.kind === 'file') await put(found.music!.file, snd.path, found.music!.sha256);
  await need('just', 'cues', FILM); // builds and loads the film, also one whose sound needs no mix
  for (const s of restoreSteps({ ...at, sound: snd }, dir, null)) {
    if ('copy' in s) copyAll(s.copy, tree);
    else if (['captures', 'mix'].includes(s.cmd[1])) await need(...s.cmd);
  }

  const video = VIDEO_ARG ?? defaultVideo(FILM);
  if (NO_VIDEO) return { sound: snd, video: null };
  if (!existsSync(video)) { console.log(`no ${rel(video)}: packing without a delivered MP4 to compare with (--video <mp4> names one elsewhere)`); return { sound: snd, video: null }; }
  console.log(`checking ${rel(video)} against it ...`);
  const v = await run(['bun', 'scripts/verify.ts', '--film', FILM, '--file', video, '--json', ...quiet(snd)], tree);
  let said: string[] | null = null;
  try { said = faults(JSON.parse(v.out)); } catch { /* it did not get that far */ }
  if (v.code !== 0 || !said || said.length) refuse(`${rel(video)} is not the film at this commit, or could not be checked:\n${said?.length ? list(said) : tail(v, 5)}\nExport again (just export ${FILM}), or pack without it: just pack ${FILM} --no-video`);
  const { sha256: hash, bytes } = JSON.parse(readFileSync(path.join(out, 'verify', 'verify.json'), 'utf8'));
  return { sound: snd, video: { file: path.basename(video), bytes, sha256: hash } };
}

async function toolVersions(): Promise<Record<string, string>> {
  const first = async (...cmd: string[]) => { try { return (await must(cmd)).split('\n')[0]; } catch { return 'not found'; } };
  return { platform: PLATFORM_ID, bun: Bun.version, just: await first('just', '--version'), git: await first('git', '--version'), ffmpeg: (await first('ffmpeg', '-version')).replace(/ Copyright.*/, ''), uv: await first('uv', '--version'), 'chrome-for-testing': pinnedChrome() ? CHROME_VERSION : 'not installed' };
}

// ---------- making the film again ----------

/** One step after cloning, run in the clone: a command, or files copied to where the tools look for them. */
type Step = { what: string; cmd: string[] } | { what: string; copy: { from: string; to: string }[] };
const copyAll = (files: { from: string; to: string }[], repo: string) => {
  for (const c of files) { mkdirSync(path.dirname(path.join(repo, c.to)), { recursive: true }); copyFileSync(c.from, path.join(repo, c.to)); }
};
const quiet = (s: Sound) => (s.kind === 'silent' ? ['--noaudio'] : []);
/** `pack` is the unpacked package, as seen from the clone. */
function restoreSteps(m: Pick<Manifest, 'film' | 'sources' | 'sound'>, pack: string, video: string | null): Step[] {
  const f = m.film, out = `out/${f}`, mix = m.sound.mixed !== false;
  const steps: Step[] = [{ what: '安装依赖和固定版本的浏览器', cmd: ['just', 'setup'] }];
  if (m.sources.length) steps.push(
    { what: '放回录屏源视频', copy: m.sources.map((s) => ({ from: `${pack}/sources/${s}`, to: `${out}/sources/${s}` })) },
    { what: '从源视频重建素材帧', cmd: ['just', 'captures', f] });
  if (m.sound.kind === 'score') steps.push({ what: '合成配乐', cmd: ['just', 'music', f] });
  if (m.sound.kind === 'score' && mix) steps.push({ what: '最终混音', cmd: ['just', 'mix', f] });
  if (m.sound.kind === 'file') {
    const to = mix ? `${out}/pack-${m.sound.path}` : `${out}/music.wav`;
    steps.push({ what: `放回配乐文件（原名 ${m.sound.original}）`, copy: [{ from: `${pack}/${m.sound.path}`, to }] });
    if (mix) steps.push({ what: '最终混音', cmd: ['just', 'mix', f, '--music', to] });
  }
  if (m.sound.kind === 'none') steps.push({ what: '最终混音（没有配乐）', cmd: ['just', 'mix', f, '--music', 'none'] });
  steps.push({ what: '导出成片', cmd: ['just', 'export', f, '4', '18', ...quiet(m.sound)] }, { what: '检查新导出的成片', cmd: ['just', 'verify', f, ...quiet(m.sound)] });
  if (video) steps.push(
    { what: '放入原来交付的 MP4', copy: [{ from: video, to: `${out}/delivered.mp4` }] },
    { what: '用恢复出来的片子核对原来的 MP4', cmd: ['just', 'verify', f, '--file', `${out}/delivered.mp4`, ...quiet(m.sound)] });
  return steps;
}

function restoreDoc(m: Manifest, name: string): string {
  const q = (s: string) => (/^[\w./:@=-]+$/.test(s) ? s : `'${s.replaceAll("'", "'\\''")}'`);
  const body = restoreSteps(m, `../${name}`, m.video ? `<原来的 ${m.video.file}>` : null).map((s, i) => `# ${i + 1}. ${s.what}\n${'cmd' in s ? s.cmd.map(q).join(' ')
    : [...new Set(s.copy.map((c) => path.posix.dirname(c.to)))].map((d) => `mkdir -p ${q(d)}\n`).join('') + s.copy.map((c) => `cp ${q(c.from)} ${q(c.to)}`).join('\n')}`).join('\n\n');
  return `# 恢复 ${m.film}

这个包是片子 \`${m.film}\` 在提交 \`${m.commit}\` 的完整源码（${m.created.slice(0, 10)} 打包），由 \`just pack ${m.film}\` 生成。
各文件的 sha256、打包时这台机器的工具版本和交付 MP4 的 sha256 在 \`manifest.json\`。

需要先装好 git、just、bun、uv、ffmpeg（macOS 可以用仓库里的 \`Brewfile\`：\`brew bundle --no-upgrade\`），并且能联网：
浏览器、依赖包按固定版本重新下载，不在包里。命令按 macOS / Linux 的 shell 写；Windows 上没有试过，可以在 Git Bash 里运行。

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
${m.video ? '' : '\n打包时没有登记交付的 MP4。手上有的话，放到 `out/' + m.film + '/delivered.mp4`，再运行 `just verify ' + [m.film, '--file', `out/${m.film}/delivered.mp4`, ...quiet(m.sound)].join(' ') + '`。\n'}
接着改片子：仓库的规则在 \`AGENTS.md\`，做片流程在 \`.claude/skills/make-film/SKILL.md\`。
`;
}

// ---------- the package ----------

function walk(dir: string, at = ''): string[] {
  return readdirSync(path.join(dir, at), { withFileTypes: true }).flatMap((e) => {
    const p = at ? `${at}/${e.name}` : e.name;
    if (!e.isDirectory() && !e.isFile()) refuse(`${p} is neither a file nor a directory`);
    return e.isDirectory() ? walk(dir, p) : [p];
  }).sort();
}
const entries = async (dir: string, files: string[]): Promise<Entry[]> => {
  const out: Entry[] = [];
  for (const f of files) out.push({ path: f, bytes: statSync(path.join(dir, f)).size, sha256: await sha256(path.join(dir, f)) });
  return out;
};

/** Unpack `tar` into `work` and check it; returns the manifest, the unpacked directory and a clone of its bundle. */
async function checkPackage(tar: string, work: string): Promise<{ m: Manifest; dir: string; repo: string }> {
  const bad = (m: string): never => refuse(`${path.basename(tar)} is not a usable package: ${m}`);
  const into = path.join(work, 'unpacked'), repo = path.join(work, 'repo');
  mkdirSync(into);
  const x = await run(['tar', '-xf', tar], into);
  if (x.code !== 0) bad(`tar cannot unpack it: ${tail(x, 2)}`);
  const top = readdirSync(into), name = top[0], dir = path.join(into, name ?? '');
  if (top.length !== 1 || !existsSync(path.join(dir, 'manifest.json'))) bad('it does not hold one directory with a manifest.json');
  let m: Manifest;
  try { m = JSON.parse(readFileSync(path.join(dir, 'manifest.json'), 'utf8')); } catch { return bad('its manifest.json is not JSON'); }
  if (m.format !== FORMAT) bad(`package format ${m.format}, this tool reads ${FORMAT}`);
  // nothing holds a hash of the manifest itself, so a damaged name in it must not read as an absent field
  const keys = (o: object) => Object.keys(o).sort().join(), v = m.video;
  if (keys(m) !== 'branch,commit,created,files,film,format,sound,sources,tools,video' || !FILM_ID.test(m.film) || !/^[0-9a-f]{40,64}$/.test(m.commit) || !Array.isArray(m.files) || !Array.isArray(m.sources)
    || !(m.branch === null || typeof m.branch === 'string') || !(v === null || (keys(v) === 'bytes,file,sha256' && v.file === path.basename(v.file) && /^[0-9a-f]{64}$/.test(v.sha256)))
    || !['kind', 'kind,mixed', 'kind,original,path', 'kind,mixed,original,path'].includes(keys(m.sound)) || !['score', 'file', 'none', 'silent'].includes(m.sound.kind) || (m.sound.kind === 'file') !== ('path' in m.sound) || ('mixed' in m.sound && m.sound.mixed !== false)) bad('its manifest.json is damaged or not complete');
  if (FILM && m.film !== FILM) bad(`it is the film "${m.film}", not "${FILM}"`);
  const have = await entries(dir, walk(dir).filter((f) => f !== 'manifest.json')), want = new Map(m.files.map((f) => [f.path, f]));
  const wrong = [...have.filter((h) => want.get(h.path)?.sha256 !== h.sha256).map((h) => `${h.path}: ${want.has(h.path) ? 'changed' : 'not in the manifest'}`),
    ...m.files.filter((f) => !have.some((h) => h.path === f.path)).map((f) => `${f.path}: missing`)];
  if (wrong.length) bad(`\n${list(wrong)}`);
  if (!want.has('repo.bundle')) bad('it has no repo.bundle');
  try { await clone(path.join(dir, 'repo.bundle'), repo, m.commit, m.branch); } catch (e) { bad(e instanceof Error ? e.message : String(e)); }
  const at = await must(['git', 'rev-parse', 'HEAD'], repo);
  if (at !== m.commit) bad(`its repository is at ${at}, the manifest says ${m.commit}`);
  if (!existsSync(path.join(repo, 'films', m.film, 'main.ts'))) bad(`its repository has no films/${m.film}/main.ts`);
  // exactly what this film needs: its own capture manifests, read from the clone, say which videos
  const caps = path.join(repo, 'films', m.film, 'captures'), needs = new Map<string, string | null>([['repo.bundle', null], ['RESTORE.md', null]]);
  for (const n of existsSync(caps) ? readdirSync(caps).filter((f) => f.endsWith('.json')) : []) {
    const { source } = JSON.parse(readFileSync(path.join(caps, n), 'utf8')) as { source: { file: string; sha256: string } };
    needs.set(`sources/${source.file}`, source.sha256);
  }
  if (m.sound.kind === 'file') needs.set(m.sound.path, null);
  const got = new Map(have.map((h) => [h.path, h.sha256]));
  const lacks = [...needs].filter(([f, h]) => !got.has(f) || (h !== null && got.get(f) !== h)).map(([f]) => `${f}: the film needs it, and it is ${got.has(f) ? 'another file' : 'not there'}`);
  const listed = new Set(m.sources.map((f) => `sources/${f}`));
  lacks.push(...[...needs.keys()].filter((f) => f.startsWith('sources/') && !listed.has(f)).map((f) => `${f}: not in the manifest's list of sources`));
  lacks.push(...[...have.map((h) => h.path), ...listed].filter((f) => !needs.has(f)).map((f) => `${f}: not a file of this film's package`));
  if (lacks.length) bad(`\n${list(lacks)}`);
  return { m, dir, repo };
}

/** Make the package in `stage` (next to where it goes); `work` is for the clones. */
async function makePackage(stage: string, work: string): Promise<{ made: string; tar: string }> {
  if ((await must(['git', 'rev-parse', '--is-shallow-repository'])) === 'true') refuse('this is a shallow clone: its history cannot be bundled. Run git fetch --unshallow first.');
  const commit = await must(['git', 'rev-parse', 'HEAD']);
  const ref = (await run(['git', 'symbolic-ref', '-q', 'HEAD'])).out.trim(), branch = ref.replace(/^refs\/heads\//, '') || null;
  await requireCommitted();
  const sources = await captureSources(), found = await sound();

  const name = `${FILM}-${commit.slice(0, 7)}`, dir = path.join(stage, name);
  mkdirSync(dir);
  await must(['git', 'bundle', 'create', path.join(dir, 'repo.bundle'), 'HEAD', ...(ref ? [ref] : [])]);
  /** Copy a file into the package; what arrived must still be what was checked. */
  const put = async (from: string, to: string, hash: string) => {
    mkdirSync(path.dirname(path.join(dir, to)), { recursive: true });
    copyFileSync(from, path.join(dir, to));
    if ((await sha256(path.join(dir, to))) !== hash) refuse(`${rel(from)} changed while packing: run just pack again`);
  };
  for (const s of sources) await put(s.file, `sources/${path.basename(s.file)}`, s.sha256);
  const names = sources.map((s) => path.basename(s.file));
  const { sound: snd, video } = await openFilm(dir, path.join(work, 'tree'), { film: FILM, commit, branch, sources: names }, found, put);
  rmSync(path.join(work, 'tree'), { recursive: true, force: true });
  // the checks above took a while: the package must be of the state they saw
  await requireCommitted();
  if ((await must(['git', 'rev-parse', 'HEAD'])) !== commit) refuse('a commit was made while packing: run just pack again');

  const m: Manifest = { format: FORMAT, film: FILM, commit, branch, created: new Date().toISOString(), sound: snd, sources: names, video, tools: await toolVersions(), files: [] };
  writeFileSync(path.join(dir, 'RESTORE.md'), restoreDoc(m, name));
  m.files = await entries(dir, walk(dir));
  writeFileSync(path.join(dir, 'manifest.json'), JSON.stringify(m, null, 1) + '\n');
  const made = path.join(stage, `${name}.tar`);
  await must(['tar', '-cf', path.basename(made), name], stage);
  rmSync(dir, { recursive: true, force: true });
  console.log(`${m.files.length + 1} files, commit ${commit.slice(0, 7)}${branch ? ` (${branch})` : ''}: full history${sources.length ? `, ${sources.length} source video(s)` : ''}${snd.kind === 'file' ? `, music ${snd.original}` : ''}${video ? `, goes with ${video.file} (sha256 ${video.sha256})` : ''}`);
  return { made, tar: path.join(outDir(FILM), 'pack', `${name}.tar`) };
}

/** The MP4 to compare with: --video, else the one the package names, next to it or in out/<film>/. */
async function delivered(m: Manifest, tar: string): Promise<string | null> {
  if (NO_VIDEO) return null;
  const named = m.video, tried = VIDEO_ARG ? [VIDEO_ARG] : named ? [path.join(path.dirname(tar), named.file), defaultVideo(m.film)] : [];
  for (const f of tried) if (existsSync(f) && (!named || (await sha256(f)) === named.sha256)) return f;
  if (named) refuse(`the package goes with ${named.file} (sha256 ${named.sha256}), and that is not ${tried.map(rel).join(' or ')}: name it with --video <mp4>, or only make the film again with --no-video`);
  return null;
}

/** What one verify.json says, for the record. */
function measured(file: string) {
  const v = JSON.parse(readFileSync(file, 'utf8')), said = faults(v.diagnostics);
  if (said.length) refuse(`the package does not make the film:\n${list(said)}`);
  const snr: number | null = v.audio?.worstWindow?.snr ?? null;
  return { sha256: v.sha256 as string, scenes: v.picture.length as number, largestBlockDifference: Math.max(...v.picture.map((p: { difference: number }) => p.difference)),
    worstAudioWindowDb: snr === null ? null : Math.round(snr * 10) / 10, audioReference: (v.audio?.reference ?? null) as string | null, limits: v.limits };
}

/** Make the film again from the unpacked package alone, and compare it with the delivered MP4; returns the record and the log. */
async function prove(p: { m: Manifest; dir: string; repo: string }, tar: string, work: string, log: string): Promise<object> {
  const { m, dir, repo } = p, video = await delivered(m, tar), took: Record<string, number> = {};
  console.log(`proving in ${work}`);
  const linked = REUSE ? shareCaches(repo) : [], env: Record<string, string> = REUSE ? {} : { BUN_INSTALL_CACHE_DIR: path.join(work, 'bun-cache') };
  const results: ReturnType<typeof measured>[] = [];
  for (const s of restoreSteps(m, dir, video)) {
    if ('copy' in s) { copyAll(s.copy, repo); continue; }
    const t0 = performance.now(), what = s.cmd.join(' ');
    const r = await run(s.cmd, repo, env);
    took[what] = Math.round((performance.now() - t0) / 100) / 10;
    appendFileSync(log, `$ ${what}\n${r.out}${r.err}\n`);
    if (r.code !== 0) {
      keep = true;
      refuse(`the package does not make the film: ${what} failed (${r.code}) in ${repo} (kept, with ${path.basename(log)} next to it):\n${tail(r, 12)}`);
    }
    if (s.cmd[1] === 'setup' && (await run(['git', 'diff', '--quiet', '--', 'bun.lock', 'audio/uv.lock'], repo)).code !== 0) refuse('just setup changed the lock files: the packages are not the versions the commit pins');
    if (s.cmd[1] === 'verify') results.push(measured(path.join(repo, 'out', m.film, 'verify', 'verify.json')));
    console.log(`  ok ${what}  ${took[what]} s`);
  }
  const [restored, original = null] = results, shown = original ?? restored;
  if (original && m.video && original.sha256 !== m.video.sha256) refuse(`${rel(video!)} changed while it was being compared`);
  console.log(`proved: ${original ? 'the delivered MP4 is the film this package makes' : 'the package makes the film (not compared with a delivered MP4)'}; ${shown.scenes} scenes, largest block difference ${shown.largestBlockDifference} (limit ${shown.limits.picture})${shown.worstAudioWindowDb === null ? '' : `, worst audio window ${shown.worstAudioWindowDb} dB (limit ${shown.limits.snr})`}`);
  return {
    film: m.film, commit: m.commit, proved: new Date().toISOString(), comparedWithDelivered: original !== null,
    compared: `each scene's middle frame${shown.audioReference ? ', and the sound in 2 s windows (mono, 8 kHz),' : ' (the film has no sound)'} against the restored build${shown.audioReference ? ' and its sound' : ''}`,
    delivered: original, restored, notDownloadedAgain: ['git, just, bun, uv, ffmpeg', "uv's Python interpreter, if it was installed", ...linked, ...(REUSE ? ["bun's package cache"] : [])],
    tools: await toolVersions(), seconds: took,
  };
}

/** Directories of this run, removed at the end; the scratch one is kept when a step of the proof failed, to look at. */
let stage: string | null = null, scratch: string | null = null, keep = false;
const clean = () => { for (const d of [stage, keep ? null : scratch]) if (d) rmSync(d, { recursive: true, force: true }); };
/**
 * Interrupted: end what is running, then remove the directories. The export closes its browsers itself, but one that is
 * just starting only once it answers (at most 30 s); a second interrupt does not wait.
 */
let hurry = false;
async function stop(): Promise<void> {
  if (stopping) { hurry = true; return; }
  stopping = true;
  for (const pid of children) {
    const group = (sig: NodeJS.Signals | 0) => { try { process.kill(-pid, sig); return true; } catch { return false; } };
    if (POSIX) { group('SIGTERM'); for (const t0 = performance.now(); !hurry && group(0) && performance.now() - t0 < 35_000;) await Bun.sleep(100); group('SIGKILL'); } else await killTree(pid);
  }
  clean();
  process.exit(130);
}
for (const s of ['SIGINT', 'SIGTERM'] as const) process.on(s, () => void stop());

let code = 0;
try {
  // outside the repository, so that nothing is found in a parent directory (node_modules, tsconfig.json, .git)
  const tmp = realpathSync(tmpdir());
  if (!path.relative(realpathSync(ROOT), tmp).startsWith('..') && !path.isAbsolute(path.relative(realpathSync(ROOT), tmp))) refuse(`the temporary directory ${tmp} is inside this repository: set TMPDIR to another one`);
  scratch = mkdtempSync(path.join(tmp, 'film-pack-'));
  let made: string, tar: string;
  if (FROM) made = tar = FROM;
  else {
    mkdirSync(path.join(outDir(FILM), 'pack'), { recursive: true });
    stage = mkdtempSync(path.join(outDir(FILM), 'pack', '.work-'));
    ({ made, tar } = await makePackage(stage, scratch));
  }
  const hash = await sha256(made), p = await checkPackage(made, scratch), log = path.join(scratch, 'prove.log'), base = tar.replace(/\.tar$/, '');
  if (FROM) console.log(`${path.basename(tar)}: the package is whole`);
  const record = PROVE ? await prove(p, tar, scratch, log) : null;
  if ((await sha256(made)) !== hash) refuse(`${path.basename(tar)} changed while it was being checked`);
  if (!FROM) {
    renameSync(made, tar);
    for (const f of [`${base}.prove.json`, `${base}.prove.log`]) rmSync(f, { force: true }); // of the package it replaced
  }
  if (record) {
    copyFileSync(log, `${base}.prove.log`);
    writeFileSync(`${base}.prove.json`, JSON.stringify({ package: path.basename(tar), sha256: hash, ...record }, null, 1) + '\n');
    console.log(`-> ${rel(`${base}.prove.json`)}`);
  }
  console.log(`${tar}\n${mb(statSync(tar).size)}, sha256 ${hash}`);
} catch (e) {
  console.error(e instanceof Refused ? e.message : e instanceof Error ? `pack failed: ${e.message}` : String(e));
  code = 1;
} finally { clean(); }
process.exit(code);
