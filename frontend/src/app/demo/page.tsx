"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { Heart, Pause, Play, RotateCcw, Subtitles } from "lucide-react";
import { OverviewView } from "@/components/OverviewView";
import { FitnessView } from "@/components/FitnessView";
import { FoodView } from "@/components/FoodView";
import { SleepView } from "@/components/SleepView";
import { ChatView } from "@/components/ChatView";
import { ProfileView } from "@/components/ProfileView";
import { BottomDock } from "@/components/BottomDock";
import {
  DEMO_AI_OVERVIEW_INSIGHT,
  DEMO_INITIAL_FITNESS,
  DEMO_INITIAL_FOOD,
  DEMO_INITIAL_OVERVIEW,
  DEMO_INITIAL_SLEEP,
  DEMO_INTELLIGENT_UI_REPLY,
  DEMO_MEMORIES,
  DEMO_PROACTIVE_SUGGESTION,
  DEMO_PROFILE,
} from "@/lib/demoScript";
import type {
  ChatMessageItem,
  FitnessDailyResponse,
  FoodDailyResponse,
  OverviewResponse,
  ProactiveSuggestion,
  SleepDailyResponse,
  TabView,
  ThemeMode,
} from "@/lib/types";

export default function AutomatedShowcasePage() {
  const [started, setStarted] = useState(false);
  const [finished, setFinished] = useState(false);
  const [showCaptions, setShowCaptions] = useState(false);
  const [caption, setCaption] = useState("");
  const [elapsedSec, setElapsedSec] = useState(0);

  const [activeTab, setActiveTab] = useState<TabView>("overview");
  const [chatContext, setChatContext] = useState<"overview" | "fitness" | "food" | "sleep">("fitness");
  const [isOpeningChat, setIsOpeningChat] = useState(false);
  const [theme, setTheme] = useState<ThemeMode>("light");
  const [toast, setToast] = useState<string | null>(null);

  const [overview, setOverview] = useState<OverviewResponse>(DEMO_INITIAL_OVERVIEW);
  const [fitness, setFitness] = useState<FitnessDailyResponse>(DEMO_INITIAL_FITNESS);
  const [food, setFood] = useState<FoodDailyResponse>(DEMO_INITIAL_FOOD);
  const [sleep, setSleep] = useState<SleepDailyResponse>(DEMO_INITIAL_SLEEP);
  const [suggestion, setSuggestion] = useState<ProactiveSuggestion | null>(null);

  const [chatMessages, setChatMessages] = useState<ChatMessageItem[]>([]);
  const [quickReplies, setQuickReplies] = useState<string[]>([]);
  const [isStreaming, setIsStreaming] = useState(false);
  const [toolStatusText, setToolStatusText] = useState<string | null>(null);

  const timersRef = useRef<number[]>([]);
  const tickRef = useRef<number | null>(null);

  const applyTheme = useCallback((mode: ThemeMode) => {
    setTheme(mode);
    const meta = document.querySelector('meta[name="color-scheme"]');
    if (meta) {
      meta.setAttribute("content", mode === "system" ? "light dark" : mode);
    }
  }, []);

  const clearAllTimers = useCallback(() => {
    timersRef.current.forEach((id) => window.clearTimeout(id));
    timersRef.current = [];
    if (tickRef.current !== null) {
      window.clearInterval(tickRef.current);
      tickRef.current = null;
    }
  }, []);

  const schedule = useCallback((ms: number, fn: () => void) => {
    const id = window.setTimeout(fn, ms);
    timersRef.current.push(id);
  }, []);

  const showToast = useCallback((msg: string) => {
    setToast(msg);
    schedule(2600, () => setToast(null));
  }, [schedule]);

  const resetState = useCallback(() => {
    clearAllTimers();
    applyTheme("light");
    setFinished(false);
    setElapsedSec(0);
    setCaption("");
    setToast(null);
    setActiveTab("overview");
    setChatContext("fitness");
    setIsOpeningChat(false);
    setOverview(DEMO_INITIAL_OVERVIEW);
    setFitness(DEMO_INITIAL_FITNESS);
    setFood(DEMO_INITIAL_FOOD);
    setSleep(DEMO_INITIAL_SLEEP);
    setSuggestion(null);
    setChatMessages([]);
    setQuickReplies([]);
    setIsStreaming(false);
    setToolStatusText(null);
    window.scrollTo({ top: 0, behavior: "instant" as ScrollBehavior });
  }, [clearAllTimers, applyTheme]);

  const streamTextIntoMessage = useCallback(
    (msgId: string, fullText: string, startMs: number, durationMs: number, onComplete?: () => void) => {
      const steps = 28;
      const chunkLen = Math.ceil(fullText.length / steps);
      const stepMs = Math.max(Math.floor(durationMs / steps), 30);
      for (let i = 1; i <= steps; i++) {
        schedule(startMs + i * stepMs, () => {
          const slice = fullText.slice(0, i * chunkLen);
          setChatMessages((prev) =>
            prev.map((m) => (m.id === msgId ? { ...m, content: slice } : m))
          );
          if (i === steps && onComplete) onComplete();
        });
      }
    },
    [schedule]
  );

  const runShowcase = useCallback(() => {
    resetState();
    setStarted(true);

    const startedAt = Date.now();
    tickRef.current = window.setInterval(() => {
      const sec = Math.min(60, Math.floor((Date.now() - startedAt) / 1000));
      setElapsedSec(sec);
    }, 250);

    // ===== SCENE 1 (00:00 - 00:07): Instant Home + Non-blocking AI Insight Reveal =====
    setCaption("Pulse Health · 非阻塞首页秒开 + AI 主动洞察浮现");
    schedule(1400, () => {
      setOverview((prev) => ({ ...prev, insight: DEMO_AI_OVERVIEW_INSIGHT }));
    });
    schedule(3600, () => {
      window.scrollTo({ top: 210, behavior: "smooth" });
    });
    schedule(5800, () => {
      window.scrollTo({ top: 0, behavior: "smooth" });
    });

    // ===== SCENE 2 (00:07 - 00:16): Proactive Agent Plan Suggestion Card =====
    schedule(7200, () => {
      setCaption("Agent 主动感知体征与长期记忆，提出今日计划调整");
      setSuggestion(DEMO_PROACTIVE_SUGGESTION);
    });
    schedule(12400, () => {
      setSuggestion(null);
      setFitness((prev) => ({
        ...prev,
        plans: prev.plans.map((p) =>
          p.id === "plan-fit-2"
            ? {
                ...p,
                title: "15 分钟舒缓瑜伽拉伸",
                subtitle: "15 min · 低冲击护膝恢复",
                target_value: 15,
                unit: "min",
              }
            : p
        ),
      }));
      showToast("已采纳并更新计划：15 分钟舒缓瑜伽拉伸 ✓");
    });

    // ===== SCENE 3 (00:16 - 00:29): Choreographed Chat Transition + ReAct Query + Intelligent UI =====
    schedule(15800, () => {
      setCaption("丝滑对话转场 · 主动查数 + Intelligent UI 可交互图表");
      setIsOpeningChat(true);
    });
    schedule(16020, () => {
      setActiveTab("chat");
      setIsOpeningChat(false);
    });
    schedule(17000, () => {
      setChatMessages([
        {
          id: "u-1",
          role: "user",
          content: "画一下我今天的心率曲线和核心恢复指标",
          created_at: new Date().toISOString(),
        },
        {
          id: "a-1",
          role: "assistant",
          content: "",
          created_at: new Date().toISOString(),
        },
      ]);
      setIsStreaming(true);
      setToolStatusText("正在翻看你近几天的体征变化...");
    });
    schedule(18800, () => {
      setToolStatusText(null);
    });
    streamTextIntoMessage("a-1", DEMO_INTELLIGENT_UI_REPLY, 18900, 3200, () => {
      setIsStreaming(false);
      setQuickReplies(["记录香煎三文鱼能量碗", "看下我昨晚睡眠"]);
    });

    // ===== SCENE 4 (00:29 - 00:41): Natural Language Meal Log + HITL Confirmation + Auto Plan Sync =====
    schedule(29200, () => {
      setCaption("口语/拍照识餐 · HITL 确认入库 + AI 语义自动完成今日计划");
      setChatContext("food");
      setChatMessages((prev) => [
        ...prev,
        {
          id: "u-2",
          role: "user",
          content: "中午吃了香煎三文鱼能量碗，帮我记一下",
          created_at: new Date().toISOString(),
        },
        {
          id: "a-2",
          role: "assistant",
          content: "",
          created_at: new Date().toISOString(),
        },
      ]);
      setIsStreaming(true);
    });
    streamTextIntoMessage(
      "a-2",
      "收到 — 我已估算 **香煎三文鱼能量碗** 约 620 kcal（蛋白质 42g · 脂肪 22g · 碳水 54g）。确认添加到今日饮食记录吗？",
      30000,
      1600,
      () => {
        setIsStreaming(false);
        setChatMessages((prev) =>
          prev.map((m) =>
            m.id === "a-2"
              ? {
                  ...m,
                  action_card: {
                    action_id: "act-meal-1",
                    action_type: "log_meal",
                    status: "pending",
                    payload: {
                      title: "香煎三文鱼能量碗",
                      calories_kcal: 620,
                      protein_g: 42,
                      fat_g: 22,
                      carbs_g: 54,
                      fiber_g: 9,
                    },
                  },
                }
              : m
          )
        );
      }
    );
    schedule(35200, () => {
      setChatMessages((prev) =>
        prev.map((m) =>
          m.id === "a-2" && m.action_card
            ? { ...m, action_card: { ...m.action_card, status: "confirmed" } }
            : m
        )
      );
      setOverview((prev) => ({
        ...prev,
        food: { ...prev.food, calories_kcal: 1840 },
      }));
      setFood((prev) => ({
        ...prev,
        totals: { calories_kcal: 1840, fat_g: 58, protein_g: 118, carbs_g: 202, fiber_g: 26 },
        plans: prev.plans.map((p) =>
          p.id === "plan-food-2"
            ? { ...p, is_completed: true, linked_log_id: "m-new", linked_log_type: "meal" }
            : p
        ),
        meals: [
          {
            id: "m-new",
            title: "香煎三文鱼能量碗",
            meal_type: "lunch",
            macros: { calories_kcal: 620, protein_g: 42, fat_g: 22, carbs_g: 54, fiber_g: 9 },
            image_url: null,
            items: [],
            logged_at: new Date().toISOString(),
          },
          ...prev.meals,
        ],
      }));
      showToast("已记录，并自动完成今日计划：均衡午餐碗 ✓");
    });

    // ===== SCENE 5 (00:41 - 00:53): Full Module Loop — Fitness / Food / Sleep =====
    schedule(40800, () => {
      setCaption("运动三环 · 计划已同步替换为 15 分钟舒缓瑜伽拉伸");
      setActiveTab("fitness");
      window.scrollTo({ top: 0, behavior: "instant" as ScrollBehavior });
    });
    schedule(42600, () => {
      window.scrollTo({ top: 340, behavior: "smooth" });
    });
    schedule(44800, () => {
      setCaption("饮食营养环 · 均衡午餐碗已自动联动并标记「已同步记录」");
      setActiveTab("food");
      window.scrollTo({ top: 0, behavior: "instant" as ScrollBehavior });
    });
    schedule(46600, () => {
      window.scrollTo({ top: 340, behavior: "smooth" });
    });
    schedule(49000, () => {
      setCaption("睡眠模块 · 四段分期环 + 近 7 日趋势 + 睡前计划");
      setActiveTab("sleep");
      window.scrollTo({ top: 0, behavior: "instant" as ScrollBehavior });
    });
    schedule(50800, () => {
      window.scrollTo({ top: 360, behavior: "smooth" });
    });

    // ===== SCENE 6 (00:53 - 01:00): Long-Term Memory + Dark Mode + Outro =====
    schedule(53200, () => {
      setCaption("Agent 长期记忆自动提炼与冲突合并 · 越用越懂你");
      setActiveTab("profile");
      window.scrollTo({ top: 520, behavior: "smooth" });
    });
    schedule(56500, () => {
      setCaption("原生浅色 / 深色双主题 · 中英双语支持");
      applyTheme("dark");
      window.scrollTo({ top: 0, behavior: "smooth" });
    });
    schedule(59200, () => {
      setCaption("");
      setFinished(true);
      if (tickRef.current !== null) {
        window.clearInterval(tickRef.current);
        tickRef.current = null;
      }
      setElapsedSec(60);
    });
  }, [resetState, schedule, showToast, streamTextIntoMessage, applyTheme]);

  useEffect(() => {
    return () => clearAllTimers();
  }, [clearAllTimers]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape" && started) {
        resetState();
        setStarted(false);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [resetState, started]);

  const noopAsync = async () => {};

  return (
    <main className="max-w-[430px] mx-auto min-h-dvh px-4 pt-3 relative">
      {/* Pre-Start Control Overlay (disappears completely when playing for clean screen recording) */}
      {!started && (
        <div className="fixed inset-0 z-50 bg-[var(--bg-page)]/95 backdrop-blur-md flex items-center justify-center p-6">
          <div className="max-w-[360px] w-full rounded-[28px] bg-[var(--bg-card)] border border-[var(--border-subtle)] p-6 shadow-xl space-y-5 text-center">
            <div className="w-14 h-14 mx-auto rounded-2xl bg-[#FF375F]/15 flex items-center justify-center">
              <Heart className="w-8 h-8 text-[#FF375F] fill-[#FF375F]" />
            </div>
            <div>
              <h1 className="text-xl font-bold tracking-tight">Pulse Health · 60 秒自动演示</h1>
              <p className="mt-1.5 text-xs leading-relaxed text-[var(--text-secondary)]">
                纯前端离线预设脚本，按固定 60 秒时间轴流畅演绎全部核心功能（首页 AI 洞察、主动计划卡片、Intelligent UI 图表、HITL 确认与计划联动、运动/饮食/睡眠闭环、长期记忆与深色模式）。
              </p>
            </div>
            <label className="flex items-center justify-center gap-2 text-xs font-medium text-[var(--text-secondary)] cursor-pointer">
              <input
                type="checkbox"
                checked={showCaptions}
                onChange={(e) => setShowCaptions(e.target.checked)}
                className="rounded"
              />
              <Subtitles className="w-3.5 h-3.5" />
              播放时显示顶部精简卖点字幕条
            </label>
            <button
              type="button"
              onClick={runShowcase}
              className="w-full inline-flex items-center justify-center gap-2 rounded-2xl bg-[#0068DA] text-white py-3.5 text-sm font-semibold shadow-sm hover:opacity-95"
            >
              <Play className="w-4 h-4 fill-white" />
              开始 60 秒自动播放
            </button>
          </div>
        </div>
      )}

      {/* Clean End Outro Overlay */}
      {finished && (
        <div className="fixed inset-0 z-50 bg-[#10131B]/92 backdrop-blur-md flex items-center justify-center p-6 animate-insight-reveal">
          <div className="max-w-[340px] w-full text-center space-y-5 text-white">
            <div className="w-16 h-16 mx-auto rounded-3xl bg-[#FF375F]/20 flex items-center justify-center">
              <Heart className="w-9 h-9 text-[#FF375F] fill-[#FF375F]" />
            </div>
            <div>
              <h1 className="text-2xl font-bold tracking-tight">Pulse Health</h1>
              <p className="mt-2 text-sm text-white/75">Agent 驱动的个人健康伴侣</p>
              <p className="mt-3 text-[11px] text-white/45 font-mono">
                Pure OOP FastAPI · PostgreSQL + pgvector · DeepSeek Flash · Next.js PWA
              </p>
            </div>
            <button
              type="button"
              onClick={runShowcase}
              className="inline-flex items-center gap-2 rounded-full bg-white text-[#10131B] px-5 py-2.5 text-xs font-bold shadow-md hover:opacity-90"
            >
              <RotateCcw className="w-3.5 h-3.5" />
              重新播放
            </button>
          </div>
        </div>
      )}

      {/* Subtle Optional Subtitle Bar during playback */}
      {started && !finished && showCaptions && caption && (
        <div className="fixed top-3 left-1/2 -translate-x-1/2 z-40 max-w-[398px] w-[calc(100%-24px)] pointer-events-none">
          <div className="rounded-full bg-[#1C1C1E]/85 text-white backdrop-blur-md px-4 py-1.5 text-[11px] font-semibold text-center shadow-lg flex items-center justify-between gap-2">
            <span className="truncate">{caption}</span>
            <span className="text-[10px] text-white/60 tabular-nums shrink-0">
              {String(elapsedSec).padStart(2, "0")}s / 60s
            </span>
          </div>
        </div>
      )}

      {/* Subtle Floating Stop/Replay Corner Button (only shown when captions/controls enabled; Esc always stops) */}
      {started && !finished && showCaptions && (
        <button
          type="button"
          onClick={() => {
            resetState();
            setStarted(false);
          }}
          title="Stop Demo"
          className="fixed top-3 right-3 z-50 w-7 h-7 rounded-full bg-black/20 hover:bg-black/40 text-white flex items-center justify-center backdrop-blur-sm"
        >
          <Pause className="w-3 h-3" />
        </button>
      )}

      {toast && (
        <div className="fixed top-14 left-1/2 -translate-x-1/2 z-50 rounded-full bg-[var(--text-primary)] text-[var(--bg-page)] px-4 py-2 text-xs font-semibold shadow-lg animate-insight-reveal">
          {toast}
        </div>
      )}

      <div
        className={`transition-all duration-200 ease-out origin-top ${
          isOpeningChat ? "scale-[0.92] -translate-y-4 opacity-30" : "scale-100 translate-y-0 opacity-100"
        }`}
      >
        {activeTab === "overview" && (
          <OverviewView data={overview} locale="zh-CN" onNavigate={setActiveTab} />
        )}
        {activeTab === "fitness" && (
          <FitnessView
            data={fitness}
            selectedDate={overview.date}
            locale="zh-CN"
            onSelectDate={() => {}}
            onTogglePlan={noopAsync}
            onAddPlan={noopAsync}
            onUpdatePlan={noopAsync}
            onDeletePlan={noopAsync}
            onAddWorkout={noopAsync}
            onUpdateWorkout={noopAsync}
            onDeleteWorkout={noopAsync}
          />
        )}
        {activeTab === "food" && (
          <FoodView
            data={food}
            selectedDate={overview.date}
            locale="zh-CN"
            onSelectDate={() => {}}
            onTogglePlan={noopAsync}
            onAddPlan={noopAsync}
            onUpdatePlan={noopAsync}
            onDeletePlan={noopAsync}
            onAddMeal={noopAsync}
            onUpdateMeal={noopAsync}
            onDeleteMeal={noopAsync}
          />
        )}
        {activeTab === "sleep" && (
          <SleepView
            data={sleep}
            selectedDate={overview.date}
            locale="zh-CN"
            onSelectDate={() => {}}
            onSaveSleep={noopAsync}
            onTogglePlan={noopAsync}
            onAddPlan={noopAsync}
            onUpdatePlan={noopAsync}
            onDeletePlan={noopAsync}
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
          locale="zh-CN"
          isStreaming={isStreaming}
          toolStatusText={toolStatusText}
          onBack={() => setActiveTab("overview")}
          onSend={() => {}}
          onConfirmAction={noopAsync}
          onCancelAction={noopAsync}
        />
      )}

      {activeTab === "profile" && (
        <ProfileView
          profile={DEMO_PROFILE}
          memories={DEMO_MEMORIES}
          locale="zh-CN"
          theme={theme}
          onBack={() => setActiveTab("overview")}
          onChangeLocale={() => {}}
          onChangeTheme={applyTheme}
          onSaveProfile={noopAsync}
          onAddMemory={noopAsync}
          onDeleteMemory={noopAsync}
          onSimulate={noopAsync}
          onLogout={() => {}}
        />
      )}

      {activeTab !== "chat" && activeTab !== "profile" && (
        <BottomDock
          activeTab={activeTab}
          overview={overview}
          locale="zh-CN"
          isOpeningChat={isOpeningChat}
          proactiveSuggestion={suggestion}
          onAcceptSuggestion={noopAsync}
          onDiscussSuggestion={() => {}}
          onDismissSuggestion={() => setSuggestion(null)}
          onSelectTab={setActiveTab}
          onOpenChat={() => {}}
          onQuickSend={() => {}}
          onReadonlyToast={() => {}}
        />
      )}
    </main>
  );
}
