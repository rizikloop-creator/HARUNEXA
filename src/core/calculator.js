const MAX_EXPRESSION_CHARS = 160;
const MAX_TOKENS = 48;
const MAX_ABS_VALUE = 1e12;

function normalizeText(value) {
  return String(value ?? "")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLocaleLowerCase("pt-BR")
    .trim();
}

function extractExpression(prompt) {
  let text = normalizeText(prompt);
  if (!text || text.length > 240) return null;

  const prefix = /^(?:quanto\s+(?:e|da)|qual\s+(?:e\s+)?o\s+resultado\s+de|resultado\s+de|calcule|calcular|calcula|resolva(?:\s+a\s+conta)?(?:\s+de)?|faca\s+a\s+conta\s+de)\s*/u;
  const hasPrefix = prefix.test(text);

  if (hasPrefix) {
    text = text.replace(prefix, "");
  } else if (!/^[\d\s()+*/.,-]+[?!.]*$/u.test(text)) {
    return null;
  }

  const questionIndex = text.indexOf("?");
  if (questionIndex >= 0) {
    const suffix = text.slice(questionIndex + 1).trim();
    const numberOnly = /^(?:(?:responda\s+)?(?:apenas\s+)?(?:com\s+)?(?:o\s+)?numero|so\s+(?:o\s+)?numero)[.!]*$/u;
    if (suffix && !numberOnly.test(suffix)) return null;
    text = text.slice(0, questionIndex);
  }

  text = text.trim().replace(/[.=]+$/u, "").trim();
  if (!text || text.length > MAX_EXPRESSION_CHARS || !/^[\d\s()+*/.,-]+$/u.test(text)) {
    return null;
  }
  return text;
}

function tokenize(expression) {
  const tokens = [];
  const pattern = /\s*(?:(\d+(?:[.,]\d+)?)|([()+\-*/]))/y;
  let position = 0;

  while (position < expression.length) {
    pattern.lastIndex = position;
    const match = pattern.exec(expression);
    if (!match) return null;
    position = pattern.lastIndex;

    if (match[1] !== undefined) {
      const value = Number(match[1].replace(",", "."));
      if (!Number.isFinite(value) || Math.abs(value) > MAX_ABS_VALUE) return null;
      tokens.push({ type: "number", value });
    } else {
      tokens.push({ type: match[2] });
    }
    if (tokens.length > MAX_TOKENS) return null;
  }
  return tokens.length ? tokens : null;
}

function parseTokens(tokens) {
  let cursor = 0;

  function parsePrimary() {
    const token = tokens[cursor];
    if (!token) throw new Error("unexpected-end");

    if (token.type === "+" || token.type === "-") {
      cursor += 1;
      const value = parsePrimary();
      return token.type === "-" ? -value : value;
    }
    if (token.type === "number") {
      cursor += 1;
      return token.value;
    }
    if (token.type === "(") {
      cursor += 1;
      const value = parseExpression();
      if (tokens[cursor]?.type !== ")") throw new Error("missing-close");
      cursor += 1;
      return value;
    }
    throw new Error("unexpected-token");
  }

  function parseTerm() {
    let value = parsePrimary();
    while (tokens[cursor]?.type === "*" || tokens[cursor]?.type === "/") {
      const operator = tokens[cursor++].type;
      const right = parsePrimary();
      if (operator === "/" && right === 0) throw new Error("division-by-zero");
      value = operator === "*" ? value * right : value / right;
      if (!Number.isFinite(value) || Math.abs(value) > MAX_ABS_VALUE) throw new Error("out-of-range");
    }
    return value;
  }

  function parseExpression() {
    let value = parseTerm();
    while (tokens[cursor]?.type === "+" || tokens[cursor]?.type === "-") {
      const operator = tokens[cursor++].type;
      const right = parseTerm();
      value = operator === "+" ? value + right : value - right;
      if (!Number.isFinite(value) || Math.abs(value) > MAX_ABS_VALUE) throw new Error("out-of-range");
    }
    return value;
  }

  const result = parseExpression();
  if (cursor !== tokens.length) throw new Error("trailing-token");
  return result;
}

/**
 * Evaluate only a short, explicitly mathematical arithmetic request.
 * This is a deterministic tool, not an LLM capability or general code evaluator.
 * Returns null for natural-language problems, invalid expressions or division by zero.
 */
export function calculateSimpleArithmetic(prompt) {
  const expression = extractExpression(prompt);
  if (!expression) return null;
  const tokens = tokenize(expression);
  if (!tokens) return null;

  let result;
  try {
    result = parseTokens(tokens);
  } catch {
    return null;
  }

  if (!Number.isFinite(result) || Math.abs(result) > MAX_ABS_VALUE) return null;
  const rounded = Number(result.toPrecision(12));
  const formatted = Object.is(rounded, -0) ? "0" : String(rounded);
  const normalizedPrompt = normalizeText(prompt);
  const numberOnly = /(?:apenas\s+(?:com\s+)?(?:o\s+)?numero|so\s+(?:o\s+)?numero)/u.test(normalizedPrompt);
  return numberOnly ? formatted : "O resultado é " + formatted + ".";
}
