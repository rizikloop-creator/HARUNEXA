const state = {
  configured: false,
  ready: false,
  loading: false,
  generation_enabled: false,
  experimental: true,
  provider: "harunexu",
  model_id: "HARUNEXU",
  reason: "api-not-configured",
};

export class Qwen3NotConfiguredError extends Error {
  constructor(message = "Configure o servidor HARUNEXU em qwen3-config.js.") {
    super(message); this.name = "Qwen3NotConfiguredError";
  }
}
export class Qwen3UnavailableError extends Error {
  constructor(message = "O servidor HARUNEXU não está disponível.", details = {}) {
    super(message);
    this.name = "Qwen3UnavailableError";
    this.code = details.code || null;
    this.retryAfterMs = Number.isFinite(details.retryAfterMs) ? details.retryAfterMs : null;
  }
}
export class Qwen3ResponseError extends Error {
  constructor(message = "O servidor HARUNEXU retornou uma resposta inválida.") {
    super(message); this.name = "Qwen3ResponseError";
  }
}

function baseUrl() {
  const raw = globalThis.QWEN3_CONFIG?.apiBaseUrl;
  return typeof raw === "string" ? raw.trim().replace(/\/+$/, "") : "";
}
function endpoint(path) {
  const base = baseUrl();
  if (!base) throw new Qwen3NotConfiguredError();
  return new URL(path, base + "/").toString();
}
function timeoutMs() {
  const configured = Number(globalThis.QWEN3_CONFIG?.requestTimeoutMs);
  return Number.isFinite(configured) ? Math.max(3000, Math.min(300000, configured)) : 240000;
}
async function request(path, options = {}, customTimeout = timeoutMs()) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), customTimeout);
  try {
    const response = await fetch(endpoint(path), {
      ...options,
      cache: "no-store",
      signal: controller.signal,
      headers: { Accept: "application/json", ...(options.headers || {}) },
    });
    let payload;
    try { payload = await response.json(); }
    catch { throw new Qwen3ResponseError("O servidor não retornou JSON válido (HTTP " + response.status + ")."); }
    if (!response.ok) {
      const message = typeof payload?.message === "string" ? payload.message
        : typeof payload?.error === "string" ? payload.error : "HTTP " + response.status;
      if (response.status === 429 && payload?.error === "model_busy") {
        const retryHeader = Number(response.headers.get("Retry-After") || 8);
        const retryAfterMs = Number.isFinite(retryHeader)
          ? Math.max(1000, Math.min(15000, retryHeader * 1000))
          : 8000;
        throw new Qwen3UnavailableError(
          "A HARUNEXU está concluindo outra resposta. Vou aguardar a vez da sua mensagem.",
          { code: "model_busy", retryAfterMs }
        );
      }
      if (response.status === 429 && payload?.error === "rate_limited") {
        const retryHeader = Number(response.headers.get("Retry-After") || 30);
        const retryAfterMs = Number.isFinite(retryHeader) ? retryHeader * 1000 : 30000;
        throw new Qwen3UnavailableError(
          "O servidor recebeu muitas mensagens em pouco tempo. Aguarde antes de tentar novamente.",
          { code: "rate_limited", retryAfterMs }
        );
      }
      if (response.status === 503 || response.status === 502 || response.status === 504) {
        throw new Qwen3UnavailableError(message, { code: payload?.error || "server_unavailable" });
      }
      throw new Qwen3ResponseError(message);
    }
    return payload;
  } catch (error) {
    if (error instanceof Qwen3NotConfiguredError || error instanceof Qwen3ResponseError || error instanceof Qwen3UnavailableError) throw error;
    if (error?.name === "AbortError") {
      throw new Qwen3UnavailableError(
        "A conexão demorou demais. Sua pergunta continua salva no histórico; toque em tentar novamente.",
        { code: "timeout" }
      );
    }
    if (error instanceof TypeError || /load failed|networkerror|failed to fetch/i.test(String(error?.message || ""))) {
      throw new Qwen3UnavailableError(
        "A conexão com o servidor foi interrompida. Sua pergunta continua salva no histórico; toque em tentar novamente.",
        { code: "network" }
      );
    }
    throw new Qwen3UnavailableError(
      "Não foi possível falar com o servidor agora. Sua pergunta continua salva; tente novamente.",
      { code: "network" }
    );
  } finally {
    clearTimeout(timer);
  }
}

export function getQwen3Status() {
  return Object.freeze({ ...state, configured: Boolean(baseUrl()) });
}

export function isGenerationAllowed(status) {
  return status?.configured === true
    && status?.ready === true
    && status?.generation_enabled === true
    && (status?.provider === "qwen3" || status?.provider === "harunexu");
}

export async function checkEngine() {
  if (!baseUrl()) {
    Object.assign(state, { ready: false, loading: false, generation_enabled: false, reason: "api-not-configured" });
    return getQwen3Status();
  }
  try {
    const payload = await request("health", { method: "GET" }, 12000);
    if (payload?.ready !== true || (payload?.provider !== "qwen3" && payload?.provider !== "harunexu")) {
      Object.assign(state, {
        ready: false, loading: payload?.loading === true,
        generation_enabled: false,
        reason: payload?.error || "model-not-ready",
        model_id: payload?.model_id || state.model_id,
        context_tokens: payload?.context_tokens ?? null,
      });
      return getQwen3Status();
    }
    Object.assign(state, {
      ready: true, loading: false, generation_enabled: payload.generation_enabled === true,
      experimental: true, reason: null,
      provider: payload.provider,
      model_id: payload.model_id || "HARUNEXU",
      quantization: payload.quantization || "unknown",
      context_tokens: payload.context_tokens ?? null,
      max_output_tokens: payload.max_output_tokens ?? null,
      device: payload.device || "cpu",
      backend: payload.backend || "llama.cpp",
      quality_status: payload.quality_status || "not_project_benchmarked",
      model_source: null,
    });
  } catch (error) {
    Object.assign(state, {
      ready: false,
      loading: error instanceof Qwen3UnavailableError,
      generation_enabled: false,
      reason: error.message || "server-unavailable",
    });
  }
  return getQwen3Status();
}

export async function generateReply(messages, options = {}) {
  if (!baseUrl()) throw new Qwen3NotConfiguredError();
  if (options.skipHealthCheck !== true) {
    const health = await checkEngine();
    if (!isGenerationAllowed(health)) {
      throw new Qwen3UnavailableError(health.reason || "O modelo HARUNEXU ainda está carregando.");
    }
  }
  if (!Array.isArray(messages) || messages.length === 0) {
    throw new Qwen3ResponseError("A conversa está vazia.");
  }

  const requestedTokens = Number(options.max_new_tokens ?? options.max_tokens ?? 96);
  const payload = {
    model: state.model_id || globalThis.QWEN3_CONFIG?.model || "HARUNEXU",
    messages,
    max_tokens: Math.max(1, Math.min(128, Number.isFinite(requestedTokens) ? Math.floor(requestedTokens) : 96)),
    temperature: Math.max(0.1, Math.min(1.1, Number(options.temperature ?? 0.7))),
    top_p: Math.max(0.1, Math.min(1, Number(options.top_p ?? 0.8))),
    top_k: Math.max(1, Math.min(40, Math.floor(Number(options.top_k ?? 20)))),
    repeat_penalty: Math.max(1, Math.min(1.3, Number(options.repetition_penalty ?? 1.05))),
    chat_template_kwargs: { enable_thinking: false },
    stream: false,
  };

  const requestId = typeof options.requestId === "string" && options.requestId.trim()
    ? options.requestId.trim()
    : (globalThis.crypto?.randomUUID?.() || "hrx-" + Date.now() + "-" + Math.random().toString(16).slice(2));
  let result;
  for (let attempt = 0; attempt < 20; attempt += 1) {
    try {
      result = await request("v1/chat/completions", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-Request-ID": requestId,
        },
        body: JSON.stringify(payload),
      }, timeoutMs());
      break;
    } catch (error) {
      if (!(error instanceof Qwen3UnavailableError) || error.code !== "model_busy" || attempt === 19) {
        throw error;
      }
      const waitMs = error.retryAfterMs ?? 8000;
      await new Promise(resolve => setTimeout(resolve, waitMs));
    }
  }

  let text = result?.choices?.[0]?.message?.content;
  if (Array.isArray(text)) {
    text = text.map(part => typeof part?.text === "string" ? part.text : "").join("");
  }
  if (typeof text !== "string" || !text.trim()) {
    throw new Qwen3ResponseError("A HARUNEXU respondeu sem conteúdo de texto.");
  }
  // Clean any internal markers.
  text = text.replace(/<think>[\s\S]*?<\/think>/gi, "").replace(/<\|im_end\|>|<\|endoftext\|>/g, "").trim();
  if (!text) throw new Qwen3ResponseError("A HARUNEXU não produziu resposta visível.");
  return text;
}
