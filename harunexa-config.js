// Configuração pública do runtime da HARUNEXA.
// Defina apiBaseUrl com a origem HTTPS que hospeda o training/serve.py
// (exemplo: "https://seu-servidor.com" ou "http://127.0.0.1:8765" em desenvolvimento local).
// Nunca coloque chaves de API, tokens ou credenciais neste arquivo do navegador.
// URL do serviço experimental Render. Até o primeiro deploy concluir, o site indicará que o endpoint está indisponível.
globalThis.HARUNEXA_CONFIG = Object.freeze({
  apiBaseUrl: "https://harunexa-rizik-api.onrender.com",
  requestTimeoutMs: 90000,
});
