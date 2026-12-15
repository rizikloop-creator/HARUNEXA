// Configuração pública do runtime da HARUNEXA.
// Defina apiBaseUrl com a origem HTTPS que hospeda o training/serve.py
// Nunca coloque chaves de API, tokens ou credenciais neste arquivo do navegador.
// Serviço Render ativo para health/diagnóstico. A geração continua bloqueada até aprovação de qualidade.
globalThis.HARUNEXA_CONFIG = Object.freeze({
  apiBaseUrl: "https://harunexa-rizik-api-gmnc.onrender.com",
  requestTimeoutMs: 90000,
});
