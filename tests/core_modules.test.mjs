import test from "node:test";
import assert from "node:assert/strict";
import { MemoryStore } from "../src/core/memory.js";
import { TaskPlanner } from "../src/core/planner.js";
import { reviewDraft } from "../src/core/reflection.js";
import { buildCognitiveMessages } from "../src/core/orchestrator.js";
import { KnowledgeStore } from "../src/core/knowledge.js";

function makeStorage() {
  const map = new Map();
  return {
    getItem: key => map.has(key) ? map.get(key) : null,
    setItem: (key, value) => map.set(key, String(value)),
    removeItem: key => map.delete(key),
  };
}

test("memory is explicitly saved, searchable and deletable", () => {
  const store = new MemoryStore(makeStorage());
  const item = store.remember("Prefiro respostas em português brasileiro.", { tags: ["idioma"] });
  assert.equal(store.list().length, 1);
  assert.equal(store.recall("português").length, 1);
  assert.equal(store.forget(item.id), true);
  assert.equal(store.list().length, 0);
});

test("memory bounds record length and ignores corrupt persistence", () => {
  const storage = makeStorage();
  const store = new MemoryStore(storage);
  store.remember("x".repeat(3000));
  assert.equal(store.list()[0].content.length, 2400);
  storage.setItem("corrupt", "{");
  assert.deepEqual(new MemoryStore(storage, "corrupt").list(), []);
});

test("planner enforces ordered step execution and persists state", () => {
  const storage = makeStorage();
  const planner = new TaskPlanner(storage);
  const plan = planner.createPlan("Integrar o cérebro", ["Conectar modelo", "Testar geração"]);
  assert.equal(planner.getActivePlan().id, plan.id);
  assert.throws(() => planner.updateStep(plan.id, 1, "in_progress"), /earlier steps/);
  planner.updateStep(plan.id, 0, "in_progress");
  planner.updateStep(plan.id, 0, "completed");
  planner.updateStep(plan.id, 1, "in_progress");
  planner.updateStep(plan.id, 1, "completed");
  assert.equal(planner.list()[0].status, "completed");
  assert.equal(planner.getActivePlan(), null);
});

test("reflection reports structural repetition without claiming factual verification", () => {
  const result = reviewDraft("A mesma frase está repetida aqui. A mesma frase está repetida aqui.");
  assert.ok(result.warnings.includes("repeated-sentences"));
  assert.equal(result.semanticVerification, false);
  assert.equal(reviewDraft("").acceptable, false);
});

test("orchestrator injects only explicitly saved relevant memory and active plan", () => {
  const memory = new MemoryStore(makeStorage());
  memory.remember("O objetivo é conectar o modelo próprio.");
  const planner = new TaskPlanner(makeStorage());
  planner.createPlan("Integrar o motor", ["Conectar checkpoint"]);
  const messages = buildCognitiveMessages([{ role: "user", content: "Como conectar o modelo?" }], memory, planner);
  assert.equal(messages[0].role, "system");
  assert.match(messages[0].content, /conectar o modelo próprio/i);
  assert.match(messages[0].content, /Integrar o motor/);
  assert.equal(messages[1].role, "user");
});

test("memory ranks relevant memories and ignores unrelated entries", () => {
  const store = new MemoryStore(makeStorage());
  store.remember("O projeto usa um Transformer próprio.", { tags: ["modelo"] });
  store.remember("A receita leva farinha e ovos.", { tags: ["cozinha"] });
  const found = store.recall("Transformer próprio", { limit: 2 });
  assert.equal(found[0].content, "O projeto usa um Transformer próprio.");
  assert.equal(found[0].matchedTerms, 2);
  assert.equal(found.length, 1);
});

test("knowledge retrieval accepts only approved records with provenance", () => {
  const store = new KnowledgeStore(makeStorage());
  assert.throws(() => store.add({ title: "Rascunho", content: "texto", source: "arquivo", status: "hold", license: "CC0", rightsReviewedAt: "2026-12-14" }), /approved/);
  assert.throws(() => store.add({ title: "Sem revisão", content: "texto", source: "arquivo", status: "approved" }), /verified license/);
  assert.throws(() => store.add({ title: "Fonte", content: "texto", source: "site", status: "approved", license: "CC0", rightsReviewedAt: "2026-12-14T12:00:00Z", url: "http://example.org" }), /HTTPS/);
  store.add({ id: "doc-1", title: "Guia de tokenização", content: "A tokenização em bytes preserva fallback UTF-8.", source: "Manual revisado", url: "https://example.org/guia", license: "CC0", rightsReviewedAt: "2026-12-14T12:00:00Z", status: "approved" });
  const results = store.search("tokenização bytes");
  assert.equal(results[0].id, "doc-1");
  assert.match(results[0].excerpt, /fallback UTF-8/);
  assert.equal(store.remove("doc-1"), true);
  assert.equal(store.search("tokenização").length, 0);
});

test("orchestrator includes approved source IDs and bounds conversation context", () => {
  const knowledge = new KnowledgeStore(makeStorage());
  knowledge.add({ id: "ref-a", title: "Atenção causal", content: "A atenção causal impede olhar tokens futuros.", source: "Nota técnica revisada", license: "CC-BY-4.0", rightsReviewedAt: "2026-12-14T12:00:00Z", status: "approved" });
  const history = [
    { role: "user", content: "mensagem antiga ".repeat(600) },
    { role: "assistant", content: "resposta antiga" },
    { role: "user", content: "Explique atenção causal" },
  ];
  const messages = buildCognitiveMessages(history, null, null, knowledge, { maxHistoryChars: 120 });
  assert.match(messages[0].content, /FONTE:ref-a/);
  assert.ok(messages.slice(1).reduce((sum, item) => sum + item.content.length, 0) <= 120);
  assert.equal(messages.at(-1).content, "Explique atenção causal");
});
