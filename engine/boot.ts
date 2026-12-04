/**
 * Page entry shared by all films. Normal load: a player (fonts -> start card -> audio-clocked playback with a scrub bar).
 * ?export=1: no UI; export hooks for scripts/export.ts and the other tools:
 *   __ready()          fonts loaded (throws if a font failed to load)
 *   __fonts()          the film's font manifest (for scripts/validate.ts)
 *   __frame(t, fps)    render time t with motion blur, return a JPEG data URL
 *   __duration         film length in seconds
 *   __film             the film's id
 *   __style            the active style's id (?style=<id>, else the film's first style)
 *   __styles           ids of all the film's styles, the default first
 *   __timeline()       the resolved timeline (frames and seconds per scene), written to timeline.json
 *   __layout(t)        text boxes of the frame at t (for scripts/validate.ts)
 *   __contrast(t)      measured contrast of every text box (alpha >= 0.5) of the frame at t as exported (for scripts/validate.ts)
 *   __gpu()            WebGL renderer string
 *   __frameSize()      the frame in canvas units (the film's size), the render scale and the canvas's pixel size
 *   __covers()         the names of the film's covers (engine/cover.ts)
 *   __cover(name)      render that cover at its own size (the page's frame size changes: one cover per page load) and
 *                      return it as a PNG data URL with its text boxes
 *   __cues()           the sound-effect cue sheet (the film's score reads it as cues.json)
 *   __scenes()         name, kind, start/end, fade lengths and caption times (film seconds) of every scene
 *   __narration()      where each narration line plays (film seconds), for the final mix, and the lines no scene placed
 *   __notes()          notes recorded while the film registered (e.g. a recorded click an edit cuts), for validate
 *   __prefetch(ts)     start loading the media of the given times (export look-ahead)
 *   __perf(on?)        stage timings of __frame (engine/perf.ts), for scripts/profile-export.ts
 * A film's main.ts imports its film.ts and scenes, then calls boot().
 */
import { cv, recordText, setCoverage, type TextBox } from './draw';
import { contrastAt, type ContrastBox } from './inspect';
import { coverFrame, frame, needsAt, prepare, SUBS } from './frame';
import { prefetch, setStrict } from './media';
import { allNotes, type Note } from './notes';
import { lap, perfOn, perfReport } from './perf';
import { narrationReport, type LinePlacement } from './narration';
import { gpuName } from './gl';
import { SC, sceneAt } from './scene';
import { style, styleIds } from './style';
import { clamp, fmtTime, H, SCALE, setFrameSize, setScale, W } from './util';
import { coverNames, getCover } from './cover';
import { restyle } from './style';
import { film, FPS, FRAMES, TOTAL } from './film';
import { assertPlanScenes } from './plan';
import { startPlace, type Place } from './dev-place';

declare global {
  interface Window {
    __ready: () => boolean;
    __frame: (t: number, fps?: number, samples?: number) => Promise<string>;
    __perf: (on?: boolean) => Record<string, number>;
    __frameTo: (url: string, t: number, fps?: number, samples?: number) => Promise<void>;
    __drain: () => Promise<void>;
    __prefetch: (ts: number[]) => void;
    __notes: () => Note[];
    __narration: () => { placements: LinePlacement[]; unplaced: string[] };
    __duration: number;
    __film: string;
    __style: string;
    __styles: string[];
    __timeline: () => { film: string; style: string; fps: number; bpm: number; frames: number; duration: number; scenes: { name: string; kind: string; f0: number; f1: number; start: number; end: number }[]; captions: { a: number; b: number; zh: string; en: string }[] };
    __gpu: () => string;
    __frameSize: () => { width: number; height: number; scale: number; pixels: [number, number] };
    __covers: () => string[];
    __cover: (name: string) => { png: string; boxes: TextBox[]; size: [number, number] };
    /** The film's punctuation rule ('display', or '' when it draws text as written). */
    __punctuation: () => string;
    __cues: () => { t: number; name: string; [k: string]: number | string }[];
    __scenes: () => { name: string; kind: string; start: number; end: number; fadeIn: number; fadeOut: number; subs: [number, number][]; chapter?: number; ch?: [string, string] }[];
    __layout: (t: number, fps?: number) => Promise<TextBox[]>;
    __contrast: (t: number, fps?: number) => Promise<ContrastBox[]>;
    __fonts: () => FontManifest;
  }
}

/** One bundled font face: films/<film>/fonts/<style>/manifest.json, written by scripts/fonts.ts. */
export interface FontEntry { family: string; style: string; weight: string; file: string }
export interface FontManifest { film: string; style: string; charset: string; fonts: (FontEntry & { missing: string })[] }

export interface BootOptions {
  /** The page title and the player's start card: name, tagline (one line under it), browser tab title (default: "name · tagline"). */
  title: { name: string; tagline?: string; page?: string };
  /** The film's font manifests, one per style, and the bundled URL of each file, keyed "<style>/<file>" (from import.meta.glob). */
  fonts: FontManifest[];
  fontUrls: Record<string, string>;
  /** Start-card text once fonts are ready. */
  readyText?: string;
}

export function boot(o: BootOptions): void {
  assertPlanScenes(styleIds());
  const EXPORT = /[?&]export=1/.test(location.search);
  document.title = o.title.page ?? (o.title.tagline ? `${o.title.name} · ${o.title.tagline}` : o.title.name);
  const h1 = document.getElementById('title'), tag = document.getElementById('tagline');
  if (h1) h1.textContent = o.title.name;
  if (tag) tag.textContent = o.title.tagline ?? '';
  const params = new URLSearchParams(location.search);

  // The canvas: the film's frame (W x H units) times the render scale. ?res=<pixels on the short side> (export --res)
  // sets the scale; the pixel size must come out whole and even (H.264 4:2:0).
  const res = params.get('res');
  if (res !== null) {
    const s = +res / Math.min(W, H);
    const pw = W * s, ph = H * s;
    if (!(Number.isFinite(s) && s >= 0.25 && s <= 4 && Number.isInteger(pw) && Number.isInteger(ph) && pw % 2 === 0 && ph % 2 === 0))
      throw new Error(`?res=${res}: a ${W}x${H} frame at that short side would be ${+pw.toFixed(2)}x${+ph.toFixed(2)} pixels: it must be whole and even, at scale 0.25-4 (e.g. 720, 1080, 1440, 2160 for 16:9)`);
    setScale(s);
  }
  const pw = Math.round(W * SCALE), ph = Math.round(H * SCALE);
  if (cv.width !== pw) cv.width = pw;
  if (cv.height !== ph) cv.height = ph;
  // the player fits the frame's aspect into the window (the page shell's CSS assumes 16:9)
  cv.style.width = `min(100vw, ${(100 * W) / H}vh)`;
  cv.style.height = `min(100vh, ${(100 * H) / W}vw)`;
  cv.style.maxWidth = cv.style.maxHeight = 'none';

  // Fonts: only the active style's bundled subsets for this film, loaded explicitly. A missing bundle or a face that
  // fails to load is an error: __ready() throws, so the tools stop instead of rendering with a system fallback.
  let fontsReady = false;
  let onReady = (): void => {};
  let fontError: string | null = null;
  const sid = style().id;
  const manifest = o.fonts.find((m) => m.style === sid && m.film === film().id);
  // with no bundle, nothing loads and the .then below reports it
  const fonts: FontManifest = manifest ?? { film: film().id, style: sid, charset: '', fonts: [] };
  setCoverage(fonts);
  Promise.all(fonts.fonts.map(async (f) => {
    const url = o.fontUrls[`${sid}/${f.file}`];
    if (!url) throw new Error(`font file ${f.file} is in the manifest but not bundled`);
    const face = new FontFace(f.family, `url(${url}) format('woff2')`, { style: f.style, weight: f.weight });
    document.fonts.add(await face.load());
  }))
    .then(() => {
      if (!manifest) throw new Error(`no bundled fonts for film "${film().id}" in style "${sid}" (run: bun scripts/fonts.ts --style ${sid})`);
      // the first frame's media too, so the page is ready to draw it
      return prepare(0);
    })
    .then(() => {
      fontsReady = true;
      const l = document.getElementById('load');
      if (l) l.textContent = o.readyText ?? '字体已就绪 · 建议全屏观看（F）';
      frame(0);
      onReady();
    })
    .catch((e) => {
      fontError = `page not ready: ${e instanceof Error ? e.message : String(e)}`;
      console.error(fontError);
      const l = document.getElementById('load');
      if (l) l.textContent = fontError;
    });

  window.__ready = () => {
    if (fontError) throw new Error(fontError);
    return fontsReady;
  };
  window.__fonts = () => fonts;
  // every hook that renders first loads the media the frame needs (engine/media.ts), then draws synchronously
  window.__frame = async (t, fps = 30, samples = 3) => {
    let t0 = performance.now();
    await prepare(t);
    t0 = lap('prepare (media)', t0);
    frame(t, fps, samples);
    t0 = performance.now();
    const url = cv.toDataURL('image/jpeg', 0.95);
    lap('JPEG encode (toDataURL)', t0);
    return url;
  };
  window.__perf = (v?: boolean) => { if (v !== undefined) perfOn(v); return perfReport(); };
  // __frameTo: render, then JPEG-encode a snapshot off the main thread (toBlob) and POST it to `url`, without waiting:
  // the next frame draws while this one encodes and uploads. At most two in flight; __drain waits for them (and throws
  // the first upload error).
  const inflight = new Set<Promise<void>>();
  window.__frameTo = async (url, t, fps = 30, samples = 3) => {
    while (inflight.size >= 2) await Promise.race(inflight);
    let t0 = performance.now();
    await prepare(t);
    t0 = lap('prepare (media)', t0);
    frame(t, fps, samples);
    t0 = performance.now();
    const p = new Promise<Blob>((res, rej) => cv.toBlob((b) => (b ? res(b) : rej(new Error('toBlob gave no image'))), 'image/jpeg', 0.95))
      .then((b) => fetch(url, { method: 'POST', body: b }))
      .then((r) => { if (!r.ok) throw new Error(`frame upload: ${r.status}`); });
    lap('snapshot (toBlob call)', t0);
    inflight.add(p);
    p.then(() => inflight.delete(p), () => {});
  };
  window.__drain = async () => { await Promise.all(inflight); };
  /** Start loading the media of frames a worker will render next (look-ahead; never waits). */
  window.__prefetch = (ts) => { for (const t of ts) prefetch(needsAt(t)); };
  window.__duration = TOTAL;
  window.__film = film().id;
  window.__style = sid;
  window.__styles = styleIds();
  window.__timeline = () => ({
    film: film().id, style: sid, fps: FPS, bpm: film().bpm, frames: FRAMES, duration: TOTAL,
    scenes: SC.map((s) => ({ name: s.name, kind: s.kind, f0: s.f0, f1: s.f1, start: s.t0, end: s.t0 + s.d })),
    captions: SUBS().map((c) => ({ a: c.a, b: c.b, zh: c.zh, en: c.en })),
  });
  // text boxes of the frame at t (no motion blur), for scripts/validate.ts
  // the same motion-blur sub-frames as __frame (the export)
  window.__contrast = async (t, fps = 30) => { await prepare(t); return contrastAt(t, fps, 3); };
  window.__layout = async (t, fps = 30) => {
    await prepare(t);
    recordText(true);
    frame(t, fps, 1);
    return recordText(false);
  };
  window.__gpu = gpuName;
  window.__frameSize = () => ({ width: W, height: H, scale: SCALE, pixels: [cv.width, cv.height] });
  window.__covers = coverNames;
  window.__cover = (name) => {
    const c = getCover(name);
    setFrameSize(c.size[0], c.size[1]);
    setScale(1);
    restyle();
    cv.width = c.size[0];
    cv.height = c.size[1];
    recordText(true);
    coverFrame(c);
    const boxes = recordText(false);
    return { png: cv.toDataURL('image/png'), boxes, size: c.size };
  };
  window.__punctuation = () => film().punctuation ?? '';
  window.__notes = allNotes;
  window.__narration = narrationReport;
  window.__cues = () =>
    SC.flatMap((s) => (s.sfx ?? []).map(([t, name, o]) => ({ t: +(s.t0 + t).toFixed(4), name, ...(o ?? {}) }))).sort((a, b) => a.t - b.t);
  window.__scenes = () => SC.map((s) => ({
    name: s.name, kind: s.kind, start: +s.t0.toFixed(3), end: +(s.t0 + s.d).toFixed(3),
    fadeIn: s.fi ?? style().motion.fadeIn, fadeOut: s.fo ?? style().motion.fadeOut,
    subs: s.subs.map(([a, b]) => [+(s.t0 + a).toFixed(3), +(s.t0 + b).toFixed(3)] as [number, number]),
    ...(s.chapter ? { chapter: s.chapter, ch: s.ch } : {}),
  }));

  const au = document.getElementById('au') as HTMLAudioElement;

  // export and the check tools: a frame must never be drawn with media missing
  setStrict(EXPORT);
  if (EXPORT) {
    document.body.classList.add('export');
  } else {
    au.src = 'music.mp3';
    let playing = false;
    let clock0 = 0;
    let useAudio = true;
    let hideT = 0;
    const ui = document.getElementById('ui')!;
    const pp = document.getElementById('pp')!;
    const fill = document.getElementById('fill') as HTMLElement;
    const tm = document.getElementById('tm')!;
    const info = document.getElementById('info')!;
    document.getElementById('dur')!.textContent = fmtTime(TOTAL);
    const now = () => (useAudio ? au.currentTime : (performance.now() - clock0) / 1000);
    // a paused seek draws at once (with stand-in frames if media is still loading), then again once its media is in;
    // a later seek makes the earlier one's redraw stale
    let seekSeq = 0;
    // just dev: the scene played over and over (key L, ?loop=1); a seek out of it moves the loop to the scene it lands in
    let loopScene: ReturnType<typeof sceneAt> | null = null;
    const setT = (t: number) => {
      au.currentTime = clamp(t, 0, TOTAL - 0.01);
      if (loopScene && (au.currentTime < loopScene.t0 || au.currentTime >= loopScene.t0 + loopScene.d)) loopScene = sceneAt(au.currentTime);
      if (!useAudio) clock0 = performance.now() - au.currentTime * 1000;
      if (playing) return;
      const T = au.currentTime, seq = ++seekSeq;
      draw(T);
      prepare(T).then(() => { if (seq === seekSeq && !playing) draw(T); }, () => {});
    };
    // nothing is drawn before the bundled fonts are in: no frame may use a system font
    const draw = (T: number) => {
      if (!fontsReady) return;
      // the preview never waits: start loading the next second of media; a missing frame shows the nearest loaded one
      for (let k = 0; k < 30; k += 3) prefetch(needsAt(T + k / 30));
      frame(T);
      fill.style.width = `${(T / TOTAL) * 100}%`;
      tm.textContent = fmtTime(T);
      const sc = sceneAt(T);
      info.textContent = `${T.toFixed(2)}s  [${sc.name} +${(T - sc.t0).toFixed(2)}s]${loopScene ? '  loop' : ''}`;
    };
    function loop() {
      const T = now();
      draw(T);
      if (loopScene && T >= loopScene.t0 + loopScene.d - 0.05) setT(loopScene.t0);
      else if (T >= TOTAL - 0.05) {
        playing = false;
        pp.textContent = '▶';
      }
      if (playing) requestAnimationFrame(loop);
    }
    function play() {
      if (!fontsReady) return;
      playing = true;
      pp.textContent = '❚❚';
      au.play().catch(() => {
        useAudio = false;
        clock0 = performance.now() - au.currentTime * 1000;
      });
      requestAnimationFrame(loop);
    }
    function pause() {
      if (!useAudio) au.currentTime = now(); // without audio the clock runs on: the pause is where it was
      playing = false;
      pp.textContent = '▶';
      au.pause();
    }
    function poke() {
      ui.classList.remove('hide');
      clearTimeout(hideT);
      hideT = window.setTimeout(() => ui.classList.add('hide'), 2200);
    }
    document.getElementById('go')!.onclick = () => {
      if (!fontsReady) return; // the start card stays (with the error, if fonts failed)
      document.getElementById('start')?.remove();
      const t0 = params.get('t');
      if (t0) setT(parseFloat(t0));
      if (au.currentTime >= TOTAL - 0.1) au.currentTime = 0;
      play();
      poke();
    };
    pp.onclick = () => (playing ? pause() : play());
    document.getElementById('bar')!.onclick = (e) => {
      const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
      setT(clamp((e.clientX - r.left) / r.width) * TOTAL);
    };
    document.getElementById('fs')!.onclick = () => (document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen());
    window.addEventListener('mousemove', poke);
    window.addEventListener('keydown', (e: KeyboardEvent) => {
      if (document.getElementById('start')) return;
      if (e.code === 'Space') {
        e.preventDefault();
        playing ? pause() : play();
      }
      if (e.code === 'KeyF') (document.getElementById('fs') as HTMLElement).click();
      if (e.code === 'ArrowRight' || e.code === 'ArrowLeft') setT(au.currentTime + (e.code === 'ArrowRight' ? 5 : -5) * (e.shiftKey ? 3 : 1));
      if (e.code === 'Period' || e.code === 'Comma') setT(au.currentTime + (e.code === 'Period' ? 1 : -1) / 30);
      if (e.code === 'BracketRight') {
        const s = SC.find((x) => x.t0 > au.currentTime + 0.01);
        if (s) setT(s.t0);
      }
      if (e.code === 'BracketLeft') {
        const prev = SC.filter((x) => x.t0 < au.currentTime - 0.3);
        if (prev.length) setT(prev[prev.length - 1].t0);
      }
      if (import.meta.env.DEV && e.code === 'KeyL') {
        loopScene = loopScene ? null : sceneAt(au.currentTime);
        if (!playing) draw(au.currentTime);
      }
      poke();
    });

    // just dev: no start card, and a reload (Vite reloads the page on every edit) comes back to the same place
    if (import.meta.env.DEV) {
      const key = `film-preview:${film().id}`;
      window.addEventListener('pagehide', () => {
        const T = playing ? now() : au.currentTime, sc = sceneAt(T);
        const place: Place = { search: location.search, scene: sc.name, lt: T - sc.t0, loop: !!loopScene, playing };
        try { sessionStorage.setItem(key, JSON.stringify(place)); } catch { /* the place is only a convenience */ }
      });
      onReady = () => {
        let saved: Place | null = null;
        try { saved = JSON.parse(sessionStorage.getItem(key) ?? 'null'); } catch { /* opens from the URL */ }
        const start = startPlace(SC, TOTAL, location.search, saved);
        if (start.error) {
          console.error(start.error);
          const l = document.getElementById('load');
          if (l) l.textContent = start.error;
          return; // the start card stays, with the message
        }
        document.getElementById('start')?.remove();
        setT(start.t);
        if (start.loop) loopScene = sceneAt(au.currentTime);
        if (start.playing) play();
        else draw(au.currentTime);
        poke();
      };
    }
  }
}
