import test from "node:test";
import assert from "node:assert/strict";

import { MemoryStore } from "../src/core/memory.js";
import { KnowledgeStore } from "../src/core/knowledge.js";
import { TaskPlanner } from "../src/core/planner.js";
import { respondWithCognition } from "../src/core/orchestrator.js";
import { checkEngine } from "../src/core/engine.js";

function makeStorage() {
  const values = new Map();
  return {
    getItem: key => values.has(key) ? values.get(key) : null,
    setItem: (key, value) => values.set(key, String(value)),
    removeItem: key => values.delete(key),
  };
}

test("multi-turn cognition sends explicit memory, active plan and approved knowledge to HARUNEXA engine", async () => {
  const memoryStorage = makeStorage();
  const memory = new MemoryStore(memoryStorage);
  memory.remember(
    "O projeto usa exclusivamente um Transformer próprio e não deve substituir o núcleo por outro modelo.",
    { tags: ["projeto", "arquitetura"], source: "user-explicit" },
  );

  // A fresh store instance proves that explicit memory persists between sessions.
  const reopenedMemory = new MemoryStore(memoryStorage);
  assert.equal(reopenedMemory.list().length, 1);

  const planner = new TaskPlanner(makeStorage());
  const plan = planner.createPlan("Validar integração da HARUNEXA", [
    "Conectar o serviço do modelo próprio",
    "Avaliar conversas com histórico",
  ]);
  planner.updateStep(plan.id, 0, "in_progress");

  const knowledge = new KnowledgeStore(makeStorage());
  knowledge.add({
    id: "architecture-note-1",
    title: "Arquitetura do Transformer próprio",
    content: "A HARUNEXA usa atenção causal no Transformer decoder-only. O KV-cache deve reproduzir os logits do processamento completo.",
    source: "Nota técnica original revisada",
    url: "https://example.org/harunexa-architecture",
    license: "OWNED-ORIGINAL",
    rightsReviewedAt: "2026-12-14T12:00:00Z",
    status: "approved",
  });

  const oldConfig = globalThis.HARUNEXA_CONFIG;
  const oldFetch = globalThis.fetch;
  const calls = [];
  globalThis.HARUNEXA_CONFIG = {
    apiBaseUrl: "https://harunexa.example/api",
    requestTimeoutMs: 5000,
  };
  globalThis.fetch = async (url, options = {}) => {
    calls.push({ url: String(url), options });
    if (String(url).endsWith("/health")) return { ok: true, json: async () => ({ ready: true, provider: "own-model", quality_status: "conversation_validated", generation_enabled: true, experimental: false }) };
    const payload = JSON.parse(options.body);
    assert.equal(payload.messages[0].role, "system");
    return {
      ok: true,
      json: async () => ({
        response: "O núcleo próprio continua sendo o Transformer da HARUNEXA.",
        model_id: "harunexa-integration-test",
        checkpoint_step: 100,
      }),
    };
  };

  try {
    const history = [
      { role: "user", content: "Quero preservar a arquitetura independente." },
      { role: "assistant", content: "A arquitetura registrada usa um Transformer próprio." },
      { role: "user", content: "Como o KV-cache se encaixa no Transformer próprio?" },
    ];
    await checkEngine();
    const result = await respondWithCognition(
      history, reopenedMemory, planner,
      { maxHistoryChars: 5000, maxHistoryMessages: 10, max_new_tokens: 16 },
      knowledge,
    );

    assert.match(result.answer, /Transformer da HARUNEXA/);
    assert.deepEqual(result.retrievedSources.map(row => row.id), ["architecture-note-1"]);
    assert.equal(calls.length, 3);
    assert.equal(calls[0].url, "https://harunexa.example/api/health");
    assert.equal(calls[1].url, "https://harunexa.example/api/health");
    assert.equal(calls[2].url, "https://harunexa.example/api/generate");

    const sent = JSON.parse(calls[2].options.body).messages;
    assert.match(sent[0].content, /Transformer próprio/);
    assert.match(sent[0].content, /Validar integração da HARUNEXA/);
    assert.match(sent[0].content, /FONTE:architecture-note-1/);
    assert.deepEqual(sent.slice(-3).map(row => row.role), ["user", "assistant", "user"]);
    assert.equal(reopenedMemory.list().length, 1, "conversation turns must not silently become saved memories");
  } finally {
    globalThis.fetch = oldFetch;
    if (oldConfig === undefined) delete globalThis.HARUNEXA_CONFIG;
    else globalThis.HARUNEXA_CONFIG = oldConfig;
  }
});
