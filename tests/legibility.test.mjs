import assert from "node:assert/strict";
import test from "node:test";
import { isIllegible } from "../src/core/legibility.js";

test("bars the experimental checkpoint garbage", () => {
  assert.equal(isIllegible("aer c\neemccmrc\uFFFDemoclgrae\uFFFDcieenermalffmmat"), true);
  assert.equal(isIllegible("cin\uFFFDnsesvr e tlermlerus\uFFFDnd"), true);
  assert.equal(isIllegible("bcdfghjklmnpqrstvwxyz sem vogal nenhuma"), true);
});

test("keeps ordinary Portuguese and short answers", () => {
  assert.equal(isIllegible("Olá. Eu sou a HARUNEXA, um modelo próprio ainda experimental."), false);
  assert.equal(isIllegible("Sim."), false);
  assert.equal(isIllegible("Não sei responder isso com segurança."), false);
  assert.equal(isIllegible("42"), false);
  assert.equal(isIllegible(""), true);
});
