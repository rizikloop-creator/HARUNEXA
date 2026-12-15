const state = { ready: false, generation_enabled: false, experimental: true, provider: "own-model", reason: "api-not-configured", data_authorization_type: null, vocab_size: null };

export class ModelNotConfiguredError extends Error {
  constructor(message = "Configure a URL da API própria da HARUNEXA em harunexa-config.js.") {
    super(message); this.name = "ModelNotConfiguredError";
  }
}
export class EngineUnavailableError extends Error {
  constructor(message = "O serviço do modelo próprio não está disponível.") {
    super(message); this.name = "EngineUnavailableError";
  }
}
export class EngineResponseError extends Error {
  constructor(message = "O serviço HARUNEXA retornou uma resposta inválida.") {
    super(message); this.name = "EngineResponseError";
  }
}
export function isGenerationAllowed(status) {
  return status?.configured === true && status?.ready === true
    && status?.generation_enabled === true
    && status?.quality_status === "conversation_validated"
    && status?.experimental === false;
}
function apiBaseUrl() {
  const raw = globalThis.HARUNEXA_CONFIG?.apiBaseUrl;
  return typeof raw === "string" ? raw.trim().replace(/\/+$/, "") : "";
}
function endpoint(path) {
  const base = apiBaseUrl();
  if (!base) throw new ModelNotConfiguredError();
  return new URL(path, base + "/").toString();
}
async function request(path, options = {}) {
  const timeoutMs = Number(globalThis.HARUNEXA_CONFIG?.requestTimeoutMs) || 90000;
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), Math.max(1000, timeoutMs));
  try {
    const response = await fetch(endpoint(path), {
      ...options, cache: "no-store", signal: controller.signal,
      headers: { Accept: "application/json", ...(options.headers || {}) },
    });
    let payload;
    try { payload = await response.json(); }
    catch { throw new EngineResponseError("A API não retornou JSON válido."); }
    if (!response.ok) {
      const message = typeof payload?.message === "string" ? payload.message : "HTTP " + response.status;
      throw new EngineResponseError(message);
    }
    return payload;
  } catch (error) {
    if (error instanceof ModelNotConfiguredError || error instanceof EngineResponseError) throw error;
    if (error?.name === "AbortError") throw new EngineUnavailableError("A geração excedeu o tempo limite.");
    throw new EngineUnavailableError(error?.message || undefined);
  } finally { clearTimeout(timer); }
}
export function getEngineStatus() {
  return Object.freeze({ ...state, configured: Boolean(apiBaseUrl()) });
}
export async function checkEngine() {
  if (!apiBaseUrl()) {
    Object.assign(state, { ready: false, generation_enabled: false, experimental: true, reason: "api-not-configured" });
    return getEngineStatus();
  }
  try {
    const payload = await request("health", { method: "GET" });
    if (payload?.ready !== true || payload?.provider !== "own-model") {
      throw new EngineResponseError("A API não confirmou que está usando o modelo próprio.");
    }
    Object.assign(state, {
      ready: true, reason: null, model_id: payload.model_id || null,
      checkpoint_step: payload.checkpoint_step ?? null,
      sft_steps: payload.sft_steps ?? 0,
      checkpoint_sha256: payload.checkpoint_sha256 || null,
      tokenizer_type: payload.tokenizer_type || null,
      context_tokens: payload.context_tokens ?? null, device: payload.device || null,
      data_authorization_type: payload.data_authorization_type || null,
      vocab_size: payload.vocab_size ?? null,
      quality_status: payload.quality_status || "not_independently_validated",
      experimental: payload.experimental === true || payload.quality_status !== "conversation_validated",
      // Fail closed: require explicit server approval and validated quality.
      generation_enabled: payload.generation_enabled === true
        && payload.quality_status === "conversation_validated"
        && payload.experimental === false,
    });
  } catch (error) { Object.assign(state, { ready: false, generation_enabled: false, experimental: true, reason: error.message || "engine-unavailable" }); }
  return getEngineStatus();
}
export async function generateReply(messages, options = {}) {
  if (!apiBaseUrl()) throw new ModelNotConfiguredError();
  // Re-check the live service immediately before every generation request.
  // Never trust stale UI/client state as authorization to generate.
  await checkEngine();
  if (!isGenerationAllowed(getEngineStatus())) {
    throw new EngineResponseError("Este checkpoint está em modo experimental e não está liberado para conversas.");
  }
  if (!Array.isArray(messages) || messages.length === 0) throw new EngineResponseError("A conversa está vazia.");
  const payload = await request("generate", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ messages, options }),
  });
  if (typeof payload?.response !== "string" || !payload.response.trim()) {
    throw new EngineResponseError("O modelo retornou uma resposta vazia.");
  }
  Object.assign(state, { ready: true, reason: null, model_id: payload.model_id || state.model_id,
    checkpoint_step: payload.checkpoint_step ?? state.checkpoint_step,
    sft_steps: payload.sft_steps ?? state.sft_steps ?? 0,
    quality_status: payload.quality_status || state.quality_status || "not_independently_validated",
    experimental: payload.experimental ?? state.experimental ?? true });
  return payload.response.trim();
}
