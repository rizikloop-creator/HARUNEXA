import test from "node:test";
import assert from "node:assert/strict";

import { MemoryStore } from "../src/core/memory.js";
import { TaskPlanner } from "../src/core/planner.js";
import { KnowledgeStore } from "../src/core/knowledge.js";
import { respondWithCognition } from "../src/core/orchestrator.js";
import { checkEngine } from "../src/core/engine.js";

function memoryStorage() {
  const values = new Map();
  return {
    getItem: key => values.has(key) ? values.get(key) : null,
    setItem: (key, value) => values.set(key, String(value)),
    removeItem: key => values.delete(key),
  };
}

test("multi-turn cognition forwards explicit memory, active plan and approved evidence to the own model", async () => {
  const previousConfig = globalThis.HARUNEXA_CONFIG;
  const previousFetch = globalThis.fetch;
  let requestBody = null;
  globalThis.HARUNEXA_CONFIG = {
    apiBaseUrl: "https://harunexa.test/api",
    requestTimeoutMs: 5000,
  };
  globalThis.fetch = async (url, options = {}) => {
    if (String(url).endsWith("/health")) return { ok: true, json: async () => ({ ready: true, provider: "own-model", quality_status: "conversation_validated", generation_enabled: true, experimental: false }) };
    assert.equal(String(url), "https://harunexa.test/api/generate");
    requestBody = JSON.parse(options.body);
    return {
      ok: true,
      json: async () => ({
        response: "A evidência confirma o ponto principal. [FONTE:manual-1]",
        model_id: "harunexa-test",
        checkpoint_step: 120,
      }),
    };
  };

  try {
    const memory = new MemoryStore(memoryStorage());
    memory.remember("O projeto usa um Transformer próprio e não deve trocar por API externa.");
    const planner = new TaskPlanner(memoryStorage());
    planner.createPlan("Validar a integração do modelo", [
      "Conferir o checkpoint",
      "Testar a conversa HTTP",
    ]);
    const knowledge = new KnowledgeStore(memoryStorage());
    knowledge.add({
      id: "manual-1",
      title: "Atenção causal",
      content: "A atenção causal impede que uma posição consulte tokens futuros.",
      source: "Nota técnica própria revisada",
      url: "https://example.org/attention",
      license: "CC0-1.0",
      rightsReviewedAt: "2026-12-14T12:00:00Z",
      status: "approved",
    });

    const history = [
      { role: "user", content: "Estamos validando a arquitetura própria." },
      { role: "assistant", content: "A arquitetura usa um Transformer causal." },
      { role: "user", content: "O que a memória registra sobre o Transformer próprio e o que a nota diz sobre atenção causal?" },
    ];
    await checkEngine();
    const result = await respondWithCognition(
      history, memory, planner,
      { max_new_tokens: 24, temperature: 0.2, top_k: 20 },
      knowledge,
    );

    assert.ok(requestBody);
    assert.equal(requestBody.messages.at(-1).content, history.at(-1).content);
    const system = requestBody.messages[0].content;
    assert.match(system, /Transformer próprio/);
    assert.match(system, /Validar a integração do modelo/);
    assert.match(system, /Atenção causal/);
    assert.match(system, /FONTE:manual-1/);
    assert.equal(result.answer.includes("FONTE:manual-1"), true);
    assert.equal(result.retrievedSources[0].id, "manual-1");
    assert.equal(result.review.semanticVerification, false);
    assert.equal(result.review.factualityVerification, false);
  } finally {
    if (previousConfig === undefined) delete globalThis.HARUNEXA_CONFIG;
    else globalThis.HARUNEXA_CONFIG = previousConfig;
    globalThis.fetch = previousFetch;
  }
});

test("simple arithmetic is resolved by the deterministic calculator without calling Qwen3", async () => {
  let generatorCalled = false;
  const history = [{ role: "user", content: "Quanto é 12 + 13? Responda apenas com o número." }];
  const result = await respondWithCognition(
    history, null, null, {}, null,
    async () => { generatorCalled = true; return "15"; },
  );
  assert.equal(result.answer, "25");
  assert.equal(result.toolUsed, "calculator");
  assert.equal(result.modelMessages, 0);
  assert.equal(generatorCalled, false);
});

test("broader arithmetic explanations remain with Qwen3", async () => {
  let generatorCalled = false;
  const history = [{ role: "user", content: "Explique como calcular 12 + 13." }];
  const result = await respondWithCognition(
    history, null, null, {}, null,
    async messages => {
      generatorCalled = true;
      assert.equal(messages.at(-1).content, history[0].content);
      return "Some 12 com 13: o resultado é 25.";
    },
  );
  assert.equal(generatorCalled, true);
  assert.equal(result.answer, "Some 12 com 13: o resultado é 25.");
  assert.equal(result.toolUsed, "qwen3");
});
