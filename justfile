# Film engine · task runner (Windows host: recipes run in PowerShell; single commands only).
# Every film recipe takes the film id first (films/<id>/); the default below is the only place a film is named.
set windows-shell := ["powershell.exe", "-NoLogo", "-NoProfile", "-Command"]

export UV_CACHE_DIR := justfile_directory() / ".cache" / "uv"

film := "infotheory"

default:
    @just --list

# Install JS dependencies (bun), the Python audio environment (uv) and the pinned browser.
setup:
    bun install
    uv sync --project audio
    bun scripts/browser.ts

# Download the pinned browser (Chrome for Testing, one exact version, sha256-checked) into .cache/chrome/; the tools prefer it to an installed Chrome.
browser:
    bun scripts/browser.ts

# Start a new film from templates/film/, e.g. `just new-film demo nebula` (then `just fonts demo`).
new-film id style *args:
    bun scripts/new-film.ts {{id}} --style {{style}} {{args}}

# Generate the committed JSON schemas (Zod refinements are enforced by plan-check).
plan-schema:
    bun scripts/plan-schema.ts

# Check a plan before rendering: contracts, references, copy, assets and narration lock.
plan-check film=film *args:
    bun scripts/plan-check.ts --film {{film}} {{args}}

# Add missing plan scene modules and rewrite the index; keep existing scene modules.
scaffold film=film:
    bun scripts/scaffold.ts --film {{film}}

# Silent scene preview; stdout is one JSON summary, export logs go to stderr.
render-scene film scene *args:
    @just build {{film}} 1>&2
    @bun scripts/render.ts --film {{film}} --scene {{scene}} {{args}}

# Silent half-open time range in seconds (snapped to the frame grid).
render-range film from to *args:
    @just build {{film}} 1>&2
    @bun scripts/render.ts --film {{film}} --from {{from}} --to {{to}} {{args}}

# Plan end-to-end cases, including deliberate failures of every plan-check rule.
test-plan:
    bun scripts/test-plan.ts

# Start a new style package from templates/style/ (index.ts, shader.ts, fonts.json, STYLE.md), e.g. `just new-style ink-wash`.
new-style id:
    bun scripts/new-style.ts {{id}}

# Import a screen recording (OBS or any video) as capture <id> of a film: frames to .cache/captures/<film>/<id>/, manifest to films/<film>/captures/<id>.json. Paths are quoted (spaces are fine; a path containing an apostrophe needs the script run directly).
import-capture film id video *args:
    bun scripts/import-capture.ts --film {{film}} --id {{id}} {{quote(video)}} {{args}}

# Record a web demo with Playwright (scripts/lib/scenario.ts) as capture <id> of a film; the source video goes to out/<film>/sources/. Optional paths in the extra arguments (e.g. --sources) must not contain spaces here; run the script directly for those.
capture film id scenario *args:
    bun scripts/capture.ts --film {{film}} --id {{id}} {{quote(scenario)}} {{args}}

# Re-derive every capture of a film from its source videos (found by name in <dir>, default out/<film>/sources/, checked by sha256).
captures film dir="":
    bun scripts/import-capture.ts --film {{film}} --rebuild {{ if dir == "" { "" } else { "--from " + quote(dir) } }}

# Live preview at http://127.0.0.1:5174 (space play/pause, arrows seek, [ ] scenes, , . frame step); ?style=<id> picks a style.
dev $FILM=film:
    bunx vite

# Build the film's page into dist/<film>/ (the tools serve it from there).
build $FILM=film:
    bunx vite build

# Write the film's font subsets per style (films/<film>/fonts/<style>/) from fonts/catalog.json; --style <id> for one.
fonts film=film *args:
    bun scripts/fonts.ts --film {{film}} {{args}}

# Download and verify every font of the shared library (fonts/catalog.json -> .cache/fonts); --lock records new entries.
font-catalog *args:
    bun scripts/font-catalog.ts {{args}}

# Glyph proof for review: the film's characters in every font of each style, from the committed subsets, 48 px with code points -> out/<film>/glyphs/<style>/; --style <id> for one.
glyphs film=film *args:
    bun scripts/glyphs.ts --film {{film}} {{args}}

# Glyph check of catalog CJK fonts (the one `just fonts` runs) on --text <chars> or on a film's characters (--film <id>), e.g. `just glyph-check zcool-xiaowei --text 回己受`.
glyph-check fonts *args:
    bun scripts/glyph-check.ts {{fonts}} {{args}}

# Type-check the engine, styles, films, templates and scripts.
check:
    bunx tsc --noEmit

# Enforce the dependency direction films -> styles -> engine (and no imports between films, between styles).
check-imports:
    bun scripts/check-imports.ts

# Check the built film in every style: schema, timeline, rendering, text inside the 5% safe area; --style <id> for one.
validate film=film *args: (build film)
    bun scripts/validate.ts --film {{film}} {{args}}

# Pixel regression of every style against films/<film>/regress/<style>.<os-arch>.json (SwiftShader + CPU 2D canvas); --style <id> for one.
regress film=film *args: (build film)
    bun scripts/regress.ts --film {{film}} {{args}}

# Write the resolved timeline only (just cues writes it too).
timeline film=film: (build film)
    bun scripts/export.ts --film {{film}} --timeline

# Failure-mode tests of the exporter on a film with a score (missing/short audio, launch and encoder failure, interrupt, deadline, concurrency).
test-export film=film: (build film)
    bun scripts/test-export.ts --film {{film}}

# Unit tests (bun test: capture edit and geometry, ...).
test:
    bun test tests/

# End-to-end capture cases: a numbered video through import, a demo scene with an edit, the export, frame by frame.
test-capture:
    bun scripts/test-capture.ts

# Throughput and memory of capture scenes against the 0b budgets (a 60 s numbered capture vs the reference film's page scene).
bench-capture *args:
    bun scripts/bench-capture.ts {{args}}

# Cases for the layout checks of validate (a throwaway film from the template: clean, then with deliberate faults).
test-validate:
    bun scripts/test-validate.ts

# Contact sheet: the same representative moments in every style of the film (out/<film>/sheet/sheet.jpg + sheet.json); --style a,b, --times t1,t2.
sheet film=film *args: (build film)
    bun scripts/sheet.ts --film {{film}} {{args}}

# Contact sheet of a film in its styles and in other styles (comma-separated) it does not use: a temporary edit for one build, always undone -> out/<film>/sheet-compare/; --times t1,t2.
sheet-compare film styles *args:
    bun scripts/sheet-compare.ts --film {{film}} --with {{styles}} {{args}}

# Every displayed and spoken text of a film for fact-checking (plan text, narration with times, the scene code's literals) -> out/<film>/texts.md and texts.json.
texts film=film *args: (build film)
    bun scripts/texts.ts --film {{film}} {{args}}

# Render the film's covers (engine/cover.ts) -> out/<film>/covers/<name>.png and .jpg, text inside the image checked; --only a,b.
covers film=film *args: (build film)
    bun scripts/covers.ts --film {{film}} {{args}}

# The film's chapters as description timestamps (MM:SS title), checked against YouTube's rules -> out/<film>/chapters.txt.
chapters film=film *args: (build film)
    bun scripts/chapters.ts --film {{film}} {{args}}

# The exported file itself: frames, decoding, every scene against the current build, encoded loudness, the mix it was
# made from -> out/<film>/verify/ (verify.json, sheet.jpg, phone.jpg); --style, --res, --file for another export.
verify film=film *args: (build film)
    bun scripts/verify.ts --film {{film}} {{args}}

# Cases for verify: a real short export, then damaged copies of it.
test-verify:
    bun scripts/test-verify.ts

# The order check of regress on a throwaway film: state between frames and Math.random are caught, an ordinary change is not called one.
test-regress:
    bun scripts/test-regress.ts

# Check the defect ledger docs/defects.json (every guard still there) and list the open defects.
defects:
    bun scripts/defects.ts

# Print the scene list with times.
scenes film=film: (build film)
    bun scripts/export.ts --film {{film}} --scenes

# Write single frames for checking to out/<film>/shots/, e.g. `just shots infotheory 5,20.5,60` or `... 5,60 --style nebula`.
shots film=film times="0,10" *args: (build film)
    bun scripts/export.ts --film {{film}} --shots {{times}} {{args}}

# Dump the film's sound-effect cue sheet and resolved timeline to films/<film>/, and where each narration line plays to
# out/<film>/narration.cues.json (a score may place music on lines).
cues film=film: (build film)
    bun scripts/export.ts --film {{film}} --cues --timeline --narration

# Synthesize the film's score (films/<film>/score.py) -> out/<film>/music.wav (master), out/<film>/music.mp3 (preview).
music film=film: (cues film)
    uv run --project audio python films/{{film}}/score.py

# Synthesize the film's narration (films/<film>/narration.json) into films/<film>/narration/ and the lock; --resynth <ids|all>, --backend fake.
narrate film=film *args:
    bun scripts/narrate.ts --film {{film}} {{args}}

# Transcribe the committed narration and compare it with what each line should say; out/<film>/hear.md lists what to listen to (Apple silicon). The first run needs --download (about 680 MB of model).
hear film=film *args:
    bun scripts/hear.ts --film {{film}} {{args}}

# Final mix: the music with the narration over it, ducked and mastered -> out/<film>/master.wav (the export uses it); --music <file|none>.
mix film=film *args: (build film)
    bun scripts/export.ts --film {{film}} --narration
    uv run --project audio python audio/mix.py --film {{film}} {{args}}

# Local text-to-speech (Fun-CosyVoice3-0.5B, pinned) into .cache/tts/: source, Python 3.10 environment, packages, model (~5.4 GB).
tts-setup:
    bun scripts/tts-setup.ts

# Narration end to end with the fake voice: timing, captions, anchors, the final mix's levels and loudness.
test-narration:
    bun scripts/test-narration.ts

# e.g. `just export demo 4 18 --noaudio --style nebula`, `just export demo 4 18 --res 2160`.
# Export at the film's frame size -> out/<film>/<film>[-<style>][-<res>p].mp4; --res <short side> (1440p/4K), --for x, --maxrate <Mbit/s>.
export film=film workers="4" crf="18" *args: (build film)
    bun scripts/export.ts --film {{film}} --workers {{workers}} --crf {{crf}} {{args}}

# The film's source package for backup (the repository's history, captures' source videos, how to restore) -> out/<film>/pack/<film>-<commit>.tar; --prove makes the film again from it, --video <mp4> or --no-video. Paths may contain spaces.
[unix]
[positional-arguments]
pack film=film *args:
    bun scripts/pack.ts --film "$@"

# The same on Windows; a path after --video must not contain spaces here (run the script directly for those).
[windows]
pack film=film *args:
    bun scripts/pack.ts --film {{film}} {{args}}

# Check an existing source package (any film, from anywhere; the path may contain spaces); --prove makes the film again from it and compares the MP4 next to it.
[unix]
[positional-arguments]
pack-check tar *args:
    bun scripts/pack.ts --from "$@"

[windows]
pack-check tar *args:
    bun scripts/pack.ts --from {{quote(tar)}} {{args}}

# Cases for pack, in a temporary clone: what it refuses, what it holds, and a narrated film with a capture made again from it.
test-pack:
    bun scripts/test-pack.ts

# Everything for a film with a score: cues -> music -> final mix (with the narration, if any) -> video -> its checks.
all film=film: (music film) (mix film) (export film) (verify film)

# Find a narration voice by description (Apple silicon): `just voice-design my-voice --describe "A=<description>" --describe "B=..."`,
# listen to out/voice-design/my-voice/*-sample.mp3, then `just voice-design my-voice --pick A` writes voices/my-voice/.
[macos]
[positional-arguments]
voice-design id *args:
    bun scripts/voice-design.ts "$@"

# What this machine has for making films, and the command that fixes each gap (read-only).
doctor:
    bun scripts/doctor.ts

# macOS from scratch: Homebrew tools (Brewfile), dependencies, the narration model, then a check.
[macos]
mac-setup:
    brew bundle --no-upgrade --file Brewfile
    just setup
    just tts-setup
    just doctor
