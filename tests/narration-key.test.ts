// Unit tests of the narration key and the voice check (scripts/lib/narration-key.ts): bun test.
// The committed locks are the legacy cases: made before per-line backends, takes and voice settings existed, they must
// stay current; any change to the voice they name must make every line stale.
import { expect, test } from 'bun:test';
import { readdirSync, existsSync, readFileSync } from 'node:fs';
import path from 'node:path';
import type { NarrationLock } from '../engine/narration';
import { lineKey, lineSeed, narrationStale, readVoice, staleLines, type Voice } from '../scripts/lib/narration-key';

const ROOT = path.resolve(import.meta.dir, '..');
const locked = readdirSync(path.join(ROOT, 'films')).filter((f) => existsSync(path.join(ROOT, 'films', f, 'narration.lock.json')));
const readLock = (film: string): NarrationLock => JSON.parse(readFileSync(path.join(ROOT, 'films', film, 'narration.lock.json'), 'utf8'));

test('there are committed locks to check', () => {
  expect(locked.length).toBeGreaterThan(0);
});

test('every committed lock is current with the voice it names (legacy locks stay valid)', () => {
  for (const film of locked) expect([film, narrationStale(film)]).toEqual([film, null]);
});

test('a film without a lock is not stale', () => {
  expect(narrationStale('no-such-film')).toBeNull();
});

// one committed lock and its voice, changed one setting at a time
const film = locked[0];
const lock = readLock(film);
const { voice, sha } = readVoice(lock.voice);
const n = Object.keys(lock.lines).length;
const stale = (v: Voice, s = sha, l = lock) => staleLines(film, l, v, s).length;

test('the same voice: no line is stale', () => {
  expect(stale(voice)).toBe(0);
});

test('a changed fade, mode, language, transcript or prompt audio makes every line stale', () => {
  expect(stale({ ...voice, fade: 0.05 })).toBe(n);
  expect(stale({ ...voice, mode: 'cross_lingual' })).toBe(n);
  expect(stale({ ...voice, language: 'english' })).toBe(n);
  expect(stale({ ...voice, text: voice.text + '。' })).toBe(n);
  expect(stale(voice, '0'.repeat(64))).toBe(n);
});

test('the default language, stated or not, is the same key', () => {
  expect(stale({ ...voice, language: 'chinese' })).toBe(0);
});

test('each line is checked with the backend that made it; older locks name one backend for all', () => {
  const [id, e] = Object.entries(lock.lines)[0];
  const main = lock.backend;
  // the same backend stated on the line: still current
  expect(stale(voice, sha, { ...lock, lines: { ...lock.lines, [id]: { ...e, backend: main } } })).toBe(0);
  // another backend stated on the line: that line's key was not made by it
  expect(staleLines(film, { ...lock, lines: { ...lock.lines, [id]: { ...e, backend: 'fake' } } }, voice, sha)).toEqual([id]);
});

test('a take is part of the seed: a line made as take 1 is current only as take 1', () => {
  const [id, e] = Object.entries(lock.lines)[0];
  const key1 = lineKey(e.backend ?? lock.backend, voice, sha, e.read, lineSeed(film, id, 1));
  expect(lineSeed(film, id, 0)).toBe(lineSeed(film, id));
  expect(stale(voice, sha, { ...lock, lines: { ...lock.lines, [id]: { ...e, key: key1, take: 1 } } })).toBe(0);
  expect(staleLines(film, { ...lock, lines: { ...lock.lines, [id]: { ...e, key: key1 } } }, voice, sha)).toEqual([id]);
});

test('readVoice: a voice that does not exist is an error', () => {
  expect(() => readVoice('no-such-voice')).toThrow(/not found/);
});
