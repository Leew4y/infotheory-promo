import { expect, test } from 'bun:test';
import { compareLines, languageOf, normalize, parseTranscripts, similarity } from '../scripts/lib/hear';

test('normalize drops what the ear cannot tell', () => {
  expect(normalize('二〇二六年，“OpenAI”！')).toBe(normalize('2026年 openai'));
  expect(normalize('他们正确地完成')).toBe(normalize('它们正确的完成'));
});

test('similarity is 1 for the same line and falls with the changed characters', () => {
  expect(similarity('在完全清醒的时候', '在完全清醒的时候。')).toBe(1);
  expect(similarity('一二三四', '一二三五')).toBe(0.75);
  expect(similarity('一二三四', '')).toBe(0);
  expect(similarity('', '')).toBe(1);
});

test('a real misreading stays visible', () => {
  expect(similarity('为一位真正的数学家的一生辩护', '为一位真正的数学家的一生变化')).toBeLessThan(1);
});

test('parseTranscripts reads result lines and skips progress', () => {
  const m = parseTranscripts('Loading\n[1/2] a.flac\n{"file":"/x/n01.flac","text":"你好"}\n{bad\n{"file":"n02.wav","text":""}\n');
  expect([...m]).toEqual([['n01', '你好'], ['n02', '']]);
});

test('compareLines grades every line of the lock, and an absent transcript is never a pass', () => {
  const lines = { a: { text: 'x', read: '一二三四五六七八九十' }, b: { text: '一二三四' }, c: { text: '一二三四' }, d: { text: '一二三四' } };
  const heard = new Map([['a', '一二三四五六七八九'], ['b', '一二三四'], ['c', '五六七八']]);
  expect(compareLines(lines, heard).map((r) => r.level)).toEqual(['differs', 'same', 'wrong', 'missing']);
});

test('voice markup in the reading: control tags say nothing, a pinyin syllable is one Chinese character', () => {
  expect(similarity('[breath]你好', '你好')).toBe(1);
  expect(similarity('<strong>你</strong>好[quick_breath]，[laughter]我算过了', '你好，我算过了。')).toBe(1);
  expect(similarity('你每天[zh][ǎng]高一倍', '你每天长高一倍')).toBe(1);
  expect(similarity('[j][iào]准', '校准')).toBe(1);
  // the syllable names no character, so any character passes there, a wrong one included (a known blind spot);
  // a missing or an extra character does not
  expect(similarity('[j][iào]准', '叫准')).toBe(1);
  expect(similarity('[zh][ǎng]高', '常高')).toBe(1);
  expect(similarity('[j][iào]准', '准')).toBe(0.5);
  expect(similarity('[j][iào]准', 'jiao准')).toBeLessThan(0.5);
  expect(similarity('[breath]你好', '你们好')).toBeCloseTo(2 / 3, 12);
  const lines = { a: { text: '你好', read: '[breath]你好' }, b: { text: '长高', read: '[zh][ǎng]高' } };
  expect(compareLines(lines, new Map([['a', '你好'], ['b', '长高']])).map((r) => [r.level, r.read])).toEqual([['same', '[breath]你好'], ['same', '[zh][ǎng]高']]);
});

test('the transcription language is chosen from the readings without their markup', () => {
  expect(languageOf(['[breath]你好'])).toBe('chinese');
  expect(languageOf(['[breath][quick_breath]<strong>好</strong>', '[j][iào][zh][ǔn]'])).toBe('chinese');
  expect(languageOf(['你好', 'hello there, how are you today'])).toBe('english');
  expect(languageOf(['[breath]Hello there'])).toBe('english');
});
