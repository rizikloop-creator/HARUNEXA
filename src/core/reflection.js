/** Deterministic output checks; not a semantic or factuality verifier. */
export function reviewDraft(draft, userPrompt = "") {
  const text = typeof draft === "string" ? draft.trim() : "";
  const warnings = [];
  if (!text) return { acceptable: false, warnings: ["empty-response"], characters: 0, repeatedSentenceRatio: 0 };
  if (text.length > 12000) warnings.push("response-too-long");
  const sentences = text.split(/[.!?…]+/).map(value => value.trim().toLocaleLowerCase("pt-BR")).filter(value => value.length > 12);
  const unique = new Set(sentences);
  const repeatedSentenceRatio = sentences.length ? 1 - unique.size / sentences.length : 0;
  if (repeatedSentenceRatio > 0.25) warnings.push("repeated-sentences");
  const normalizedPrompt = String(userPrompt).trim().toLocaleLowerCase("pt-BR");
  if (normalizedPrompt && text.toLocaleLowerCase("pt-BR") === normalizedPrompt) warnings.push("echoed-prompt");
  const suspicious = ["as an ai language model", "como modelo de linguagem da openai"];
  if (suspicious.some(marker => text.toLocaleLowerCase("pt-BR").includes(marker))) warnings.push("identity-mismatch");
  return {
    acceptable: true, warnings, characters: text.length,
    words: text.split(/\s+/).filter(Boolean).length,
    repeatedSentenceRatio: Number(repeatedSentenceRatio.toFixed(3)),
    semanticVerification: false, factualityVerification: false,
  };
}
