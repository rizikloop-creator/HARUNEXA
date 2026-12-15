/** Deterministic readability gate for the experimental byte checkpoint. Not a factuality check. */
const VOWELS = "aeiouyáàâãäåéèêëíìîïóòôõöúùûüýÿæœø";

function isVowel(ch) {
  return VOWELS.includes(ch.toLocaleLowerCase("pt-BR"));
}

export const ILLEGIBLE_NOTICE = "Resposta ocultada: o checkpoint gerou texto ilegível ou corrompido. O conteúdo bruto foi guardado apenas no diagnóstico.";

export function createAssistantHistoryEntry(text, at = new Date().toISOString()) {
  const rawOutput = String(text ?? "");
  if (isIllegible(rawOutput)) return { role: "assistant", content: ILLEGIBLE_NOTICE, diagnostic: true, rawOutput, at };
  return { role: "assistant", content: rawOutput.trim(), at };
}

export function isIllegible(text) {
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
