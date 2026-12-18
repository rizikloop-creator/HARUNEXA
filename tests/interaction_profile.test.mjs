import test from "node:test";
import assert from "node:assert/strict";
import { buildInteractionGuidance, listInteractionProfiles } from "../src/core/interaction_profile.js";
import { buildCognitiveMessages } from "../src/core/orchestrator.js";
test("profiles are allowlisted and deterministic", () => {
  assert.deepEqual(listInteractionProfiles(), ["balanced", "direct", "detailed"]);
  assert.match(buildInteractionGuidance("direct"), /objetivo/);
  assert.match(buildInteractionGuidance("unknown"), /amigável/);
  assert.equal(buildInteractionGuidance(), buildInteractionGuidance("balanced"));
  assert.equal(buildInteractionGuidance("balanced"), buildInteractionGuidance("balanced"));
});
test("BACH-inspired guidance reaches the own-model system prompt", () => {
  const messages = buildCognitiveMessages([{role:"user",content:"Explique o KV-cache."}], null, null, null, {interactionProfile:"detailed"});
  assert.match(messages[0].content, /didático e organizado/);
  assert.match(messages[0].content, /modelo próprio/);
  assert.equal(messages[1].content, "Explique o KV-cache.");
});
test("compact mode remains unchanged", () => {
  const messages = buildCognitiveMessages([{role:"user",content:"Oi"}], null, null, null, {compact:true,interactionProfile:"detailed"});
  assert.equal(messages[0].content, "Responda em português brasileiro, curto e direto.");
});
