"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Heart } from "lucide-react";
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
  ProactiveSuggestion,
  SleepDailyResponse,
  TabView,
  ThemeMode,
  UserProfileResponse,
} from "@/lib/types";
import { OverviewView } from "@/components/OverviewView";
import { FitnessView } from "@/components/FitnessView";
import { FoodView } from "@/components/FoodView";
import { SleepView } from "@/components/SleepView";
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
  const [sleep, setSleep] = useState<SleepDailyResponse | null>(null);
  const [profile, setProfile] = useState<UserProfileResponse | null>(null);
  const [memories, setMemories] = useState<MemoryItem[]>([]);

  const [chatSessionId, setChatSessionId] = useState<string | null>(null);
  const [chatContext, setChatContext] = useState<"overview" | "fitness" | "food" | "sleep">("overview");
  const [chatMessages, setChatMessages] = useState<ChatMessageItem[]>([]);
  const [quickReplies, setQuickReplies] = useState<string[]>([]);
  const [isStreaming, setIsStreaming] = useState(false);
  const [toolStatusText, setToolStatusText] = useState<string | null>(null);
  const [isOpeningChat, setIsOpeningChat] = useState(false);
  const [proactiveSuggestion, setProactiveSuggestion] = useState<ProactiveSuggestion | null>(null);

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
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
      const [ov, fit, fd, slp, prof, mems] = await Promise.all([
        apiClient.getOverview(selectedDate),
        apiClient.getFitnessDaily(selectedDate),
        apiClient.getFoodDaily(selectedDate),
        apiClient.getSleepDaily(selectedDate),
        apiClient.getProfile(),
        apiClient.listMemories(),
      ]);
      setOverview(ov);
      setFitness(fit);
      setFood(fd);
      setSleep(slp);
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

      // Fire non-blocking Agent proactive plan advisor ONLY when viewing today (not past dates)
      const now = new Date();
      const todayIso = now.toISOString().slice(0, 10);
      if (selectedDate === todayIso) {
        const localTime = `${String(now.getHours()).padStart(2, "0")}:${String(now.getMinutes()).padStart(2, "0")}`;
        apiClient
          .getProactiveSuggestion({
            date: todayIso,
            module: "overview",
            local_time: localTime,
          })
          .then((sug) => {
            const typed = sug as ProactiveSuggestion;
            if (!typed?.should_propose) {
              setProactiveSuggestion(null);
              return;
            }
            try {
              const dismissed = sessionStorage.getItem("pulse_dismissed_suggestion");
              if (dismissed === typed.suggestion_id) return;
            } catch {
              // Ignore storage errors
            }
            setProactiveSuggestion(typed);
          })
          .catch(() => {});
      } else {
        setProactiveSuggestion(null);
      }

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
      if (slp.summary.needs_ai_refresh) {
        apiClient
          .generateInsight("sleep", selectedDate)
          .then((fresh) => {
            setSleep((prev) =>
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

  // Restore persisted chat session and message history on login/reload
  useEffect(() => {
    if (!token) return;
    let cancelled = false;
    apiClient.setToken(token);
    apiClient
      .listChatSessions()
      .then(async (sessions) => {
        if (cancelled || sessions.length === 0) return;
        const latest = sessions[0];
        const detail = await apiClient.getChatSession(latest.id);
        if (cancelled) return;
        setChatSessionId(detail.id);
        setChatMessages(detail.messages);
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [token]);

  async function handleAuthSubmit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setAuthError(null);
    try {
      const res = await apiClient.login(email, password);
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
    explicitContext?: "overview" | "fitness" | "food" | "sleep"
  ) {
    const mod: "overview" | "fitness" | "food" | "sleep" =
      explicitContext ??
      (activeTab === "fitness"
        ? "fitness"
        : activeTab === "food"
          ? "food"
          : activeTab === "sleep"
            ? "sleep"
            : chatContext);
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
    setToolStatusText(null);

    try {
      await apiClient.streamMessage(sid, text, mod, imageFile ?? null, {
        onToolStatus: (statusText) => {
          setToolStatusText(statusText);
        },
        onTextDelta: (delta) => {
          setToolStatusText(null);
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
          setToolStatusText(null);
          refreshAllData();
        },
      });
    } catch (err) {
      setIsStreaming(false);
      setToolStatusText(null);
      showToast(err instanceof Error ? err.message : "Chat error");
    }
  }

  async function handleConfirmAction(actionId: string) {
    const res = (await apiClient.confirmAction(actionId)) as {
      created_record?: { linked_plan?: { plan_title: string } | null };
    };
    setChatMessages((prev) =>
      prev.map((m) =>
        m.action_card?.action_id === actionId
          ? { ...m, action_card: { ...m.action_card, status: "confirmed" } }
          : m
      )
    );
    await refreshAllData();
    const matchedTitle = res?.created_record?.linked_plan?.plan_title;
    if (matchedTitle) {
      showToast(
        locale === "en-US"
          ? `Logged & completed plan: ${matchedTitle} ✓`
          : `已记录，并自动完成今日计划：${matchedTitle} ✓`
      );
    } else {
      showToast(t.confirmedBadge);
    }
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

  const openChatWithTransition = useCallback(() => {
    if (activeTab === "chat" || isOpeningChat) return;
    const mod: "overview" | "fitness" | "food" | "sleep" =
      activeTab === "fitness"
        ? "fitness"
        : activeTab === "food"
          ? "food"
          : activeTab === "sleep"
            ? "sleep"
            : "overview";
    setChatContext(mod);
    setIsOpeningChat(true);
    setTimeout(() => {
      setActiveTab("chat");
      setIsOpeningChat(false);
    }, 180);
  }, [activeTab, isOpeningChat]);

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

          {/* Login-Only Card (Registration & Demo disabled) */}
          <form
            onSubmit={handleAuthSubmit}
            className="rounded-[24px] bg-[var(--bg-card)] border border-[var(--border-subtle)] p-5 space-y-3.5 shadow-sm"
          >
            <div className="space-y-1">
              <h2 className="text-base font-bold">{t.login}</h2>
              <p className="text-xs text-[var(--text-muted)]">{t.loginRequired}</p>
            </div>

            <input
              type="text"
              required
              autoComplete="username"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder={t.email}
              className="w-full rounded-xl bg-[var(--bg-card-soft)] px-3.5 py-2.5 text-sm border border-[var(--border-subtle)] outline-none focus:border-[#0068DA]"
            />
            <input
              type="password"
              required
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder={t.password}
              className="w-full rounded-xl bg-[var(--bg-card-soft)] px-3.5 py-2.5 text-sm border border-[var(--border-subtle)] outline-none focus:border-[#0068DA]"
            />
            {authError && <div className="text-xs text-[#FF375F]">{authError}</div>}
            <button
              type="submit"
              disabled={loading}
              className="w-full rounded-2xl bg-[#0068DA] text-white py-3 text-sm font-semibold shadow-sm hover:opacity-95 disabled:opacity-60"
            >
              {loading ? "..." : t.login}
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

      <div
        className={`transition-all duration-200 ease-out origin-top ${
          isOpeningChat ? "scale-[0.92] -translate-y-4 opacity-30" : "scale-100 translate-y-0 opacity-100"
        }`}
      >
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
            onAddPlan={async (payload) => {
              await apiClient.createPlan(payload);
              await refreshAllData();
            }}
            onUpdatePlan={async (id, payload) => {
              await apiClient.updatePlan(id, payload);
              await refreshAllData();
            }}
            onDeletePlan={async (id) => {
              await apiClient.deletePlan(id);
              await refreshAllData();
            }}
            onAddWorkout={async (payload) => {
              const res = (await apiClient.createWorkout(payload)) as {
                linked_plan?: { plan_title: string } | null;
              };
              await refreshAllData();
              if (res?.linked_plan?.plan_title) {
                showToast(
                  locale === "en-US"
                    ? `Logged & completed plan: ${res.linked_plan.plan_title} ✓`
                    : `已记录，并自动完成今日计划：${res.linked_plan.plan_title} ✓`
                );
              }
            }}
            onUpdateWorkout={async (id, payload) => {
              await apiClient.updateWorkout(id, payload);
              await refreshAllData();
            }}
            onDeleteWorkout={async (id) => {
              await apiClient.deleteWorkout(id);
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
            onAddPlan={async (payload) => {
              await apiClient.createPlan(payload);
              await refreshAllData();
            }}
            onUpdatePlan={async (id, payload) => {
              await apiClient.updatePlan(id, payload);
              await refreshAllData();
            }}
            onDeletePlan={async (id) => {
              await apiClient.deletePlan(id);
              await refreshAllData();
            }}
            onAddMeal={async (payload) => {
              const res = (await apiClient.createMeal(payload)) as {
                linked_plan?: { plan_title: string } | null;
              };
              await refreshAllData();
              if (res?.linked_plan?.plan_title) {
                showToast(
                  locale === "en-US"
                    ? `Logged & completed plan: ${res.linked_plan.plan_title} ✓`
                    : `已记录，并自动完成今日计划：${res.linked_plan.plan_title} ✓`
                );
              }
            }}
            onUpdateMeal={async (id, payload) => {
              await apiClient.updateMeal(id, payload);
              await refreshAllData();
            }}
            onDeleteMeal={async (id) => {
              await apiClient.deleteMeal(id);
              await refreshAllData();
            }}
          />
        )}

        {activeTab === "sleep" && sleep && (
          <SleepView
            data={sleep}
            selectedDate={selectedDate}
            locale={locale}
            onSelectDate={setSelectedDate}
            onSaveSleep={async (payload) => {
              await apiClient.createSleepLog(payload);
              await refreshAllData();
            }}
            onTogglePlan={async (id) => {
              await apiClient.togglePlan(id);
              await refreshAllData();
            }}
            onAddPlan={async (payload) => {
              await apiClient.createPlan(payload);
              await refreshAllData();
            }}
            onUpdatePlan={async (id, payload) => {
              await apiClient.updatePlan(id, payload);
              await refreshAllData();
            }}
            onDeletePlan={async (id) => {
              await apiClient.deletePlan(id);
              await refreshAllData();
            }}
          />
        )}
      </div>

      {activeTab === "chat" && (
        <ChatView
          messages={chatMessages}
          quickReplies={quickReplies}
          contextModule={chatContext}
          overview={overview}
          food={food}
          sleep={sleep}
          locale={locale}
          isStreaming={isStreaming}
          toolStatusText={toolStatusText}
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
          onAddMemory={async (category, content) => {
            await apiClient.createMemory(category, content);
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
          isOpeningChat={isOpeningChat}
          proactiveSuggestion={proactiveSuggestion}
          onAcceptSuggestion={async () => {
            if (!proactiveSuggestion?.proposed_action) return;
            await apiClient.applyProactivePlan({
              date: selectedDate,
              proposed_action: proactiveSuggestion.proposed_action as Record<string, unknown>,
            });
            try {
              sessionStorage.setItem("pulse_dismissed_suggestion", proactiveSuggestion.suggestion_id);
            } catch {
              // Ignore
            }
            setProactiveSuggestion(null);
            await refreshAllData();
            showToast(
              locale === "en-US"
                ? `Plan updated: ${proactiveSuggestion.proposed_action.title ?? "Done"} ✓`
                : `已采纳并更新计划：${proactiveSuggestion.proposed_action.title ?? "完成"} ✓`
            );
          }}
          onDiscussSuggestion={() => {
            const s = proactiveSuggestion;
            setProactiveSuggestion(null);
            if (s) {
              sendChatMessage(
                locale === "en-US"
                  ? `Let's discuss your suggestion: "${s.title}" — ${s.reason}`
                  : `关于你刚才的建议「${s.title}」（${s.reason}），我们聊聊怎么调整更合适？`,
                null,
                activeTab === "fitness" ? "fitness" : activeTab === "food" ? "food" : "overview"
              );
            }
          }}
          onDismissSuggestion={() => {
            if (proactiveSuggestion) {
              try {
                sessionStorage.setItem("pulse_dismissed_suggestion", proactiveSuggestion.suggestion_id);
              } catch {
                // Ignore
              }
            }
            setProactiveSuggestion(null);
          }}
          onSelectTab={setActiveTab}
          onOpenChat={openChatWithTransition}
          onQuickSend={(text, img) => sendChatMessage(text, img)}
          onReadonlyToast={showToast}
        />
      )}

      {/* Keep user reference active */}
      <span className="sr-only">{user?.display_name}</span>
    </main>
  );
}
