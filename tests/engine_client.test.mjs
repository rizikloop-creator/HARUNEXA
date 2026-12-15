import test from "node:test";
import assert from "node:assert/strict";
import {
  checkEngine, generateReply, getEngineStatus, ModelNotConfiguredError,
} from "../src/core/engine.js";

test("engine never fabricates a local reply when no API is configured", async () => {
  const previous = globalThis.HARUNEXA_CONFIG;
  delete globalThis.HARUNEXA_CONFIG;
  try {
    assert.equal(getEngineStatus().configured, false);
    const status = await checkEngine();
    assert.equal(status.ready, false);
    await assert.rejects(
      () => generateReply([{ role: "user", content: "Olá" }]),
      ModelNotConfiguredError,
    );
  } finally {
    if (previous === undefined) delete globalThis.HARUNEXA_CONFIG;
    else globalThis.HARUNEXA_CONFIG = previous;
  }
});

test("experimental checkpoint is visible but browser generation is blocked", async () => {
  const oldConfig = globalThis.HARUNEXA_CONFIG;
  const oldFetch = globalThis.fetch;
  const calls = [];
  globalThis.HARUNEXA_CONFIG = { apiBaseUrl: "https://harunexa.example/api/" };
  globalThis.fetch = async (url) => {
    calls.push(String(url));
    return { ok: true, json: async () => ({
      ready: true, provider: "own-model", quality_status: "not_conversation_validated",
      experimental: true, generation_enabled: false, checkpoint_step: 120,
    }) };
  };
  try {
    const status = await checkEngine();
    assert.equal(status.ready, true);
    assert.equal(status.experimental, true);
    assert.equal(status.generation_enabled, false);
    await assert.rejects(
      () => generateReply([{ role: "user", content: "Olá" }]),
      /checkpoint está em modo experimental/,
    );
    assert.equal(calls.length, 2, "must perform health checks only and never call /generate for an experimental checkpoint");
  } finally {
    globalThis.fetch = oldFetch;
    if (oldConfig === undefined) delete globalThis.HARUNEXA_CONFIG;
    else globalThis.HARUNEXA_CONFIG = oldConfig;
  }
});

test("live experimental health without generation_enabled still calls the own model", async () => {
  const oldConfig = globalThis.HARUNEXA_CONFIG;
  const oldFetch = globalThis.fetch;
  const calls = [];
  globalThis.HARUNEXA_CONFIG = { apiBaseUrl: "https://harunexa.example/api/" };
  globalThis.fetch = async (url, options = {}) => {
    calls.push({ url: String(url), options });
    if (String(url).endsWith("/health")) {
      return { ok: true, json: async () => ({
        ready: true, provider: "own-model", quality_status: "not_conversation_validated",
        experimental: true, checkpoint_step: 120, model_id: "harunexa-gpt-vocab257-ctx64-step120",
      }) };
    }
    return { ok: true, json: async () => ({
      response: "texto", model_id: "harunexa-gpt-vocab257-ctx64-step120", checkpoint_step: 120,
      quality_status: "not_conversation_validated",
    }) };
  };
  try {
    const status = await checkEngine();
    assert.equal(status.ready, true);
    assert.equal(status.experimental, true);
    assert.equal(status.generation_enabled, true);
    const answer = await generateReply([{ role: "user", content: "Ola" }]);
    assert.equal(answer, "texto");
    assert.equal(calls.at(-1).url, "https://harunexa.example/api/generate");
  } finally {
    globalThis.fetch = oldFetch;
    if (oldConfig === undefined) delete globalThis.HARUNEXA_CONFIG;
    else globalThis.HARUNEXA_CONFIG = oldConfig;
  }
});

test("engine checks the native health endpoint and sends conversation to generate", async () => {
  const oldConfig = globalThis.HARUNEXA_CONFIG;
  const oldFetch = globalThis.fetch;
  const calls = [];
  globalThis.HARUNEXA_CONFIG = { apiBaseUrl: "https://harunexa.example/api/", requestTimeoutMs: 5000 };
  globalThis.fetch = async (url, options = {}) => {
    calls.push({ url: String(url), options });
    if (String(url).endsWith("/health")) {
      return { ok: true, json: async () => ({
        ready: true, provider: "own-model", model_id: "harunexa-test", checkpoint_step: 15000,
        quality_status: "conversation_validated", experimental: false, generation_enabled: true,
        checkpoint_sha256: "a".repeat(64), tokenizer_type: "fast-byte-bpe", context_tokens: 220, sft_steps: 120,
      }) };
    }
    return { ok: true, json: async () => ({
      response: "Resposta gerada pelo modelo próprio.", model_id: "harunexa-test", checkpoint_step: 15000,
    }) };
  };
  try {
    const status = await checkEngine();
    assert.equal(status.ready, true);
    assert.equal(status.model_id, "harunexa-test");
    assert.equal(status.sft_steps, 120);
    const answer = await generateReply([{ role: "user", content: "Olá" }], { max_new_tokens: 20 });
    assert.match(answer, /modelo próprio/);
    assert.equal(calls.length, 3);
    assert.equal(calls[0].url, "https://harunexa.example/api/health");
    assert.equal(calls[1].url, "https://harunexa.example/api/health");
    assert.equal(calls[2].url, "https://harunexa.example/api/generate");
    assert.deepEqual(JSON.parse(calls[2].options.body).messages, [{ role: "user", content: "Olá" }]);
  } finally {
    globalThis.fetch = oldFetch;
    if (oldConfig === undefined) delete globalThis.HARUNEXA_CONFIG;
    else globalThis.HARUNEXA_CONFIG = oldConfig;
  }
});
