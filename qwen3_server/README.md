# Qwen3 server — HARUNEXA web chat

This service is a small CPU-only Qwen3 deployment for the HARUNEXA website.

## Model used in the first free-tier experiment

- Source model family: Qwen/Qwen3-0.6B
- GGUF conversion: tensorblock/Qwen_Qwen3-0.6B-GGUF
- File: `Qwen3-0.6B-Q2_K.gguf`
- File size shown by the model host: 347 MB
- SHA-256 pinned in the Dockerfile: `d82888bc9ce32781a98e3bf5acd5472917a9ee075d41520698662bf353dcdb73`
- License shown on the model card: Apache-2.0
- Runtime: llama.cpp server, OpenAI-compatible `/v1/chat/completions`
- Initial context: 1,024 tokens; one inference slot; CPU only; 128 generated tokens maximum.

The original Qwen3-0.6B model card describes a 32,768-token context, but that is not the context configured here. The Render free instance has 512 MB RAM and shared CPU. Q2_K is deliberately used only to test whether this compact service can fit. It has more quantization loss than the Q4/Q5 variants and will not match the user's local Q8_0 model quality. Do not claim otherwise.

## Hosting limitations

Render's free web service sleeps after 15 minutes without traffic and can take about one minute to wake. Its filesystem is ephemeral, so the model file is embedded and SHA-256-checked during the Docker image build rather than downloaded into a runtime directory. No persistent disk is required for this immutable model file. The model is re-included in a new image whenever this Dockerfile is rebuilt.

The current Render free tier provides 512 MB RAM and only 0.1 CPU. If the model fails to load or inference is impractically slow, do not silently downgrade further. A larger paid compute plan or a different machine is required. Do not upgrade or create paid resources without the account owner's approval.

## Browser and API behavior

- Public gateway: `/health` and `/v1/chat/completions`.
- The actual llama.cpp server binds to loopback on port 8081 and is not directly exposed.
- Browser CORS allows only `https://rizikloop-creator.github.io`.
- The gateway bounds request size, message count, text size, output length, per-IP rate, and concurrent inference.
- Prompt/response bodies are not written to disk or server logs.
- CORS is not authentication. This is a controlled personal prototype, not a production public inference API.

## Upgrade path

1. Verify stable model loading and one real Portuguese response on the free instance.
2. If resource use allows, test Q3_K_M and Q4_K_M with the same sealed prompt set and compare quality/latency.
3. Move to a 2 GB RAM/1 CPU compute plan (paid) before attempting Q4/Q5 or larger context; do not assume the current 512 MB service can load those variants.
4. Raise context only after RAM measurements and quality testing.
5. Add server-side durable chat storage only after deciding on retention and privacy. The website's existing localStorage sessions and explicit memories remain unchanged in this phase.

## Sources

- Qwen3 model: https://huggingface.co/Qwen/Qwen3-0.6B
- GGUF model and quantization variants: https://huggingface.co/tensorblock/Qwen_Qwen3-0.6B-GGUF
- Qwen3 llama.cpp instructions: https://github.com/QwenLM/Qwen3/blob/main/docs/source/run_locally/llama.cpp.md
- llama.cpp server: https://github.com/ggml-org/llama.cpp/tree/master/tools/server
- Render free service constraints: https://render.com/docs/free
