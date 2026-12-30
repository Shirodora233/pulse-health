import type {
  ActionCardData,
  AuthUser,
  ChatMessageItem,
  FitnessDailyResponse,
  FoodDailyResponse,
  Locale,
  MemoryItem,
  OverviewResponse,
  SleepDailyResponse,
  UserProfileResponse,
} from "./types";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? "/api/v1";

export interface SSECallbacks {
  onTextDelta: (delta: string) => void;
  onToolStatus?: (text: string) => void;
  onActionCard: (card: ActionCardData) => void;
  onQuickReplies: (items: string[]) => void;
  onDone: () => void;
}

export class PulseApiClient {
  private token: string | null = null;
  private locale: Locale = "zh-CN";

  setToken(token: string | null) {
    this.token = token;
  }

  setLocale(locale: Locale) {
    this.locale = locale;
  }

  private headers(extra: Record<string, string> = {}): Record<string, string> {
    const h: Record<string, string> = {
      "Accept-Language": this.locale,
      ...extra,
    };
    if (this.token) {
      h.Authorization = `Bearer ${this.token}`;
    }
    return h;
  }

  private async request<T>(path: string, init: RequestInit = {}): Promise<T> {
    const res = await fetch(`${API_BASE}${path}`, {
      ...init,
      headers: this.headers((init.headers as Record<string, string>) ?? {}),
    });
    if (!res.ok) {
      const errBody = await res.json().catch(() => ({ detail: res.statusText }));
      throw new Error(errBody.detail || `Request failed (${res.status})`);
    }
    return res.json() as Promise<T>;
  }

  async createDemo(locale: Locale): Promise<{ access_token: string; user: AuthUser }> {
    return this.request("/auth/demo", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ locale }),
    });
  }

  async login(email: string, password: string): Promise<{ access_token: string; user: AuthUser }> {
    return this.request("/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password }),
    });
  }

  async register(
    email: string,
    password: string,
    display_name: string,
    locale: Locale
  ): Promise<{ access_token: string; user: AuthUser }> {
    return this.request("/auth/register", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password, display_name, locale }),
    });
  }

  async getOverview(dateStr: string): Promise<OverviewResponse> {
    return this.request(`/insights/overview?date=${encodeURIComponent(dateStr)}`);
  }

  async generateInsight(
    module: "overview" | "fitness" | "food" | "sleep",
    dateStr: string
  ): Promise<{
    module: string;
    date: string;
    severity: "watch" | "info" | "positive";
    headline: string;
    body: string;
    needs_ai_refresh: boolean;
  }> {
    return this.request(
      `/insights/generate?module=${encodeURIComponent(module)}&date=${encodeURIComponent(dateStr)}`,
      { method: "POST" }
    );
  }

  async getFitnessDaily(dateStr: string): Promise<FitnessDailyResponse> {
    return this.request(`/fitness/daily?date=${encodeURIComponent(dateStr)}`);
  }

  async getFoodDaily(dateStr: string): Promise<FoodDailyResponse> {
    return this.request(`/food/daily?date=${encodeURIComponent(dateStr)}`);
  }

  async getSleepDaily(dateStr: string): Promise<SleepDailyResponse> {
    return this.request(`/sleep/daily?date=${encodeURIComponent(dateStr)}`);
  }

  async createSleepLog(payload: {
    sleep_date: string;
    bedtime: string;
    wake_time: string;
    duration_min: number;
    deep_min?: number;
    rem_min?: number;
    awake_min?: number;
    notes?: string;
  }) {
    return this.request("/sleep/logs", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  }

  async updateSleepLog(
    sleepId: string,
    payload: {
      bedtime?: string;
      wake_time?: string;
      duration_min?: number;
      deep_min?: number;
      rem_min?: number;
      awake_min?: number;
      notes?: string;
    }
  ) {
    return this.request(`/sleep/logs/${sleepId}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  }

  async deleteSleepLog(sleepId: string) {
    return this.request(`/sleep/logs/${sleepId}`, { method: "DELETE" });
  }

  async createWorkout(payload: {
    title: string;
    category: string;
    duration_min: number;
    calories_kcal?: number;
  }) {
    return this.request("/fitness/workouts", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  }

  async updateWorkout(
    workoutId: string,
    payload: {
      title?: string;
      category?: string;
      duration_min?: number;
      calories_kcal?: number;
    }
  ) {
    return this.request(`/fitness/workouts/${workoutId}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  }

  async deleteWorkout(workoutId: string) {
    return this.request(`/fitness/workouts/${workoutId}`, { method: "DELETE" });
  }

  async createMeal(payload: {
    title: string;
    meal_type: string;
    calories_kcal: number;
    protein_g: number;
    fat_g: number;
    carbs_g: number;
    fiber_g: number;
  }) {
    return this.request("/food/meals", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  }

  async updateMeal(
    mealId: string,
    payload: {
      title?: string;
      meal_type?: string;
      calories_kcal?: number;
      protein_g?: number;
      fat_g?: number;
      carbs_g?: number;
      fiber_g?: number;
    }
  ) {
    return this.request(`/food/meals/${mealId}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  }

  async deleteMeal(mealId: string) {
    return this.request(`/food/meals/${mealId}`, { method: "DELETE" });
  }

  async createPlan(payload: {
    module: "fitness" | "food" | "sleep";
    plan_date: string;
    title: string;
    subtitle: string;
    target_value: number;
    unit: string;
  }) {
    return this.request("/plans", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  }

  async updatePlan(
    planId: string,
    payload: {
      title?: string;
      subtitle?: string;
      target_value?: number;
      unit?: string;
    }
  ) {
    return this.request(`/plans/${planId}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  }

  async deletePlan(planId: string) {
    return this.request(`/plans/${planId}`, { method: "DELETE" });
  }

  async togglePlan(planId: string) {
    return this.request(`/plans/${planId}/toggle`, { method: "PATCH" });
  }

  async getProactiveSuggestion(payload: {
    date: string;
    module: string;
    local_time: string;
    force_refresh?: boolean;
  }) {
    return this.request("/plans/proactive-suggestion", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  }

  async applyProactivePlan(payload: {
    date: string;
    proposed_action: Record<string, unknown>;
  }) {
    return this.request("/plans/proactive-apply", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  }

  async getProfile(): Promise<UserProfileResponse> {
    return this.request("/profile");
  }

  async updateProfile(payload: Record<string, unknown>): Promise<UserProfileResponse> {
    return this.request("/profile", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  }

  async listMemories(): Promise<MemoryItem[]> {
    return this.request("/memories");
  }

  async createMemory(category: string, content: string): Promise<MemoryItem> {
    return this.request("/memories", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ category, content }),
    });
  }

  async deleteMemory(memoryId: string) {
    return this.request(`/memories/${memoryId}`, { method: "DELETE" });
  }

  async simulateScenario(scenario: string) {
    return this.request("/data/simulate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ scenario }),
    });
  }

  async createChatSession(contextModule: string): Promise<{ id: string }> {
    return this.request("/chat/sessions", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ context_module: contextModule, title: `Pulse ${contextModule}` }),
    });
  }

  async listChatSessions(): Promise<Array<{ id: string; context_module: string; title: string; updated_at: string }>> {
    return this.request("/chat/sessions");
  }

  async getChatSession(sessionId: string): Promise<{ id: string; messages: ChatMessageItem[] }> {
    return this.request(`/chat/sessions/${sessionId}`);
  }

  async confirmAction(actionId: string, payload?: Record<string, unknown>) {
    return this.request(`/actions/${actionId}/confirm`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ payload: payload ?? null }),
    });
  }

  async cancelAction(actionId: string) {
    return this.request(`/actions/${actionId}/cancel`, { method: "POST" });
  }

  async streamMessage(
    sessionId: string,
    content: string,
    contextModule: string,
    imageFile: File | null,
    callbacks: SSECallbacks
  ): Promise<void> {
    const form = new FormData();
    form.append("content", content);
    form.append("context_module", contextModule);
    if (imageFile) {
      form.append("image", imageFile);
    }

    const res = await fetch(`${API_BASE}/chat/sessions/${sessionId}/messages`, {
      method: "POST",
      headers: this.headers(),
      body: form,
    });
    if (!res.ok || !res.body) {
      throw new Error(`Stream failed (${res.status})`);
    }

    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      const blocks = buffer.split("\n\n");
      buffer = blocks.pop() ?? "";

      for (const block of blocks) {
        let eventName = "";
        let dataStr = "";
        for (const line of block.split("\n")) {
          if (line.startsWith("event: ")) eventName = line.slice(7).trim();
          if (line.startsWith("data: ")) dataStr = line.slice(6).trim();
        }
        if (!eventName || !dataStr) continue;
        const parsed = JSON.parse(dataStr);
        if (eventName === "text_delta" && parsed.delta) {
          callbacks.onTextDelta(parsed.delta);
        } else if (eventName === "tool_status" && parsed.text) {
          callbacks.onToolStatus?.(String(parsed.text));
        } else if (eventName === "action_card") {
          callbacks.onActionCard(parsed as ActionCardData);
        } else if (eventName === "quick_replies" && Array.isArray(parsed.items)) {
          callbacks.onQuickReplies(parsed.items);
        } else if (eventName === "done") {
          callbacks.onDone();
        }
      }
    }
  }
}

export const apiClient = new PulseApiClient();
