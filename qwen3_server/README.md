# Qwen3 server — HARUNEXA web chat

This service hosts the Qwen3 model used by the main HARUNEXA website. The first Q2_K trial loaded successfully and returned HTTP 200, but a real Portuguese response contained unreadable symbols. That quantization was rejected by the quality gate and replaced by Q4_K_M.

## Current model experiment

- Base model: Qwen/Qwen3-0.6B
- GGUF conversion: lmstudio-community/Qwen3-0.6B-GGUF
- File: `Qwen3-0.6B-Q4_K_M.gguf`
- File size: 484 MB
- SHA-256 pinned in the Dockerfile: `cd47557a67d7e8f2891d98b5e1dbf2988544569fdf4f1bdb30e92b71aa61b548`
- License shown on the community model card: Apache-2.0
- Runtime: llama.cpp server, OpenAI-compatible `/v1/chat/completions`
- Initial context: 1,024 tokens; one inference slot; CPU only; 128 generated tokens maximum.
- Reasoning mode: explicitly disabled with llama.cpp `chat_template_kwargs.enable_thinking=false` so short replies are returned in `message.content` instead of exhausting the output budget in hidden reasoning.

The model card describes Q4_K_M as a balanced-quality quantization. Qwen3's default thinking mode is disabled for this first low-latency conversational deployment; a later reasoning mode can be added deliberately with its own output budget and UI handling. It is not the user's local Q8_0 model and cannot be assumed to match Q8_0 output quality. The 1,024-token context is the deployed setting, not the model's native maximum.

## Hosting constraints and acceptance

Render's free instance has 512 MB RAM and 0.1 shared CPU. Q4_K_M is 484 MB on disk, so this is a tight memory experiment. The model may fail to load or be evicted under inference. The health endpoint confirms load readiness, but the separate live-inference smoke must also pass: a real Portuguese instruction must return the requested marker. HTTP 200 with nonempty text alone is not a quality pass.

If the Q4_K_M instance exceeds the free-tier memory/latency limits or still returns unreadable text, stop the deployment as not fit for chat. Do not silently revert to Q2_K as a usable model. A larger 2 GB RAM/1 CPU instance may be necessary, but no paid resource may be created without explicit approval.

The service sleeps after inactivity on the free plan. The model file is baked into the image and SHA-256 checked during the build, avoiding runtime downloads and persistent-disk dependence. No prompt/response bodies are stored by the gateway.

## Browser and API behavior

- Public gateway: `/health` and `/v1/chat/completions`.
- llama.cpp binds to loopback on port 8081 and is not directly exposed.
- Browser CORS allows only `https://rizikloop-creator.github.io`.
- Gateway bounds request size, message count, text size, output length, per-IP request rate, and concurrent inference.
- CORS is not authentication. This is a limited personal prototype, not a production public inference API.
- The website keeps its current session/history and explicit-memory localStorage keys. This service does not store user conversations or memories.

## Next quality steps

1. Pass the live Portuguese smoke prompt and the project's separate human-reviewed benchmark.
2. Compare a fixed set of Portuguese tasks against the user's Qwen3 Q8_0 reference.
3. Only after that raise output length and context, one change at a time, while monitoring RAM, latency, repetition, grammar and coherence.
4. Keep the HARUNEXA model checkpoints and training pipeline separate; Qwen3 answers do not enter its training corpus automatically.

## Sources

- Qwen3 base model: https://huggingface.co/Qwen/Qwen3-0.6B
- Q4_K_M GGUF and SHA-256: https://huggingface.co/lmstudio-community/Qwen3-0.6B-GGUF/blob/main/Qwen3-0.6B-Q4_K_M.gguf
- Qwen3 llama.cpp instructions: https://github.com/QwenLM/Qwen3/blob/main/docs/source/run_locally/llama.cpp.md
- llama.cpp server: https://github.com/ggml-org/llama.cpp/tree/master/tools/server
- Render free service constraints: https://render.com/docs/free


## Deterministic simple-arithmetic tool

The website has a narrow deterministic calculator for short, explicit arithmetic expressions (addition, subtraction, multiplication, division and parentheses). It is a separate tool, not Qwen3 training and not proof that the model can reason mathematically. Broader explanations and word problems still go to Qwen3. The interface labels calculator answers as **CALCULADORA**, and the tool rejects ambiguous or unsupported expressions rather than guessing. The raw-model 12 + 13 probe remains visible as a warning in the live smoke workflow if it fails.


## Trusted calculator history entries

The interface labels deterministic arithmetic answers as **CALCULADORA**. These results are produced by the bounded arithmetic parser, not generated language, so explicitly tagged calculator entries bypass the experimental model's text-legibility heuristic. All Qwen3-generated replies continue through the existing legibility gate. Session/history and explicit-memory storage keys are unchanged.
