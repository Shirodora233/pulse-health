"use client";

import React, { useEffect, useLayoutEffect, useRef, useState } from "react";
import {
  ArrowLeft,
  ArrowUp,
  CalendarCheck,
  Camera,
  Check,
  Footprints,
  Mic,
  Moon,
  Sparkles,
  Utensils,
  X,
} from "lucide-react";
import { ActivityRingsSVG, MacroRingSVG, SleepRingSVG } from "./Rings";
import { RichMessageRenderer } from "./RichMessageRenderer";
import { getDict } from "@/lib/i18n";
import type {
  ActionCardData,
  ChatMessageItem,
  FoodDailyResponse,
  Locale,
  OverviewResponse,
  SleepDailyResponse,
} from "@/lib/types";

interface ChatViewProps {
  messages: ChatMessageItem[];
  quickReplies: string[];
  contextModule: "overview" | "fitness" | "food" | "sleep";
  overview: OverviewResponse | null;
  food: FoodDailyResponse | null;
  sleep: SleepDailyResponse | null;
  locale: Locale;
  isStreaming: boolean;
  toolStatusText: string | null;
  onBack: () => void;
  onSend: (text: string, imageFile?: File | null) => void;
  onConfirmAction: (actionId: string) => Promise<void>;
  onCancelAction: (actionId: string) => Promise<void>;
}

export function ChatView({
  messages,
  quickReplies,
  contextModule,
  overview,
  food,
  sleep,
  locale,
  isStreaming,
  toolStatusText,
  onBack,
  onSend,
  onConfirmAction,
  onCancelAction,
}: ChatViewProps) {
  const t = getDict(locale);
  const [input, setInput] = useState("");
  const [listening, setListening] = useState(false);
  const [busyActionId, setBusyActionId] = useState<string | null>(null);
  const fileRef = useRef<HTMLInputElement | null>(null);
  const bottomRef = useRef<HTMLDivElement | null>(null);
  const isInitialMountRef = useRef(true);

  useLayoutEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "instant" as ScrollBehavior });
  }, []);

  useEffect(() => {
    if (isInitialMountRef.current) {
      isInitialMountRef.current = false;
      return;
    }
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, quickReplies]);

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!input.trim() || isStreaming) return;
    const text = input.trim();
    setInput("");
    onSend(text, null);
  }

  function handleVoice() {
    const SpeechRec =
      (window as unknown as Record<string, unknown>).SpeechRecognition ||
      (window as unknown as Record<string, unknown>).webkitSpeechRecognition;
    if (!SpeechRec) return;
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const rec = new (SpeechRec as any)();
    rec.lang = locale;
    rec.interimResults = false;
    setListening(true);
    rec.onend = () => setListening(false);
    rec.onresult = (event: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => {
      const transcript = event.results[0]?.[0]?.transcript;
      if (transcript) {
        setInput(transcript);
      }
    };
    rec.start();
  }

  async function handleConfirm(card: ActionCardData) {
    setBusyActionId(card.action_id);
    try {
      await onConfirmAction(card.action_id);
    } finally {
      setBusyActionId(null);
    }
  }

  async function handleCancel(card: ActionCardData) {
    setBusyActionId(card.action_id);
    try {
      await onCancelAction(card.action_id);
    } finally {
      setBusyActionId(null);
    }
  }

  return (
    <div className="flex flex-col min-h-dvh pb-36">
      {/* Top Pinned Header / Context Card */}
      <div className="sticky top-0 z-20 pt-2 pb-2 bg-[var(--bg-page)]/95 backdrop-blur-md">
        {contextModule === "overview" ? (
          <div className="flex items-center justify-between px-1 py-2">
            <button
              type="button"
              onClick={onBack}
              className="inline-flex items-center gap-1.5 text-sm font-semibold text-[#0068DA]"
            >
              <ArrowLeft className="w-4 h-4" />
              {t.insights}
            </button>
            <span className="text-xs text-[var(--text-muted)]">{t.today}</span>
          </div>
        ) : (
          <div className="animate-context-shrink rounded-[20px] bg-[var(--bg-card)] p-4 shadow-sm border border-[var(--border-subtle)]">
            <div className="flex items-center justify-between mb-2.5">
              <button
                type="button"
                onClick={onBack}
                className={`inline-flex items-center gap-1.5 text-sm font-semibold ${
                  contextModule === "food"
                    ? "text-[#34C759]"
                    : contextModule === "sleep"
                      ? "text-[#2D7FF9]"
                      : "text-[#FF375F]"
                }`}
              >
                <ArrowLeft className="w-4 h-4" />
                {contextModule === "food"
                  ? t.food
                  : contextModule === "sleep"
                    ? t.sleep
                    : t.fitness}
              </button>
              <span className="text-xs text-[var(--text-muted)]">{t.today}</span>
            </div>

            {contextModule === "fitness" && overview && (
              <div className="flex items-center justify-between gap-3">
                <div className="grid grid-cols-3 gap-3 flex-1">
                  <div>
                    <div className="text-[11px] text-[var(--text-muted)] flex items-center gap-1">
                      <span className="w-2 h-2 rounded-full bg-[#FA114F]" /> {t.move}
                    </div>
                    <div className="text-base font-bold tabular-nums">
                      {Math.round(overview.fitness.rings.move_kcal)}
                      <span className="text-[11px] font-normal text-[var(--text-muted)] ml-0.5">kcal</span>
                    </div>
                  </div>
                  <div>
                    <div className="text-[11px] text-[var(--text-muted)] flex items-center gap-1">
                      <span className="w-2 h-2 rounded-full bg-[#92E82A]" /> {t.exercise}
                    </div>
                    <div className="text-base font-bold tabular-nums">
                      {overview.fitness.rings.exercise_min}
                      <span className="text-[11px] font-normal text-[var(--text-muted)] ml-0.5">min</span>
                    </div>
                  </div>
                  <div>
                    <div className="text-[11px] text-[var(--text-muted)] flex items-center gap-1">
                      <span className="w-2 h-2 rounded-full bg-[#00D4FF]" /> {t.stand}
                    </div>
                    <div className="text-base font-bold tabular-nums">
                      {overview.fitness.rings.stand_hrs}
                      <span className="text-[11px] font-normal text-[var(--text-muted)] ml-0.5">hrs</span>
                    </div>
                  </div>
                </div>
                <ActivityRingsSVG rings={overview.fitness.rings} size={52} />
              </div>
            )}

            {contextModule === "food" && food && (
              <div className="flex items-center justify-between gap-3">
                <div className="grid grid-cols-3 gap-3 flex-1">
                  <div>
                    <div className="text-[11px] text-[var(--text-muted)] flex items-center gap-1">
                      <span className="w-2 h-2 rounded-full bg-[#FF7043]" />{" "}
                      {locale === "en-US" ? "Intake" : "摄入"}
                    </div>
                    <div className="text-base font-bold tabular-nums">
                      {Math.round(food.totals.calories_kcal)}
                      <span className="text-[11px] font-normal text-[var(--text-muted)] ml-0.5">kcal</span>
                    </div>
                  </div>
                  <div>
                    <div className="text-[11px] text-[var(--text-muted)] flex items-center gap-1">
                      <span className="w-2 h-2 rounded-full bg-[#34C759]" /> {t.protein}
                    </div>
                    <div className="text-base font-bold tabular-nums">
                      {Math.round(food.totals.protein_g)}
                      <span className="text-[11px] font-normal text-[var(--text-muted)] ml-0.5">g</span>
                    </div>
                  </div>
                  <div>
                    <div className="text-[11px] text-[var(--text-muted)] flex items-center gap-1">
                      <span className="w-2 h-2 rounded-full bg-[#2D7FF9]" /> {t.carbs}
                    </div>
                    <div className="text-base font-bold tabular-nums">
                      {Math.round(food.totals.carbs_g)}
                      <span className="text-[11px] font-normal text-[var(--text-muted)] ml-0.5">g</span>
                    </div>
                  </div>
                </div>
                <MacroRingSVG macros={food.totals} size={52} />
              </div>
            )}

            {contextModule === "sleep" && sleep?.sleep && (
              <div className="flex items-center justify-between gap-3">
                <div className="grid grid-cols-3 gap-3 flex-1">
                  <div>
                    <div className="text-[11px] text-[var(--text-muted)] flex items-center gap-1">
                      <span className="w-2 h-2 rounded-full bg-[#2D7FF9]" />
                      {locale === "en-US" ? "Score" : "评分"}
                    </div>
                    <div className="text-base font-bold tabular-nums">{sleep.sleep.sleep_score}</div>
                  </div>
                  <div>
                    <div className="text-[11px] text-[var(--text-muted)] flex items-center gap-1">
                      <span className="w-2 h-2 rounded-full bg-[#34C759]" />
                      {locale === "en-US" ? "Duration" : "时长"}
                    </div>
                    <div className="text-base font-bold tabular-nums">
                      {(sleep.sleep.duration_min / 60).toFixed(1)}
                      <span className="text-[11px] font-normal text-[var(--text-muted)] ml-0.5">h</span>
                    </div>
                  </div>
                  <div>
                    <div className="text-[11px] text-[var(--text-muted)] flex items-center gap-1">
                      <span className="w-2 h-2 rounded-full bg-[#5AC8FA]" />
                      {locale === "en-US" ? "Deep" : "深睡"}
                    </div>
                    <div className="text-base font-bold tabular-nums">
                      {sleep.sleep.deep_min}
                      <span className="text-[11px] font-normal text-[var(--text-muted)] ml-0.5">m</span>
                    </div>
                  </div>
                </div>
                <SleepRingSVG
                  score={sleep.sleep.sleep_score}
                  durationMin={sleep.sleep.duration_min}
                  deepMin={sleep.sleep.deep_min}
                  remMin={sleep.sleep.rem_min}
                  lightMin={sleep.sleep.light_min}
                  awakeMin={sleep.sleep.awake_min}
                  size={52}
                />
              </div>
            )}
          </div>
        )}
      </div>

      {/* Chat Messages Thread */}
      <div className="flex-1 space-y-3.5 py-3 animate-chat-thread">
        {messages.length === 0 && (
          <div className="text-center py-8 px-4 text-sm text-[var(--text-muted)]">
            {locale === "en-US"
              ? "Ask about your rings, HRV, or say 'Log a 20 min evening walk' or upload a meal photo."
              : "你可以询问今日三环/HRV 状态，或直接说「记录 20 分钟晚间散步」、上传餐食照片自动识别营养素。"}
          </div>
        )}

        {messages.map((msg, idx) => {
          const isUser = msg.role === "user";
          const isLastAssistant = !isUser && idx === messages.length - 1;
          const card = msg.action_card;
          return (
            <div key={msg.id} className={`flex items-end gap-2 ${isUser ? "justify-end" : "justify-start"}`}>
              {!isUser && (
                <div className="w-7 h-7 rounded-full bg-[var(--bg-card)] border border-[var(--border-subtle)] flex items-center justify-center shrink-0 shadow-xs">
                  <Sparkles className="w-3.5 h-3.5 text-[#0068DA]" />
                </div>
              )}
              <div
                className={`${
                  !isUser && msg.content.includes("```ui") ? "max-w-[90%] w-full" : "max-w-[84%]"
                } rounded-[20px] px-4 py-3 text-[14px] leading-relaxed shadow-xs ${
                  isUser
                    ? "bg-[#0068DA] text-white rounded-br-md"
                    : "bg-[var(--bg-card)] text-[var(--text-primary)] border border-[var(--border-subtle)] rounded-bl-md"
                }`}
              >
                {isLastAssistant && isStreaming && !msg.content && (
                  <div className="flex items-center gap-2 text-xs text-[var(--text-muted)] animate-pulse">
                    <span className="w-2 h-2 rounded-full bg-[#0068DA]" />
                    <span>
                      {toolStatusText ||
                        (locale === "en-US" ? "Checking your health data..." : "正在整理你的健康数据...")}
                    </span>
                  </div>
                )}
                {msg.content && <RichMessageRenderer content={msg.content} isUser={isUser} />}

                {/* HITL Structured Action Confirmation Card */}
                {card && (
                  <div className="mt-3 rounded-2xl bg-[var(--bg-card-soft)] border border-[var(--border-subtle)] p-3 space-y-2.5">
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-2 min-w-0">
                        {card.action_type === "log_meal" ? (
                          <Utensils className="w-4 h-4 text-[#FF9500] shrink-0" />
                        ) : card.action_type === "log_sleep" ? (
                          <Moon className="w-4 h-4 text-[#2D7FF9] shrink-0" />
                        ) : card.action_type === "update_plan" ? (
                          <CalendarCheck className="w-4 h-4 text-[#34C759] shrink-0" />
                        ) : (
                          <Footprints className="w-4 h-4 text-[#0068DA] shrink-0" />
                        )}
                        <span className="text-[13px] font-semibold truncate">
                          {String(card.payload.title ?? card.summary ?? "Action")}
                        </span>
                      </div>
                      {card.action_type === "log_sleep" ? (
                        <span className="text-xs font-bold text-[#2D7FF9] tabular-nums shrink-0">
                          {(Number(card.payload.duration_min ?? 0) / 60).toFixed(1)} h
                        </span>
                      ) : card.action_type === "update_plan" ? (
                        <span className="text-xs font-bold text-[#34C759] tabular-nums shrink-0">
                          {card.payload.operation === "delete"
                            ? locale === "en-US"
                              ? "Delete"
                              : "删除安排"
                            : card.payload.operation === "toggle"
                              ? locale === "en-US"
                                ? "Toggle Done"
                                : "切换完成"
                              : card.payload.operation === "replace"
                                ? locale === "en-US"
                                  ? "Replace"
                                  : "替换安排"
                                : locale === "en-US"
                                  ? "Add Plan"
                                  : "新增安排"}
                        </span>
                      ) : (
                        <span className="text-xs font-bold text-[#0068DA] tabular-nums shrink-0">
                          +{Math.round(Number(card.payload.calories_kcal ?? 0))} kcal
                        </span>
                      )}
                    </div>

                    {card.action_type === "update_plan" && Boolean(card.payload.subtitle) && (
                      <div className="text-[11px] text-[var(--text-muted)]">
                        {String(card.payload.subtitle)}
                        {Number(card.payload.target_value ?? 0) > 0
                          ? ` · ${Number(card.payload.target_value)} ${String(card.payload.unit ?? "")}`
                          : ""}
                      </div>
                    )}

                    {card.action_type === "log_meal" && (
                      <div className="text-[11px] text-[var(--text-muted)] tabular-nums">
                        {Math.round(Number(card.payload.protein_g ?? 0))}g P ·{" "}
                        {Math.round(Number(card.payload.fat_g ?? 0))}g F ·{" "}
                        {Math.round(Number(card.payload.carbs_g ?? 0))}g C ·{" "}
                        {Math.round(Number(card.payload.fiber_g ?? 0))}g Fiber
                      </div>
                    )}

                    {card.status === "pending" ? (
                      <div className="flex items-center gap-2 pt-1">
                        <button
                          type="button"
                          disabled={busyActionId === card.action_id}
                          onClick={() => handleConfirm(card)}
                          className="flex-1 inline-flex items-center justify-center gap-1 rounded-xl bg-[#0068DA] text-white py-1.5 text-xs font-semibold disabled:opacity-60"
                        >
                          <Check className="w-3.5 h-3.5" />
                          {t.confirmAction}
                        </button>
                        <button
                          type="button"
                          disabled={busyActionId === card.action_id}
                          onClick={() => handleCancel(card)}
                          className="px-3 inline-flex items-center justify-center gap-1 rounded-xl bg-[var(--bg-track)] text-[var(--text-secondary)] py-1.5 text-xs font-semibold"
                        >
                          <X className="w-3.5 h-3.5" />
                          {t.cancelAction}
                        </button>
                      </div>
                    ) : (
                      <div
                        className={`text-xs font-semibold ${
                          card.status === "confirmed" ? "text-[#34C759]" : "text-[var(--text-muted)]"
                        }`}
                      >
                        {card.status === "confirmed" ? `✓ ${t.confirmedBadge}` : t.cancelledBadge}
                      </div>
                    )}
                  </div>
                )}
              </div>
            </div>
          );
        })}
        <div ref={bottomRef} />
      </div>

      {/* Bottom Fixed Quick Replies & Chat Input */}
      <div className="fixed bottom-0 left-0 right-0 z-30">
        <div className="max-w-[430px] mx-auto px-3 pb-3 pt-2 bg-gradient-to-t from-[var(--bg-page)] via-[var(--bg-page)]/95 to-transparent space-y-2">
          {quickReplies.length > 0 && (
            <div className="flex items-center gap-2 overflow-x-auto no-scrollbar">
              {quickReplies.map((chip) => (
                <button
                  key={chip}
                  type="button"
                  disabled={isStreaming}
                  onClick={() => onSend(chip, null)}
                  className="shrink-0 rounded-full bg-[var(--bg-card)] border border-[var(--border-subtle)] px-3.5 py-2 text-xs font-semibold shadow-xs hover:border-[#0068DA]"
                >
                  {chip}
                </button>
              ))}
            </div>
          )}

          <form
            onSubmit={handleSubmit}
            className="animate-chatbar-descend flex items-center gap-2 rounded-full bg-[var(--bg-card)] px-3 py-2 shadow-md border-2 border-[#0068DA]/70"
          >
            <Sparkles className="w-5 h-5 text-[#0068DA] shrink-0 ml-1" />
            <input
              type="text"
              autoFocus
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder={listening ? t.voiceListening : t.askChat}
              className="flex-1 bg-transparent text-[14px] outline-none placeholder:text-[var(--text-muted)] min-w-0"
            />
            <input
              ref={fileRef}
              type="file"
              accept="image/*"
              capture="environment"
              className="hidden"
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file) onSend("", file);
                e.target.value = "";
              }}
            />
            <button
              type="button"
              onClick={() => fileRef.current?.click()}
              aria-label="Upload meal photo"
              className="p-1.5 rounded-full text-[var(--text-secondary)] hover:bg-[var(--bg-card-soft)]"
            >
              <Camera className="w-4 h-4" />
            </button>
            <button
              type="button"
              onClick={handleVoice}
              aria-label="Voice input"
              className={`p-1.5 rounded-full ${
                listening ? "bg-[#FF375F] text-white" : "text-[var(--text-secondary)] hover:bg-[var(--bg-card-soft)]"
              }`}
            >
              <Mic className="w-4 h-4" />
            </button>
            <button
              type="submit"
              disabled={isStreaming}
              aria-label="Send"
              className="w-8 h-8 rounded-full bg-[#0068DA] text-white flex items-center justify-center shrink-0 disabled:opacity-50"
            >
              <ArrowUp className="w-4 h-4" />
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
