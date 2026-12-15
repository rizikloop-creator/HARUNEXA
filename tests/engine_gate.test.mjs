import test from "node:test";
import assert from "node:assert/strict";
import { isGenerationAllowed } from "../src/core/engine.js";
import { createAssistantHistoryEntry, ILLEGIBLE_NOTICE } from "../src/core/legibility.js";

const approved = {
  configured: true,
  ready: true,
  generation_enabled: true,
  quality_status: "conversation_validated",
  experimental: false,
};

test("generation requires explicit server approval and validated quality", () => {
  assert.equal(isGenerationAllowed(approved), true);
  assert.equal(isGenerationAllowed({ ...approved, generation_enabled: undefined }), false);
  assert.equal(isGenerationAllowed({ ...approved, generation_enabled: false }), false);
  assert.equal(isGenerationAllowed({ ...approved, quality_status: "not_conversation_validated" }), false);
  assert.equal(isGenerationAllowed({ ...approved, experimental: true }), false);
  assert.equal(isGenerationAllowed({ ...approved, ready: false }), false);
  assert.equal(isGenerationAllowed({ ...approved, configured: false }), false);
});

test("illegible generation is stored as a diagnostic, never normal assistant text", () => {
  const raw = "aaa\uFFFDfmcdidrienoaa";
  const entry = createAssistantHistoryEntry(raw, "2026-12-15T00:00:00.000Z");
  assert.equal(entry.role, "assistant");
  assert.equal(entry.diagnostic, true);
  assert.equal(entry.content, ILLEGIBLE_NOTICE);
  assert.equal(entry.rawOutput, raw);
  assert.notEqual(entry.content, raw);
});

test("legible generation is preserved as an ordinary assistant answer", () => {
  const entry = createAssistantHistoryEntry("Olá! Como posso ajudar?", "2026-12-15T00:00:00.000Z");
  assert.equal(entry.diagnostic, undefined);
  assert.equal(entry.content, "Olá! Como posso ajudar?");
  assert.equal(entry.rawOutput, undefined);
});
