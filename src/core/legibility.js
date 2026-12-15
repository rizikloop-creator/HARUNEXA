/** Deterministic readability gate for the experimental byte checkpoint. Not a factuality check.
 *  TEMPORARY BYPASS (2026-12-15): always returns false so the experimental tiny model’s raw output is shown.
 *  Remove this early return once the checkpoint produces coherent text.
 */
const VOWELS = "aeiouyáàâãäåéèêëíìîïóòôõöúùûüýÿæœø";

function isVowel(ch) {
  return VOWELS.includes(ch.toLocaleLowerCase("pt-BR"));
}

export function isIllegible(text) {
  // Temporary bypass for experimental checkpoint — show raw output
  return false;

  const raw = String(text ?? "").replace(/\r\n/g, "\n").trim();
  if (!raw) return true;
  let letters = 0;
  let weird = 0;
  let vowels = 0;
  let spaces = 0;
  let replacement = 0;
  for (const ch of raw) {
    if (/\s/u.test(ch)) {
      spaces += 1;
      continue;
    }
    const code = ch.codePointAt(0) ?? 0;
    if (ch === "\uFFFD" || code < 32 || (code >= 0x7f && code <= 0x9f)) {
      weird += 1;
      if (ch === "\uFFFD") replacement += 1;
      continue;
    }
    if (/\p{Script=Latin}/u.test(ch)) {
      letters += 1;
      if (isVowel(ch)) vowels += 1;
      continue;
    }
    if (/\p{Nd}/u.test(ch) || /\p{P}/u.test(ch) || /\p{S}/u.test(ch)) continue;
    weird += 1;
  }
  const content = Math.max(1, raw.length - spaces);
  if (replacement > 0 || weird / content > 0.08) return true;
  if (letters === 0) return false;
  if (letters < 2) return true;
  const tokens = raw.split(/\s+/u).filter(Boolean);
  let wordish = 0;
  for (const tok of tokens) {
    const core = [...tok].filter((ch) => /\p{Script=Latin}/u.test(ch)).join("");
    if (core.length >= 2 && core.length <= 28 && [...core].some(isVowel)) wordish += 1;
  }
  const wordishRatio = tokens.length ? wordish / tokens.length : 0;
  if (letters >= 8 && vowels / letters < 0.22) return true;
  if (tokens.length >= 3 && wordishRatio < 0.45 && letters >= 8) return true;
  if (/[bcdfghjklmnpqrstvwxyz]{8,}/i.test(raw)) return true;
  return false;
}
