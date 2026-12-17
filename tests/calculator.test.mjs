import test from "node:test";
import assert from "node:assert/strict";
import { calculateSimpleArithmetic } from "../src/core/calculator.js";

test("calculates common Portuguese arithmetic questions exactly", () => {
  assert.equal(calculateSimpleArithmetic("Quanto é 12 + 13?"), "O resultado é 25.");
  assert.equal(calculateSimpleArithmetic("calcule (12 + 13) / 5"), "O resultado é 5.");
  assert.equal(calculateSimpleArithmetic("Quanto dá 8 * 7?"), "O resultado é 56.");
  assert.equal(calculateSimpleArithmetic("Quanto é 3,5 + 0,5?"), "O resultado é 4.");
});

test("honors a number-only response request", () => {
  assert.equal(
    calculateSimpleArithmetic("Quanto é 12 + 13? Responda apenas com o número."),
    "25",
  );
  assert.equal(calculateSimpleArithmetic("12 * 4"), "O resultado é 48.");
});

test("does not parse ordinary explanations or broader math problems", () => {
  assert.equal(calculateSimpleArithmetic("Explique como somar 12 + 13."), null);
  assert.equal(calculateSimpleArithmetic("Quanto é 12 + 13? Explique passo a passo."), null);
  assert.equal(calculateSimpleArithmetic("Qual é a raiz quadrada de 144?"), null);
});

test("rejects division by zero, malformed expressions and excessive input", () => {
  assert.equal(calculateSimpleArithmetic("Quanto é 12 / 0?"), null);
  assert.equal(calculateSimpleArithmetic("Quanto é (12 + 3?"), null);
  assert.equal(calculateSimpleArithmetic("Quanto é " + "9".repeat(240) + " + 1?"), null);
});
