// Configuração pública do runtime da HARUNEXA.
// Defina apiBaseUrl com a origem HTTPS que hospeda o training/serve.py
// Nunca coloque chaves de API, tokens ou credenciais neste arquivo do navegador.
// Serviço experimental Render; o site indicará indisponibilidade até o deploy concluir.
globalThis.HARUNEXA_CONFIG = Object.freeze({
  apiBaseUrl: "https://harunexa-rizik-api-gmnc.onrender.com",
  requestTimeoutMs: 90000,
});
