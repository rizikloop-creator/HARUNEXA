import test from "node:test";
import assert from "node:assert/strict";
import { MemoryStore } from "../src/core/memory.js";
import { TaskPlanner } from "../src/core/planner.js";
import { reviewDraft } from "../src/core/reflection.js";
import { buildCognitiveMessages } from "../src/core/orchestrator.js";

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
  assert.equal(store.list()[0].content.length, 2000);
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
