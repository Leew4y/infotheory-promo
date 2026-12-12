# AGENTS.md

Instructions for coding agents (Claude Code, Codex) working in this repository. People: see README.md (Chinese).

## What this is

An engine for short explainer / demo films rendered in the browser (Canvas2D + WebGL2) and exported frame-exactly
with headless Chrome and ffmpeg. A person describes the film; the agent writes or changes scenes and styles, renders,
checks, and revises. The plan and its records: `docs/plan/reusable-engine.md`.

## Layout and boundaries

- Libraries (reusable): `engine/` (render core, drawing primitives, page hooks), `styles/<id>/` (style packages: the
  look), `fonts/catalog.json` (the font library), `audio/synth.py` (synthesizer), `templates/` (new film / new style).
- A film is `films/<id>/`: `film.ts` (grid and its styles), `main.ts`, `scenes/` (one scene per file, order in
  `scenes/index.ts`), optional `score.py` (music placed by scene and bar), its font subsets `fonts/<style>/`, its
  regress baselines `regress/<style>.<os-arch>.json`. Scenes and music belong to the film; only the look is shared.
  Around the code, all committed (the film's history is part of its deliverable; `films/math-lessons` is the example):
  - `brief.json` (schema `schemas/brief.schema.json`) and/or `brief.md`: product, audience, length, tone, what to show;
  - `research/`: sources and their excerpts, the fact table, the argument map, with versions kept (`facts.v2.md`);
  - `script/`: narration, captions and storyboard drafts, versioned (`narration.v3.md`);
  - `review/`: `NN-<topic>.md` review rounds and audits (with their sheets and frames), `workflow-notes.md`;
  - a plan film's `film-plan.json`; narration `narration.json` (hand-written films), `narration/<id>.flac` and
    `narration.lock.json`; `assets/` with `assets.json`;
  - screen captures: manifests `captures/<id>.json` and scenario scripts `capture/<name>.ts`; the videos stay
    outside the repository (see Rules).
  Research and brief may come first: `just new-film` adds the template to a `films/<id>/` that has no film code yet.
- Imports (enforced by `just check-imports`): films use `engine/index.ts` and `styles/<id>/index.ts` only; styles
  use `engine/` and themselves; nothing imports another film, another style, or a template.
- `films/infotheory` is the reference film. Do not change its content; style or engine changes that alter its pixels
  are behaviour changes: say so, show before/after frames to the person, and only then re-record its baselines.

## Commands

Every film command takes the film id first (default `infotheory`); outputs go to `out/<film>/`.

| Command | What |
|---|---|
| `just new-film <id> <style>` / `just new-style <id>` | start from a template; `films/<id>/` may already hold the brief, `research/`, `script/`, `review/` (no film code: no `film.ts`, `main.ts`, `scenes/`, `film-plan.json`): the template is added around them, nothing replaced |
| `just new-film <id> <style> --plan` | start a plan film (plate, narrated page, captioned page), then narrate and make fonts |
| `just new-film <id> <style> [--plan] --portrait` | the same with a 1080 × 1920 frame (phones): `size` in `film-plan.json` / `defineFilm` |
| `just plan-schema` / `just plan-check <film> [--json]` | generate the committed editor schemas; check the plan, modules, copy, references, assets and narration lock |
| `just scaffold <film>` | create missing plan scene modules and rewrite the ordered index; keep every existing module |
| `just render-scene <film> <scene-id> [--draft] [--style id] [--res px]` | silent scene MP4 in `out/<film>/render/`; one JSON summary on stdout |
| `just render-range <film> <from> <to> [--draft] [--style id]` | silent half-open range in film seconds, snapped to frames; filenames use the start/end frame numbers |
| `just test-plan` | plan workflow, real short exports and deliberate failures of the plan checks |
| `just fonts <film>` | font subsets for the film's text, per style (run after changing any text) |
| `just glyphs <film> [--style id]` | glyph proof for review: the film's character set in every font of each style, drawn from the committed subsets at 48 px with code points and the character in the system font beside it → `out/<film>/glyphs/<style>/NN-<face>.png` + `index.json` |
| `just glyph-check <font-id>[,<id>] (--text <chars> \| --film <film> [--style id]) [--ref id] [--json]` | the glyph check `just fonts` runs, on catalog CJK fonts without subsetting: vet a font before a style uses it; exit 1 on an error |
| `just validate <film> [--style id]` | schema, timeline, rendering, text inside the 5 % safe area, no overlapping text, WCAG AA contrast (as exported, glyph by glyph, on sampled frames), display punctuation (warning); `--json` gives the diagnostics list; `--no-captions` checks the picture as `--no-captions` exports it |
| `just sheet <film> [--style a,b]` | contact sheet of representative moments in every style: `out/<film>/sheet/sheet.jpg`, the same at the width a phone shows `phone.jpg` (look at it unscaled), + `sheet.json` |
| `just sheet-compare <film> <style>[,<style>] [--times t1,t2]` | the same sheet with styles the film does not use (its styles first) → `out/<film>/sheet-compare/`: for one build it writes their font bundles and adds them to `film.ts` / `film-plan.json`, then restores both byte for byte (also after Ctrl+C; a killed run is undone by the next one) |
| `just texts <film> [--style id]` | every displayed and spoken text for fact-checking → `out/<film>/texts.md` + `texts.json`: per scene with film times, plan title/copy/captions, narration lines (`text`, `read`, `en`, lines without a caption marked), then the literals of the film's code (in a hand-written film: its captions and labels) |
| `just shots <film> 5,20.5 [--style id]` | single frames |
| `just covers <film> [--only a,b]` | the film's covers (`cover({ name, size, kind, draw, overlay })` from the engine, in a module main.ts imports; each at its own size, e.g. 1080 × 1920 and 1920 × 1080) → `out/<film>/covers/<name>.png` + `.jpg`; text outside the image is an error, in the outer 5 % a warning |
| `just chapters <film>` | chapter timestamps for a video description (`MM:SS 中文 · English`, from scenes' `chapter` / `ch`; a hook before chapter 1 joins it at 00:00), checked against YouTube's rules (00:00 first, at least 3, each at least 10 s) → `out/<film>/chapters.txt` |
| `just dev <film>` | preview at http://127.0.0.1:5174: opens paused, a reload (every edit) returns to the same moment of the same scene; `?style=<id>`, `?scene=<name>`, `?t=<s>`, `?loop=1` (key L: loop the scene) |
| `just regress <film>` | pixel regression per style against this platform's baseline `regress/<style>.<os>-<arch>.json` (`--update` only after a person approved the change) |
| `just export <film> [workers crf] [--noaudio] [--style id] [--res <px>] [--maxrate <Mbit/s>] [--for x]` | the video; `--res` = pixels on the short side (1440, 2160; 720 for a small preview), rendered at that scale, not upscaled, named `<film>[-<style>]-<res>p.mp4`; `--for x` caps the bitrate at 20 Mbit/s and warns past 140 s / 512 MB; `--no-captions` renders the picture without captions (for a layout that sets them itself from `--timeline`'s `captions`), named `<film>[-<style>][-<res>p]-nocaptions.mp4` so the captioned export stays |
| `just check`, `just check-imports`, `just test-validate`, `just test-export <film>`, `just test-pack` | type check, boundaries, tests |
| `just verify <film> [--style id] [--res px] [--for x] [--no-captions] [--file path] [--noaudio] [--json]` | the exported MP4 itself: it decodes, frames and size, every scene's middle frame against the current build, encoded loudness and true peak, the audio against its mix → `out/<film>/verify/` (`verify.json` with the file's sha256, `sheet.jpg`, `phone.jpg`); `--no-captions` checks a `--no-captions` export against frames rendered without captions → `out/<film>/verify-nocaptions/` |
| `just pack <film> [--video <mp4>\|--no-video] [--prove]` | the film's source package, one file to back up → `out/<film>/pack/<film>-<commit>.tar`: the whole git history of the current commit (no remote needed), the captures' source videos, the music file unless `score.py` makes exactly that file, `manifest.json` (sha256 of everything and of the delivered MP4) and `RESTORE.md` (the commands). It opens the film from the commit and the packaged sources in a temporary clone (a score is run again there, so this can take a minute) and has `verify` compare the MP4 there; this checkout's `dist/` and frames are not used. Refuses uncommitted, untracked, hidden or ignored film files, a missing source, a commit that does not open, and an `out/<film>/<film>.mp4` that is not this commit's film or whose sound has nothing here to be compared with (`--no-video`: pack without it). Only the default export is compared and named, not other styles, sizes or `--no-captions` copies. `--prove` makes the film again from the package in a temporary directory, downloads included (`--reuse-cache`: not the browser and packages), and verifies the delivered MP4 against it → `<package>.prove.json`. The browser and packages are downloaded again when restoring; the font library and the narration model are needed only to change text or lines. The MP4 is not in the package: back it up beside it |
| `just pack-check <package.tar> [--prove [--video <mp4>\|--no-video]]` | check an existing package of any film, wherever it is; `--prove` as above, with the MP4 next to the package (it runs the package's code: only for packages you trust) |
| `just defects` | check the defect ledger `docs/defects.json` (every guard still in its file) and list the open defects |
| `just font-catalog` | download and verify the whole font library |
| `just browser` | the pinned browser (Chrome for Testing, version and sha256 in `scripts/lib/browser-pin.ts`) into `.cache/chrome/`; every tool prefers it (`$CHROME_PATH` first), an installed Chrome only with a warning; `just setup` runs it |
| `just import-capture <film> <id> <video> [--fps 30] [--crop W:H:X:Y] [--events f.jsonl --sync rec=video]` | a screen recording (OBS, any video) becomes capture `<id>`: manifest `films/<film>/captures/<id>.json`, frames in `.cache/captures/<film>/<id>/` |
| `just capture <film> <id> <scenario.ts>` | record a web demo with Playwright (`scripts/lib/scenario.ts`), with click and pointer events; the source video goes to `out/<film>/sources/` |
| `just captures <film> [dir]` | re-derive every capture's frames from its source videos (by name in `dir`, default `out/<film>/sources/`, checked by sha256) |
| `just test`, `just test-capture`, `just bench-capture` | unit tests; capture end-to-end cases; capture throughput and memory |
| `just narrate <film> [--resynth ids\|all]` | synthesize plan lines (otherwise `narration.json`) into `films/<film>/narration/<id>.flac` and the lock (`narration.lock.json`); both committed |
| `just hear <film> [--download]` | transcribe the committed narration (local, Apple silicon) and compare it with each line's `read`: `out/<film>/hear.md` lists what to listen to; a person judges, exit 1 only for a line that is clearly not its audio or has none. The first run needs `--download` (the recognition model, about 680 MB, into `.cache/asr/`): ask the person first |
| `just mix <film> [--music file\|none]` | final mix: music ducked under the narration, mastered to −16 LUFS → `out/<film>/master.wav` (the export uses it and refuses a stale one, or one made from narration the voice no longer makes) |
| `just tts-setup`, `just test-narration` | local TTS into `.cache/tts/`: on Apple silicon the `speech` tool and Fun-CosyVoice3-0.5B in MLX (2.3 GB, pinned, backend `cosyvoice3-mlx`), elsewhere the PyTorch model (5.4 GB, backend `cosyvoice3`); narration end-to-end cases on the fake voice |
| `just voice-design <voice> --describe "A=<text>" [...]` / `--pick A` | Apple silicon: design voice prompts from descriptions (Qwen3-TTS VoiceDesign, pinned), check them (transcribed back, pitch), audition each read by CosyVoice3 (`out/voice-design/<voice>/*-sample.mp3`), keep one as `voices/<voice>/` with its provenance |
| `just doctor`, `just mac-setup` | what this machine has and the command for each gap (read-only); macOS from scratch (`Brewfile`, setup, tts-setup, doctor) |

## Rules

- A plan film's copy and timing live in `film-plan.json`; scenes draw. `usePlan(plan, lock?, captures?)` follows
  `defineFilm`, and each `scenes/<id>.ts` makes one direct `planScene('<id>', { draw, ... })` call. `copy(id, key)`
  rejects unknown keys. The template bundles capture manifests with an eager glob (third argument to `usePlan`);
  `capture.asset` is a film-relative `captures/<id>.json` path. Boot requires exactly the planned registrations and
  styles in order. The ID `index` is reserved. Omitted bpm/chapters mean 80/0; narrated plans require `voice`.
  `title` also supplies the chapter label when `chapter` is present. Narrated scenes omit `dur` and `captions`;
  their lines supply captions and sentence timing. Non-narrated demos may omit `dur` and use the footage length.
- `plan-check`'s copy rule is deliberately a heuristic: a decoded string/template text part containing CJK or at
  least four English words separated by whitespace must equal displayed text in the plan (title, copy, captions, lines, capture title).
  Comments are ignored; computed strings and shorter English literals are not proof-checked. JSON Schema covers
  editor structure; Zod also enforces cross-field refinements. After changing the contract, run `just plan-schema`.
  Scaffold never removes old modules: after deleting a plan scene, remove its module explicitly.
- Every file shipped in a film's `assets/` is listed in its `assets.json` with film-relative `path`, `kind`, non-empty
  `source` and `license`, and matching lowercase `sha256`; optional `generator`, `seed`, `notes` record provenance.
  Captures, narration FLACs and fonts retain their own manifests/locks. No general asset loader is needed for this phase.
- `frame(t)` is a pure function of `t`: no `Math.random`, no wall clock, no state carried between frames; use
  `mulberry`, `hash1`, `noise1` with fixed seeds. `just regress` compares frames out of order and names an
  order-dependent frame; `--update` refuses to record one (`just test-regress`).
- Text only through `text()` / `label()` / the style's blocks, in the style's font roles (`F.body`, `F.latin`, `F.math`,
  `F.mono`) and palette roles (`C.fg`, `C.muted`, `C.accent`, ...). No hex colours, font names or pixel margins that
  belong to a style inside scenes; geometry from `M`, `COL`, `W`, `H`.
- Fonts come only from `fonts/catalog.json`; a style lists the ids it uses in `fonts.json`. Adding a font to the
  catalog (a download) needs the person's confirmation.
- Font characters and glyphs. `just fonts` subsets to the film's characters: its string literals, the plan or
  `narration.json`, printable ASCII, and `films/<film>/fonts.extra.txt` if present, a plain text file whose
  characters are added as they are (newlines ignored). List there what code produces at run time and no literal
  contains: `toUpperCase()` (math-lessons lists Ó for CÓRDOBA), `String.fromCodePoint`, `Intl` formatting.
  A catalog entry may carry `"defects": { "note", "source" }`, a known fault of the upstream file (`just font-catalog`
  marks it DEFECTS; `zcool-xiaowei` has one). `just fonts` refuses such a font unless the style's `fonts.json` entry
  gives `"acceptDefects": "<why>"`, which only a person can agree to. Before writing anything, `just fonts` runs a
  glyph check (`scripts/glyph_check.py`, pinned fontTools) on each CJK face (tag `zh`) over the film's characters.
  Errors: two characters drawn alike (ZCOOL XiaoWei's 己 and 巳), a filled counter or solid block (its 回), and a
  full-width mark set at Latin width or filled (its 。). Warnings: punctuation sized or placed unlike Noto Serif SC /
  Noto Sans SC, ideographs not 1 em wide. An error stops `just fonts` (the old subsets stay) unless the face has
  `acceptDefects`. The check reads outlines: it cannot see that a glyph reads as another character (ZCOOL XiaoWei's
  受 reads as 要). After choosing or changing a style's fonts, run `just glyphs <film>` and read every cell; vet a
  candidate CJK font first with `just glyph-check <id> --film <film>`.
- Text on a full-frame plate goes over `backdrop(...)` so it stays readable.
- Frame and resolution: a film's frame is `size` in `film-plan.json` / `defineFilm` (default [1920, 1080], both even;
  [1080, 1920] for phones). `W`, `H`, `M`, `COL` and `portrait()` are live values set when the film is defined: scenes
  and style functions read them at draw time; a style module never computes geometry from them at its top level (it
  loads before the film is defined; use a getter, as the styles' `demo.area`). A style supports portrait with
  `layout.portrait` and portrait branches in its overlays (captions above the bottom quarter, where phone apps put their
  own text; its own type larger); landscape geometry must stay as it was (regress). Everything is drawn in frame units;
  the export's `--res` scales the canvas (`SCALE`): an offscreen canvas a style draws at frame size and then copies
  with an identity transform must have `W·SCALE × H·SCALE` pixels, and a shader effect sized in pixels uses
  `gl_FragCoord.xy / uScale`. validate, regress, sheet and shots render at scale 1.
- Display punctuation (Chinese, Develata 2026-10-13; a film opts in with `defineFilm({ ..., punctuation: 'display' })`,
  as the templates, math-lessons, raa-demo and infotheory do): on screen a line break is the pause. A large display line (>= 32
  px) does not end in ，、；：。; ？！, a dash and an ellipsis stay; a block that also ends a line in ？ or ！ keeps its 。
  so the sentences read in parallel. Pass display lines through `displayText(s, stop)`; small print (sources, notes)
  keeps its punctuation; captions hold one sentence each (cut at 。；？！) and drop the same marks from their Chinese
  line (the engine does it), and so does
  `statement()`. `just validate` warns (`display-punctuation`).
- Product demos: `demoScene({ name, asset, edit, camera, cursor, clicks, title, ... })` (engine/demo.ts) with an asset
  imported from `films/<film>/captures/<id>.json`. The edit lists source segments `{ from, to, speed }` in recording order,
  without overlap (cuts between them; no reordering or repeats);
  the camera is keyframes `{ t, x, y, zoom }` in frame pixels on the scene's clock; cursor and clicks come from the
  recorded events, or keyframes for a recording without events; a click shows from the frame its time falls in. Invalid
  edits, camera or cursor keys fail at registration. Manifests are committed; frames are derived and are not; source videos stay
  outside the repository (it holds text and code: Develata, 2026-10-09 and 2026-11-09), by default in `out/<film>/sources/`,
  and whoever recorded one says where it is. A lost source can be recorded again (`just capture`, or OBS and
  `just import-capture`): that is a new source, so the manifest changes and the film's edit, camera and timing need checking. Before rendering (validate, export, shots, render-scene,
  render-range, sheet, regress), every capture manifest of the film must have all its frames in
  `.cache/captures/<film>/<id>/`; otherwise the tool stops (exit 2) naming the capture, its source and sha256 and the
  command that rebuilds the frames (`just captures <film> [dir]`), or saying that the source is not on this machine.
  A failed import or recording leaves the previous asset and source as they were.
- Narration: lines in `film-plan.json` for a plan film, otherwise `films/<film>/narration.json` (`id`, `scene`, `text` for the captions, `en`, `read` for how the
  voice says numbers, versions, amounts, `pause`; in `narration.json` also `take`: another sampling of the same reading;
  0 or absent keeps the original seed). `read` may carry the voice model's markup (`[breath]`, `<strong>…</strong>`,
  pinyin such as `[j][iào]` for one character); caption timing skips it. A voice's `voice.json` may set `mode:
  "cross_lingual"` (prompt in another language; the `cosyvoice3` backend only) and `fade` (seconds, at most 0.1, faded
  at both trimmed edges of every line); either enters a line's key only when set. The page cannot see the voice, so
  export, the mix's placements step and verify recompute every lock line's key (`scripts/lib/narration-key.ts`) and
  refuse a lock made with another prompt, transcript, language, mode or fade until `just narrate` has made the lines
  again. `useNarration(script, lock)` in film.ts after `defineFilm`. Time a
  scene by its lines with `narratedScene({ name, kind, draw, lead, gap, tail, minDur })` or `demoScene({ ..., narration: {} })`
  (the footage is never cut short); the lines become the captions; `vo(id)` is a line's start on its scene's clock,
  the anchor for animations that land on a sentence. The lock records each line's speech spans (pauses measured from
  the committed audio), so within a line: `split: 16` makes phrase captions of at most 16 character widths, each shown
  from where it is spoken (Netflix-style timing); `shown: [ids] | true` gives lines displayed verbatim (quotes,
  refrains, plates) no caption; `voParts(id, parts)` gives where each part of a line is spoken, for animations that land
  on a phrase; `sfx` may be a function of `at(id)`. `placeNarration` retimes the scene's own captions to the speech the
  same way. A line's audio is committed and a re-synthesis (`--resynth`) changes the timeline: another machine or
  backend gives other audio (on Apple silicon the same seed repeats exactly, on CUDA it is not guaranteed). Each lock
  line records its backend (`cosyvoice3` PyTorch, `cosyvoice3-mlx` Apple silicon) and is kept as long as its reading,
  voice and seed are unchanged, whichever machine runs `just narrate`; new or changed lines use this machine's backend
  (`--backend` to choose). New plan films use the voice `zh-female-warm` (chosen by The-Walls, 2026-10-23); a voice is
  a designed or licensed prompt clip, never a clone of a real person without their consent. Run `just fonts <film>` after changing captions. With narration, `demoScene`'s `dur` is a minimum (footage
  is never cut). A film with narration exports only with a current final mix (`just mix`; `just all` runs music → mix →
  export); write numbers, versions and amounts out in `read` (the voice has no text normaliser).
- A defect found while making a film goes into `docs/defects.json` when it is found, with what would stop it coming
  back: `guarded` (a command fails on it), `assisted` (a command gives the evidence, a person judges) or `open` (nothing
  yet). Review notes record what happened; the ledger is what closes it. `just defects` lists what is still open.
- Done means: `just check`, `just check-imports`, `just defects`, `just validate <film>` (0 errors in every style) and
  `just regress <film>` (every style with a baseline for this platform) pass, the sheet has been looked at (`phone.jpg`
  too for a film seen on phones), and a delivered MP4 passed `just verify <film>`. Baselines are per
  platform because text rasterises differently on macOS and Windows; record a missing one for your platform from a
  known-good commit (`scripts/regress.ts` header: a worktree build and `--dist ... --update`), never from your change,
  and say which platform's baselines you could not run. The layout checks sample five frames and every caption
  per scene and judge axis-aligned boxes: a strong heuristic, not a proof. Report what was verified, what was not, and
  anything only inferred.

## Making a film

Follow `.claude/skills/make-film/SKILL.md` (brief -> plan -> material -> scenes -> cheap renders -> checks -> a
self-review round -> export -> the person). `films/raa-demo` is a worked example: a plan-driven demo of a real site,
with its capture scenario, narration, score and review notes.

## Designing a look

Follow `.claude/skills/design-style/SKILL.md` (brief -> directions -> style package -> sheet -> self-review -> person).
