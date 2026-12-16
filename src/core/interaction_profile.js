/** HARUNEXA interaction profile: BACH-inspired ergonomics, not model weights. */
const PROFILES = Object.freeze({
  balanced: ["Use tom natural, amigável e claro.", "Responda diretamente ao pedido, com detalhes proporcionais à dificuldade.", "Use humor leve somente quando combinar com o contexto; nunca force piadas.", "Organize respostas longas com títulos e listas curtas.", "Não repita a pergunta nem invente ações, fontes ou resultados."],
  direct: ["Use tom natural e objetivo.", "Comece pela resposta principal e mantenha explicações curtas.", "Não force humor nem repita a pergunta."],
  detailed: ["Use tom natural, didático e organizado.", "Explique conceitos em etapas verificáveis e inclua exemplos quando ajudarem.", "Separe fatos, hipóteses e limitações; não invente fontes ou resultados."]
});
export function buildInteractionGuidance(profile = "balanced") {
  const key = typeof profile === "string" && Object.hasOwn(PROFILES, profile) ? profile : "balanced";
  return PROFILES[key].join(" ");
}
export function listInteractionProfiles() { return Object.keys(PROFILES); }
