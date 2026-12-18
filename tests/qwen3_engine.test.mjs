import test from "node:test";
import assert from "node:assert/strict";
import {
  checkEngine, generateReply, getQwen3Status, isGenerationAllowed,
  Qwen3NotConfiguredError, Qwen3UnavailableError,
} from "../src/core/qwen3-engine.js";

test("Qwen3 stays unavailable when no server URL is configured", async () => {
  const oldConfig = globalThis.QWEN3_CONFIG;
  delete globalThis.QWEN3_CONFIG;
  try {
    const status = await checkEngine();
    assert.equal(status.configured, false);
    assert.equal(status.generation_enabled, false);
    await assert.rejects(
      () => generateReply([{ role: "user", content: "Olá" }]),
      Qwen3NotConfiguredError,
    );
  } finally {
    if (oldConfig === undefined) delete globalThis.QWEN3_CONFIG;
    else globalThis.QWEN3_CONFIG = oldConfig;
  }
});

test("Qwen3 gateway health allows the configured main model without claiming benchmark approval", async () => {
  const oldConfig = globalThis.QWEN3_CONFIG;
  const oldFetch = globalThis.fetch;
  globalThis.QWEN3_CONFIG = { apiBaseUrl: "https://qwen3.example", requestTimeoutMs: 5000 };
  globalThis.fetch = async url => {
    assert.equal(String(url), "https://qwen3.example/health");
    return {
      ok: true,
      json: async () => ({
        ready: true, provider: "qwen3", model_id: "Qwen3-0.6B-Q4_K_M",
        generation_enabled: true, context_tokens: 1024, quantization: "Q4_K_M",
        experimental: true, quality_status: "not_project_benchmarked",
      }),
    };
  };
  try {
    const status = await checkEngine();
    assert.equal(status.ready, true);
    assert.equal(status.generation_enabled, true);
    assert.equal(status.experimental, true);
    assert.equal(status.quality_status, "not_project_benchmarked");
    assert.equal(isGenerationAllowed(status), true);
    assert.equal(getQwen3Status().model_id, "Qwen3-0.6B-Q4_K_M");
  } finally {
    globalThis.fetch = oldFetch;
    if (oldConfig === undefined) delete globalThis.QWEN3_CONFIG;
    else globalThis.QWEN3_CONFIG = oldConfig;
  }
});

test("Qwen3 waits for a cold server and does not enable generation on HTTP 503", async () => {
  const oldConfig = globalThis.QWEN3_CONFIG;
  const oldFetch = globalThis.fetch;
  globalThis.QWEN3_CONFIG = { apiBaseUrl: "https://qwen3.example" };
  globalThis.fetch = async () => ({
    ok: false, status: 503,
    json: async () => ({ ready: false, loading: true, provider: "qwen3", error: "loading" }),
  });
  try {
    const status = await checkEngine();
    assert.equal(status.ready, false);
    assert.equal(status.loading, true);
    assert.equal(status.generation_enabled, false);
    assert.equal(isGenerationAllowed(status), false);
  } finally {
    globalThis.fetch = oldFetch;
    if (oldConfig === undefined) delete globalThis.QWEN3_CONFIG;
    else globalThis.QWEN3_CONFIG = oldConfig;
  }
});

test("Qwen3 uses OpenAI-compatible chat completions, bounds generation and removes think blocks", async () => {
  const oldConfig = globalThis.QWEN3_CONFIG;
  const oldFetch = globalThis.fetch;
  const calls = [];
  globalThis.QWEN3_CONFIG = {
    apiBaseUrl: "https://qwen3.example/api",
    requestTimeoutMs: 5000,
    model: "Qwen3-0.6B-Q4_K_M",
  };
  globalThis.fetch = async (url, options = {}) => {
    calls.push({ url: String(url), options });
    if (String(url).endsWith("/health")) {
      return {
        ok: true,
        json: async () => ({
          ready: true, provider: "qwen3", model_id: "Qwen3-0.6B-Q4_K_M",
          generation_enabled: true, context_tokens: 1024, quantization: "Q4_K_M",
          experimental: true, quality_status: "not_project_benchmarked",
        }),
      };
    }
    return {
      ok: true,
      json: async () => ({
        choices: [{ message: { content: "<think>private reasoning</think>Olá! Sou o Qwen3." } }],
      }),
    };
  };
  try {
    const answer = await generateReply(
      [{ role: "system", content: "/no_think Responda em português." }, { role: "user", content: "Olá" }],
      { max_new_tokens: 900, temperature: 0.7, top_k: 20, top_p: 0.8, repetition_penalty: 1.05 },
    );
    assert.equal(answer, "Olá! Sou o Qwen3.");
    const post = calls.find(call => call.url.endsWith("/v1/chat/completions"));
    assert.ok(post);
    const body = JSON.parse(post.options.body);
    assert.equal(body.model, "Qwen3-0.6B-Q4_K_M");
    assert.equal(body.max_tokens, 128);
    assert.equal(body.top_k, 20);
    assert.equal(body.top_p, 0.8);
    assert.deepEqual(body.chat_template_kwargs, { enable_thinking: false });
    assert.equal(body.stream, false);
    assert.equal(calls.filter(call => call.url.endsWith("/health")).length, 1);
  } finally {
    globalThis.fetch = oldFetch;
    if (oldConfig === undefined) delete globalThis.QWEN3_CONFIG;
    else globalThis.QWEN3_CONFIG = oldConfig;
  }
});

test("Qwen3 rejects malformed non-JSON API responses", async () => {
  const oldConfig = globalThis.QWEN3_CONFIG;
  const oldFetch = globalThis.fetch;
  globalThis.QWEN3_CONFIG = { apiBaseUrl: "https://qwen3.example" };
  globalThis.fetch = async () => ({ ok: true, json: async () => ({ ready: false, provider: "other" }) });
  try {
    const status = await checkEngine();
    assert.equal(status.ready, false);
    assert.equal(status.generation_enabled, false);
    await assert.rejects(() => generateReply([{ role: "user", content: "Olá" }]), Qwen3UnavailableError);
  } finally {
    globalThis.fetch = oldFetch;
    if (oldConfig === undefined) delete globalThis.QWEN3_CONFIG;
    else globalThis.QWEN3_CONFIG = oldConfig;
  }
});


test("Qwen3 retries a busy slot with the same request ID and avoids a second health probe", async () => {
  const oldConfig = globalThis.QWEN3_CONFIG;
  const oldFetch = globalThis.fetch;
  const calls = [];
  let postCount = 0;
  globalThis.QWEN3_CONFIG = { apiBaseUrl: "https://qwen3.example", requestTimeoutMs: 5000 };
  globalThis.fetch = async (url, options = {}) => {
    calls.push({ url: String(url), options });
    if (String(url).endsWith("/v1/chat/completions")) {
      postCount += 1;
      if (postCount === 1) {
        return {
          ok: false,
          status: 429,
          headers: { get: name => name === "Retry-After" ? "1" : null },
          json: async () => ({ error: "model_busy", message: "busy" }),
        };
      }
      return {
        ok: true,
        headers: { get: () => null },
        json: async () => ({ choices: [{ message: { content: "Resposta concluída." } }] }),
      };
    }
    throw new Error("skipHealthCheck should avoid a health request");
  };
  try {
    const answer = await generateReply(
      [{ role: "user", content: "Olá" }],
      { skipHealthCheck: true, requestId: "same-chat-turn-1" },
    );
    assert.equal(answer, "Resposta concluída.");
    const posts = calls.filter(call => call.url.endsWith("/v1/chat/completions"));
    assert.equal(posts.length, 2);
    assert.equal(posts[0].options.headers["X-Request-ID"], "same-chat-turn-1");
    assert.equal(posts[1].options.headers["X-Request-ID"], "same-chat-turn-1");
    assert.equal(calls.filter(call => call.url.endsWith("/health")).length, 0);
  } finally {
    globalThis.fetch = oldFetch;
    if (oldConfig === undefined) delete globalThis.QWEN3_CONFIG;
    else globalThis.QWEN3_CONFIG = oldConfig;
  }
});

test("Qwen3 converts Safari Load failed into a recoverable Portuguese message", async () => {
  const oldConfig = globalThis.QWEN3_CONFIG;
  const oldFetch = globalThis.fetch;
  globalThis.QWEN3_CONFIG = { apiBaseUrl: "https://qwen3.example", requestTimeoutMs: 5000 };
  globalThis.fetch = async () => { throw new TypeError("Load failed"); };
  try {
    await assert.rejects(
      () => generateReply([{ role: "user", content: "Oi" }], { skipHealthCheck: true, requestId: "retry-safe-1" }),
      error => error instanceof Qwen3UnavailableError
        && error.code === "network"
        && error.message.includes("tentar novamente")
        && !error.message.includes("Load failed"),
    );
  } finally {
    globalThis.fetch = oldFetch;
    if (oldConfig === undefined) delete globalThis.QWEN3_CONFIG;
    else globalThis.QWEN3_CONFIG = oldConfig;
  }
});
