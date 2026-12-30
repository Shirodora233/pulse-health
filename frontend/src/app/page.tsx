"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Heart, Sparkles } from "lucide-react";
import { apiClient } from "@/lib/api";
import { getDict } from "@/lib/i18n";
import type {
  AuthUser,
  ChatMessageItem,
  FitnessDailyResponse,
  FoodDailyResponse,
  Locale,
  MemoryItem,
  OverviewResponse,
  TabView,
  ThemeMode,
  UserProfileResponse,
} from "@/lib/types";
import { OverviewView } from "@/components/OverviewView";
import { FitnessView } from "@/components/FitnessView";
import { FoodView } from "@/components/FoodView";
import { ChatView } from "@/components/ChatView";
import { ProfileView } from "@/components/ProfileView";
import { BottomDock } from "@/components/BottomDock";

export default function PulseHealthApp() {
  const [token, setToken] = useState<string | null>(null);
  const [user, setUser] = useState<AuthUser | null>(null);
  const [locale, setLocale] = useState<Locale>("zh-CN");
  const [theme, setTheme] = useState<ThemeMode>("system");
  const [activeTab, setActiveTab] = useState<TabView>("overview");
  const [selectedDate, setSelectedDate] = useState<string>(() => new Date().toISOString().slice(0, 10));

  const [overview, setOverview] = useState<OverviewResponse | null>(null);
  const [fitness, setFitness] = useState<FitnessDailyResponse | null>(null);
  const [food, setFood] = useState<FoodDailyResponse | null>(null);
  const [profile, setProfile] = useState<UserProfileResponse | null>(null);
  const [memories, setMemories] = useState<MemoryItem[]>([]);

  const [chatSessionId, setChatSessionId] = useState<string | null>(null);
  const [chatContext, setChatContext] = useState<"overview" | "fitness" | "food">("overview");
  const [chatMessages, setChatMessages] = useState<ChatMessageItem[]>([]);
  const [quickReplies, setQuickReplies] = useState<string[]>([]);
  const [isStreaming, setIsStreaming] = useState(false);

  const [authMode, setAuthMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [authError, setAuthError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [toast, setToast] = useState<string | null>(null);

  const t = getDict(locale);

  const showToast = useCallback((msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(null), 3000);
  }, []);

  const applyTheme = useCallback((mode: ThemeMode) => {
    setTheme(mode);
    const meta = document.querySelector('meta[name="color-scheme"]');
    if (meta) {
      meta.setAttribute("content", mode === "system" ? "light dark" : mode);
    }
    try {
      if (mode === "system") {
        localStorage.removeItem("color-scheme");
      } else {
        localStorage.setItem("color-scheme", mode);
      }
    } catch {
      // Ignore storage errors
    }
  }, []);

  useEffect(() => {
    try {
      const savedToken = localStorage.getItem("pulse_token");
      const savedLocale = localStorage.getItem("pulse_locale") as Locale | null;
      const savedScheme = localStorage.getItem("color-scheme") as ThemeMode | null;
      if (savedLocale === "zh-CN" || savedLocale === "en-US") {
        setLocale(savedLocale);
        apiClient.setLocale(savedLocale);
      }
      if (savedScheme === "light" || savedScheme === "dark") {
        setTheme(savedScheme);
      }
      if (savedToken) {
        apiClient.setToken(savedToken);
        setToken(savedToken);
      }
    } catch {
      // Ignore storage errors
    }
  }, []);

  const refreshAllData = useCallback(async () => {
    if (!token) return;
    try {
      apiClient.setToken(token);
      apiClient.setLocale(locale);
      const [ov, fit, fd, prof, mems] = await Promise.all([
        apiClient.getOverview(selectedDate),
        apiClient.getFitnessDaily(selectedDate),
        apiClient.getFoodDaily(selectedDate),
        apiClient.getProfile(),
        apiClient.listMemories(),
      ]);
      setOverview(ov);
      setFitness(fit);
      setFood(fd);
      setProfile(prof);
      setMemories(mems);
      setUser({
        id: prof.id,
        email: prof.email,
        display_name: prof.display_name,
        is_demo: prof.is_demo,
        locale: prof.locale,
        theme: prof.theme,
      });

      // Fire non-blocking AI insight refreshes in background so page renders immediately
      if (ov.insight.needs_ai_refresh) {
        apiClient
          .generateInsight("overview", selectedDate)
          .then((fresh) => {
            setOverview((prev) =>
              prev && prev.date === fresh.date
                ? {
                    ...prev,
                    insight: {
                      severity: fresh.severity,
                      headline: fresh.headline,
                      body: fresh.body,
                      needs_ai_refresh: false,
                    },
                  }
                : prev
            );
          })
          .catch(() => {});
      }
      if (fit.summary.needs_ai_refresh) {
        apiClient
          .generateInsight("fitness", selectedDate)
          .then((fresh) => {
            setFitness((prev) =>
              prev && prev.date === fresh.date
                ? {
                    ...prev,
                    summary: {
                      title: fresh.headline,
                      body: fresh.body,
                      needs_ai_refresh: false,
                    },
                  }
                : prev
            );
          })
          .catch(() => {});
      }
      if (fd.summary.needs_ai_refresh) {
        apiClient
          .generateInsight("food", selectedDate)
          .then((fresh) => {
            setFood((prev) =>
              prev && prev.date === fresh.date
                ? {
                    ...prev,
                    summary: {
                      title: fresh.headline,
                      body: fresh.body,
                      needs_ai_refresh: false,
                    },
                  }
                : prev
            );
          })
          .catch(() => {});
      }
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Failed to load data";
      if (msg.toLowerCase().includes("token") || msg.includes("401")) {
        localStorage.removeItem("pulse_token");
        setToken(null);
      }
    }
  }, [token, selectedDate, locale]);

  useEffect(() => {
    refreshAllData();
  }, [refreshAllData]);

  async function handleDemo() {
    setLoading(true);
    setAuthError(null);
    try {
      const res = await apiClient.createDemo(locale);
      apiClient.setToken(res.access_token);
      localStorage.setItem("pulse_token", res.access_token);
      setToken(res.access_token);
      setUser(res.user);
    } catch (err) {
      setAuthError(err instanceof Error ? err.message : "Demo failed");
    } finally {
      setLoading(false);
    }
  }

  async function handleAuthSubmit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setAuthError(null);
    try {
      const res =
        authMode === "login"
          ? await apiClient.login(email, password)
          : await apiClient.register(email, password, displayName || "Pulse User", locale);
      apiClient.setToken(res.access_token);
      localStorage.setItem("pulse_token", res.access_token);
      setToken(res.access_token);
      setUser(res.user);
    } catch (err) {
      setAuthError(err instanceof Error ? err.message : "Auth failed");
    } finally {
      setLoading(false);
    }
  }

  async function sendChatMessage(
    text: string,
    imageFile?: File | null,
    explicitContext?: "overview" | "fitness" | "food"
  ) {
    const mod: "overview" | "fitness" | "food" =
      explicitContext ??
      (activeTab === "fitness" ? "fitness" : activeTab === "food" ? "food" : chatContext);
    setChatContext(mod);
    setActiveTab("chat");

    let sid = chatSessionId;
    if (!sid) {
      const created = await apiClient.createChatSession(mod);
      sid = created.id;
      setChatSessionId(sid);
    }

    const userMsg: ChatMessageItem = {
      id: `u-${Date.now()}`,
      role: "user",
      content: text || (locale === "en-US" ? "[Meal photo uploaded]" : "[已上传餐食照片]"),
      created_at: new Date().toISOString(),
    };
    const assistantId = `a-${Date.now() + 1}`;
    const assistantPlaceholder: ChatMessageItem = {
      id: assistantId,
      role: "assistant",
      content: "",
      created_at: new Date().toISOString(),
    };

    setChatMessages((prev) => [...prev, userMsg, assistantPlaceholder]);
    setIsStreaming(true);

    try {
      await apiClient.streamMessage(sid, text, mod, imageFile ?? null, {
        onTextDelta: (delta) => {
          setChatMessages((prev) =>
            prev.map((m) => (m.id === assistantId ? { ...m, content: m.content + delta } : m))
          );
        },
        onActionCard: (card) => {
          setChatMessages((prev) =>
            prev.map((m) => (m.id === assistantId ? { ...m, action_card: card } : m))
          );
        },
        onQuickReplies: (items) => {
          setQuickReplies(items);
        },
        onDone: () => {
          setIsStreaming(false);
          refreshAllData();
        },
      });
    } catch (err) {
      setIsStreaming(false);
      showToast(err instanceof Error ? err.message : "Chat error");
    }
  }

  async function handleConfirmAction(actionId: string) {
    await apiClient.confirmAction(actionId);
    setChatMessages((prev) =>
      prev.map((m) =>
        m.action_card?.action_id === actionId
          ? { ...m, action_card: { ...m.action_card, status: "confirmed" } }
          : m
      )
    );
    await refreshAllData();
    showToast(t.confirmedBadge);
  }

  async function handleCancelAction(actionId: string) {
    await apiClient.cancelAction(actionId);
    setChatMessages((prev) =>
      prev.map((m) =>
        m.action_card?.action_id === actionId
          ? { ...m, action_card: { ...m.action_card, status: "cancelled" } }
          : m
      )
    );
  }

  function handleLogout() {
    localStorage.removeItem("pulse_token");
    apiClient.setToken(null);
    setToken(null);
    setUser(null);
    setChatSessionId(null);
    setChatMessages([]);
    setActiveTab("overview");
  }

  // Unauthenticated Welcome / Auth Screen
  if (!token) {
    return (
      <main className="max-w-[430px] mx-auto min-h-dvh px-5 py-10 flex flex-col justify-between">
        <div className="space-y-6">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <div className="w-10 h-10 rounded-2xl bg-[#FF375F]/15 flex items-center justify-center">
                <Heart className="w-6 h-6 text-[#FF375F] fill-[#FF375F]" />
              </div>
              <div>
                <h1 className="text-xl font-bold tracking-tight">{t.appTitle}</h1>
                <p className="text-xs text-[var(--text-muted)]">{t.tagline}</p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => {
                const next: Locale = locale === "zh-CN" ? "en-US" : "zh-CN";
                setLocale(next);
                apiClient.setLocale(next);
                localStorage.setItem("pulse_locale", next);
              }}
              className="text-xs font-semibold px-3 py-1.5 rounded-full bg-[var(--bg-card)] border border-[var(--border-subtle)]"
            >
              {locale === "zh-CN" ? "EN" : "中文"}
            </button>
          </div>

          {/* One-click Demo Card */}
          <div className="rounded-[24px] bg-[var(--bg-card)] border border-[var(--border-subtle)] p-5 shadow-sm space-y-3">
            <div className="inline-flex items-center gap-1.5 text-xs font-bold text-[#0068DA] bg-[#0068DA]/10 px-3 py-1 rounded-full">
              <Sparkles className="w-3.5 h-3.5" />
              Agent-Driven Health Companion
            </div>
            <p className="text-sm text-[var(--text-secondary)] leading-relaxed">{t.tryDemoDesc}</p>
            <button
              type="button"
              disabled={loading}
              onClick={handleDemo}
              className="w-full rounded-2xl bg-[#0068DA] text-white py-3.5 text-sm font-semibold shadow-sm hover:opacity-95 disabled:opacity-60"
            >
              {loading ? "..." : t.tryDemo}
            </button>
          </div>

          {/* Standard Login / Register */}
          <form
            onSubmit={handleAuthSubmit}
            className="rounded-[24px] bg-[var(--bg-card)] border border-[var(--border-subtle)] p-5 space-y-3.5"
          >
            <div className="flex gap-2 p-1 rounded-xl bg-[var(--bg-card-soft)]">
              {(["login", "register"] as const).map((m) => (
                <button
                  key={m}
                  type="button"
                  onClick={() => setAuthMode(m)}
                  className={`flex-1 py-2 text-xs font-semibold rounded-lg ${
                    authMode === m ? "bg-[var(--bg-card)] shadow-xs" : "text-[var(--text-muted)]"
                  }`}
                >
                  {m === "login" ? t.login : t.register}
                </button>
              ))}
            </div>

            {authMode === "register" && (
              <input
                type="text"
                value={displayName}
                onChange={(e) => setDisplayName(e.target.value)}
                placeholder={t.displayName}
                className="w-full rounded-xl bg-[var(--bg-card-soft)] px-3.5 py-2.5 text-sm border border-[var(--border-subtle)]"
              />
            )}
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder={t.email}
              className="w-full rounded-xl bg-[var(--bg-card-soft)] px-3.5 py-2.5 text-sm border border-[var(--border-subtle)]"
            />
            <input
              type="password"
              required
              minLength={6}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder={t.password}
              className="w-full rounded-xl bg-[var(--bg-card-soft)] px-3.5 py-2.5 text-sm border border-[var(--border-subtle)]"
            />
            {authError && <div className="text-xs text-[#FF375F]">{authError}</div>}
            <button
              type="submit"
              disabled={loading}
              className="w-full rounded-2xl bg-[var(--text-primary)] text-[var(--bg-page)] py-3 text-sm font-semibold disabled:opacity-60"
            >
              {authMode === "login" ? t.login : t.register}
            </button>
          </form>
        </div>

        <p className="text-[11px] text-center text-[var(--text-muted)] pt-6">{t.disclaimer}</p>
      </main>
    );
  }

  return (
    <main className="max-w-[430px] mx-auto min-h-dvh px-4 pt-3 relative">
      {toast && (
        <div className="fixed top-4 left-1/2 -translate-x-1/2 z-50 rounded-full bg-[var(--text-primary)] text-[var(--bg-page)] px-4 py-2 text-xs font-semibold shadow-lg">
          {toast}
        </div>
      )}

      {activeTab === "overview" && overview && (
        <OverviewView
          data={overview}
          locale={locale}
          onNavigate={setActiveTab}
        />
      )}

      {activeTab === "fitness" && fitness && (
        <FitnessView
          data={fitness}
          selectedDate={selectedDate}
          locale={locale}
          onSelectDate={setSelectedDate}
          onTogglePlan={async (id) => {
            await apiClient.togglePlan(id);
            await refreshAllData();
          }}
          onAddWorkout={async (payload) => {
            await apiClient.createWorkout(payload);
            await refreshAllData();
          }}
        />
      )}

      {activeTab === "food" && food && (
        <FoodView
          data={food}
          selectedDate={selectedDate}
          locale={locale}
          onSelectDate={setSelectedDate}
          onTogglePlan={async (id) => {
            await apiClient.togglePlan(id);
            await refreshAllData();
          }}
          onAddMeal={async (payload) => {
            await apiClient.createMeal(payload);
            await refreshAllData();
          }}
        />
      )}

      {activeTab === "chat" && (
        <ChatView
          messages={chatMessages}
          quickReplies={quickReplies}
          contextModule={chatContext}
          overview={overview}
          locale={locale}
          isStreaming={isStreaming}
          onBack={() => setActiveTab(chatContext)}
          onSend={(text, img) => sendChatMessage(text, img)}
          onConfirmAction={handleConfirmAction}
          onCancelAction={handleCancelAction}
        />
      )}

      {activeTab === "profile" && profile && (
        <ProfileView
          profile={profile}
          memories={memories}
          locale={locale}
          theme={theme}
          onBack={() => setActiveTab("overview")}
          onChangeLocale={(loc) => {
            setLocale(loc);
            apiClient.setLocale(loc);
            localStorage.setItem("pulse_locale", loc);
          }}
          onChangeTheme={applyTheme}
          onSaveProfile={async (payload) => {
            await apiClient.updateProfile(payload);
            await refreshAllData();
          }}
          onDeleteMemory={async (id) => {
            await apiClient.deleteMemory(id);
            await refreshAllData();
          }}
          onSimulate={async (scenario) => {
            await apiClient.simulateScenario(scenario);
            await refreshAllData();
            showToast(locale === "en-US" ? "Simulated data refreshed!" : "模拟体征数据已刷新！");
          }}
          onLogout={handleLogout}
        />
      )}

      {/* Persistent Floating AI Input + Module Dock (hidden in full-screen Chat & Profile) */}
      {activeTab !== "chat" && activeTab !== "profile" && (
        <BottomDock
          activeTab={activeTab}
          overview={overview}
          locale={locale}
          onSelectTab={setActiveTab}
          onQuickSend={(text, img) => sendChatMessage(text, img)}
          onReadonlyToast={showToast}
        />
      )}

      {/* Keep user reference active */}
      <span className="sr-only">{user?.display_name}</span>
    </main>
  );
}
