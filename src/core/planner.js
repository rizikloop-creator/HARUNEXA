const DEFAULT_KEY = "harunexa.plans.v1";
const STATUSES = new Set(["pending", "in_progress", "completed", "blocked"]);
export class TaskPlanner {
  constructor(storage = globalThis.localStorage, key = DEFAULT_KEY) {
    if (!storage || typeof storage.getItem !== "function" || typeof storage.setItem !== "function") {
      throw new TypeError("TaskPlanner requires a Storage-compatible object");
    }
    this.storage = storage; this.key = key;
  }
  list() {
    try {
      const rows = JSON.parse(this.storage.getItem(this.key) || "[]");
      if (!Array.isArray(rows)) return [];
      return rows.filter(plan => plan && typeof plan.id === "string" && typeof plan.goal === "string"
        && Array.isArray(plan.steps)).slice(-50);
    } catch { return []; }
  }
  createPlan(goal, steps) {
    if (typeof goal !== "string" || !goal.trim()) throw new TypeError("plan goal must be non-empty");
    if (!Array.isArray(steps) || steps.length < 1 || steps.length > 30
      || steps.some(step => typeof step !== "string" || !step.trim())) {
      throw new TypeError("a plan needs 1..30 non-empty step descriptions");
    }
    const now = new Date().toISOString();
    const plan = {
      id: globalThis.crypto?.randomUUID?.() || ("plan-" + Date.now() + "-" + Math.random().toString(16).slice(2, 8)),
      goal: goal.trim().slice(0, 500), status: "pending", createdAt: now, updatedAt: now,
      steps: steps.map((description, index) => ({
        index, description: description.trim().slice(0, 500), status: "pending",
      })),
    };
    this.storage.setItem(this.key, JSON.stringify([...this.list(), plan].slice(-50)));
    return plan;
  }
  updateStep(planId, stepIndex, status) {
    if (!STATUSES.has(status)) throw new TypeError("unsupported step status");
    const plans = this.list(), plan = plans.find(item => item.id === planId);
    if (!plan) throw new Error("plan not found");
    const step = plan.steps.find(item => item.index === stepIndex);
    if (!step) throw new Error("step not found");
    if (status === "in_progress") {
      if (plan.steps.some(item => item.index < stepIndex && item.status !== "completed")) {
        throw new Error("complete earlier steps before starting this step");
      }
      for (const other of plan.steps) if (other.status === "in_progress") other.status = "pending";
    }
    if (status === "completed" && plan.steps.some(item => item.index < stepIndex && item.status !== "completed")) {
      throw new Error("complete earlier steps first");
    }
    step.status = status;
    plan.status = plan.steps.every(item => item.status === "completed") ? "completed"
      : plan.steps.some(item => item.status === "blocked") ? "blocked"
      : plan.steps.some(item => item.status === "in_progress") ? "in_progress" : "pending";
    plan.updatedAt = new Date().toISOString();
    this.storage.setItem(this.key, JSON.stringify(plans));
    return plan;
  }
  getActivePlan() { return this.list().find(plan => plan.status !== "completed") || null; }
  remove(planId) {
    const before = this.list(), after = before.filter(plan => plan.id !== planId);
    this.storage.setItem(this.key, JSON.stringify(after));
    return before.length !== after.length;
  }
}
