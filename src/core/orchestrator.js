import { generateReply } from "./engine.js";
import { reviewDraft } from "./reflection.js";

const SYSTEM_IDENTITY = [
  "Você é HARUNEXA, um assistente de IA independente, com um modelo próprio.",
  "Responda em português brasileiro quando adequado. Siga o pedido do usuário.",
  "Diferencie fatos, hipóteses e incertezas. Não invente fontes, ações ou capacidades.",
  "Antes de responder, confira se a resposta atende ao pedido e se há contradições evidentes.",
  "Não apresente raciocínio interno privado; ofereça uma explicação resumida quando útil.",
].join(" ");

export function buildCognitiveMessages(history, memoryStore, planner) {
  const recent = Array.isArray(history) ? history.slice(-10) : [];
  const latestUser = [...recent].reverse().find(item => item.role === "user")?.content || "";
  const memories = memoryStore?.recall(latestUser, { limit: 3 }) || [];
  const activePlan = planner?.getActivePlan?.() || null;
  let context = SYSTEM_IDENTITY;
  if (memories.length) {
    context += "\nMemórias explícitas salvas pelo usuário (use apenas quando relevantes):\n"
      + memories.map(item => "- " + item.content).join("\n").slice(0, 1200);
  }
  if (activePlan) {
    const next = activePlan.steps.find(step => step.status !== "completed");
    context += "\nPlano ativo do usuário: " + activePlan.goal
      + ". Próxima etapa registrada: " + (next?.description || "nenhuma") + ".";
  }
  return [{ role: "system", content: context }, ...recent];
}

export async function respondWithCognition(history, memoryStore, planner, options = {}) {
  const messages = buildCognitiveMessages(history, memoryStore, planner);
  const prompt = [...history].reverse().find(item => item.role === "user")?.content || "";
  const answer = await generateReply(messages, options);
  return { answer, review: reviewDraft(answer, prompt), modelMessages: messages.length };
}
