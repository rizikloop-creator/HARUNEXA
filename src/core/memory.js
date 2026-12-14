const DEFAULT_KEY = "harunexa.long_memory.v1";
const MAX_ITEMS = 150;
const MAX_TEXT = 2000;
function normalize(value) {
  return String(value ?? "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
}
function validItem(item) {
  return item && typeof item.id === "string" && typeof item.content === "string"
    && item.content.length > 0 && typeof item.createdAt === "string";
}
export class MemoryStore {
  constructor(storage = globalThis.localStorage, key = DEFAULT_KEY) {
    if (!storage || typeof storage.getItem !== "function" || typeof storage.setItem !== "function") {
      throw new TypeError("MemoryStore requires a Storage-compatible object");
    }
    this.storage = storage; this.key = key;
  }
  list() {
    try {
      const parsed = JSON.parse(this.storage.getItem(this.key) || "[]");
      return Array.isArray(parsed) ? parsed.filter(validItem).slice(-MAX_ITEMS) : [];
    } catch { return []; }
  }
  remember(content, { tags = [] } = {}) {
    if (typeof content !== "string" || !content.trim()) throw new TypeError("memory content must be non-empty text");
    const clean = content.trim().slice(0, MAX_TEXT);
    const safeTags = Array.isArray(tags)
      ? [...new Set(tags.filter(tag => typeof tag === "string").map(tag => tag.trim().slice(0, 32)).filter(Boolean))].slice(0, 8)
      : [];
    const id = globalThis.crypto?.randomUUID?.() || ("mem-" + Date.now() + "-" + Math.random().toString(16).slice(2, 8));
    const item = { id, content: clean, tags: safeTags, createdAt: new Date().toISOString() };
    this.storage.setItem(this.key, JSON.stringify([...this.list(), item].slice(-MAX_ITEMS)));
    return item;
  }
  recall(query, { limit = 4 } = {}) {
    const terms = [...new Set(normalize(query).split(/[^\p{L}\p{N}]+/u).filter(term => term.length > 2))];
    return this.list().map((item, index) => {
      const haystack = normalize(item.content + " " + (item.tags || []).join(" "));
      const score = terms.length ? terms.reduce((sum, term) => sum + (haystack.includes(term) ? 1 : 0), 0) : 0;
      return { item, score, index };
    }).filter(row => !terms.length || row.score > 0)
      .sort((a, b) => b.score - a.score || b.index - a.index)
      .slice(0, Math.max(1, Math.min(10, limit))).map(row => row.item);
  }
  forget(id) {
    const before = this.list(), after = before.filter(item => item.id !== id);
    this.storage.setItem(this.key, JSON.stringify(after));
    return after.length !== before.length;
  }
  clear() { this.storage.removeItem(this.key); }
}
