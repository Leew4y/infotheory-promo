/**
 * A narration line's synthesis key, and whether a film's lock still matches the voice it names.
 *
 * The key (scripts/narrate.ts writes it into the lock) is the hash of everything a line's audio depends on: the adapter
 * version, backend, model (with its pinned revision), the voice prompt's sha256 and transcript, the reading, speed, the
 * seed (film, line id, take), and the voice's language, mode and fade when they are not the defaults. When a film loads,
 * the engine checks each lock line's text, reading and take against the script (engine/narration.ts); the voice is a
 * file the page cannot see, so export, mix and verify recompute each line's key here: a voice whose prompt, transcript or
 * settings changed after the lock was written leaves every line's key different, and the old audio (and any mix made
 * from it) is refused until narrate has made the lines again. Keys of voices without a language, mode or fade are the
 * same as before those settings existed, so locks made then stay current.
 */
import { createHash } from 'node:crypto';
import { existsSync, readFileSync } from 'node:fs';
import path from 'node:path';
import type { NarrationLock } from '../../engine/narration';

const ROOT = path.resolve(import.meta.dir, '..', '..');
const sha256 = (b: Uint8Array | string) => createHash('sha256').update(b).digest('hex');

/** The adapter's version (audio/tts.py ADAPTER_VERSION). */
export const ADAPTER_VERSION = 3;
/** Each backend's model: id and pinned revision. */
export const MODEL_IDS: Record<string, string> = {
  fake: 'fake-v1',
  cosyvoice3: 'FunAudioLLM/Fun-CosyVoice3-0.5B-2512@29e01c4e8d000f4bcd70751be16fa94bf3d85a18',
  'cosyvoice3-mlx': 'aufklarer/CosyVoice3-0.5B-MLX-bf16@9b210b2381280b3af1c631d474a250e3e46d7017',
};

/**
 * voices/<id>/voice.json. mode (optional): "cross_lingual" when the prompt's language is not the reading's (no
 * transcript; text may be ""; the cosyvoice3 backend only); fade (optional): seconds of raised-cosine fade at the trimmed
 * edges of every line.
 */
export interface Voice { text: string; file: string; language?: string; mode?: string; fade?: number }

/** A voice's settings and the sha256 of its prompt audio; throws with what is wrong. */
export function readVoice(id: string): { voice: Voice; wav: string; sha: string } {
  const dir = path.join(ROOT, 'voices', id), file = path.join(dir, 'voice.json');
  if (!existsSync(file)) throw new Error(`voice "${id}": ${path.relative(ROOT, file)} not found`);
  let voice: Voice;
  try { voice = JSON.parse(readFileSync(file, 'utf8')); } catch (e) { throw new Error(`${path.relative(ROOT, file)}: not JSON (${e instanceof Error ? e.message : e})`); }
  if (typeof voice.text !== 'string' || typeof voice.file !== 'string' || voice.file !== path.basename(voice.file)) throw new Error(`voices/${id}/voice.json: needs text and a plain file name`);
  if (voice.mode !== undefined && voice.mode !== 'zero_shot' && voice.mode !== 'cross_lingual') throw new Error(`voices/${id}/voice.json: mode is "zero_shot" or "cross_lingual"`);
  if (voice.fade !== undefined && !(typeof voice.fade === 'number' && voice.fade > 0 && voice.fade <= 0.1)) throw new Error(`voices/${id}/voice.json: fade is seconds in (0, 0.1]`);
  const wav = path.join(dir, voice.file);
  if (!existsSync(wav)) throw new Error(`voice "${id}": its prompt ${path.relative(ROOT, wav)} not found`);
  return { voice, wav, sha: sha256(readFileSync(wav)) };
}

/** The voice settings the adapter receives and the key holds, only when set. */
export const voiceOpts = (v: Voice): { mode?: string; fade?: number } => ({ ...(v.mode ? { mode: v.mode } : {}), ...(v.fade ? { fade: v.fade } : {}) });

/** A line's seed: from the film and line id, and the take when it is > 0 (take 0 keeps the original seed). */
export const lineSeed = (film: string, id: string, take?: number): number => parseInt(sha256(`${film}/${id}${take ? `#${take}` : ''}`).slice(0, 8), 16);

/** A line's key. Only a non-default language, and mode and fade only when set, enter it, so older keys stay the same. */
export const lineKey = (backend: string, voice: Voice, voiceSha: string, read: string, seed: number): string =>
  sha256(JSON.stringify({ adapter: ADAPTER_VERSION, backend, model: MODEL_IDS[backend] ?? backend, voice: voiceSha, prompt: voice.text, read, speed: 1, seed,
    ...(voice.language && voice.language !== 'chinese' ? { language: voice.language } : {}), ...voiceOpts(voice) }));

/**
 * The lock lines whose key is not the one narrate would compute now from the voice given (each line with the backend
 * that made it; older locks name one backend for all lines), in lock order.
 */
export function staleLines(film: string, lock: NarrationLock, voice: Voice, voiceSha: string): string[] {
  return Object.entries(lock.lines).filter(([id, e]) => e.key !== lineKey(e.backend ?? lock.backend, voice, voiceSha, e.read, lineSeed(film, id, e.take))).map(([id]) => id);
}

/**
 * Why the film's committed narration (films/<film>/narration.lock.json and its audio) was made with another voice, voice
 * setting, adapter or model than the current ones, or null (also null when the film has no lock).
 */
export function narrationStale(film: string): string | null {
  const f = path.join(ROOT, 'films', film, 'narration.lock.json');
  if (!existsSync(f)) return null;
  let lock: NarrationLock;
  try { lock = JSON.parse(readFileSync(f, 'utf8')); } catch (e) { return `${path.relative(ROOT, f)}: not JSON (${e instanceof Error ? e.message : e})`; }
  if (!lock || typeof lock.lines !== 'object' || typeof lock.voice !== 'string') return `${path.relative(ROOT, f)}: malformed lock`;
  let v: ReturnType<typeof readVoice>;
  try { v = readVoice(lock.voice); } catch (e) { return e instanceof Error ? e.message : String(e); }
  const stale = staleLines(film, lock, v.voice, v.sha), n = Object.keys(lock.lines).length;
  if (!stale.length) return null;
  const which = stale.length === n ? `all ${n} lines` : `line${stale.length > 1 ? 's' : ''} ${stale.join(', ')}`;
  return `voice "${lock.voice}" (its prompt, transcript, language, mode or fade), the adapter or the model changed after ${which} ${stale.length > 1 ? 'were' : 'was'} synthesized`;
}
