// Public runtime configuration. Set apiBaseUrl to the HTTPS origin hosting training/serve.py.
// Never place API keys or private credentials in this browser file.
globalThis.HARUNEXA_CONFIG = Object.freeze({
  apiBaseUrl: "",
  requestTimeoutMs: 90000,
});
