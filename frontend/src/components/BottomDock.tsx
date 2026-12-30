"use client";

import React, { useRef, useState } from "react";
import { ArrowUp, Camera, Heart, Mic, Moon, Sparkles, Zap } from "lucide-react";
import { ActivityRingsSVG, MacroRingSVG } from "./Rings";
import { ProactiveSuggestionCard } from "./ProactiveSuggestionCard";
import { getDict } from "@/lib/i18n";
import type { Locale, OverviewResponse, ProactiveSuggestion, TabView } from "@/lib/types";

interface BottomDockProps {
  activeTab: TabView;
  overview: OverviewResponse | null;
  locale: Locale;
  isOpeningChat?: boolean;
  proactiveSuggestion?: ProactiveSuggestion | null;
  onAcceptSuggestion?: () => Promise<void>;
  onDiscussSuggestion?: () => void;
  onDismissSuggestion?: () => void;
  onSelectTab: (tab: TabView) => void;
  onOpenChat: () => void;
  onQuickSend: (text: string, imageFile?: File | null) => void;
  onReadonlyToast: (msg: string) => void;
}

export function BottomDock({
  activeTab,
  overview,
  locale,
  isOpeningChat = false,
  proactiveSuggestion = null,
  onAcceptSuggestion,
  onDiscussSuggestion,
  onDismissSuggestion,
  onSelectTab,
  onOpenChat,
  onQuickSend,
  onReadonlyToast,
}: BottomDockProps) {
  const t = getDict(locale);
  const [input, setInput] = useState("");
  const fileRef = useRef<HTMLInputElement | null>(null);

  const placeholder =
    activeTab === "fitness"
      ? t.askFitness
      : activeTab === "food"
        ? t.askFood
        : activeTab === "sleep"
          ? locale === "en-US"
            ? "Log sleep or ask about recovery..."
            : "记录睡眠或询问恢复建议..."
          : t.askOverview;

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!input.trim()) {
      onSelectTab("chat");
      return;
    }
    const text = input.trim();
    setInput("");
    onQuickSend(text, null);
  }

  function handleVoice() {
    const SpeechRec =
      (window as unknown as Record<string, unknown>).SpeechRecognition ||
      (window as unknown as Record<string, unknown>).webkitSpeechRecognition;
    if (!SpeechRec) {
      onReadonlyToast(t.voiceUnsupported);
      return;
    }
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const rec = new (SpeechRec as any)();
    rec.lang = locale;
    rec.interimResults = false;
    rec.onresult = (event: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => {
      const transcript = event.results[0]?.[0]?.transcript;
      if (transcript) {
        onQuickSend(transcript, null);
      }
    };
    rec.start();
  }

  return (
    <div className="fixed bottom-0 left-0 right-0 z-30 pointer-events-none">
      <div className="max-w-[430px] mx-auto px-3 pb-3 pt-2 bg-gradient-to-t from-[var(--bg-page)] via-[var(--bg-page)]/95 to-transparent pointer-events-auto space-y-2.5">
        {/* Proactive Agent Plan Suggestion Card (above floating AI search bar, swipe down to dismiss) */}
        {proactiveSuggestion &&
          proactiveSuggestion.should_propose &&
          !isOpeningChat &&
          onAcceptSuggestion &&
          onDiscussSuggestion &&
          onDismissSuggestion && (
            <ProactiveSuggestionCard
              suggestion={proactiveSuggestion}
              locale={locale}
              onAccept={onAcceptSuggestion}
              onDiscuss={onDiscussSuggestion}
              onDismiss={onDismissSuggestion}
            />
          )}

        {/* Floating AI Input Pill */}
        <form
          onSubmit={handleSubmit}
          className={`flex items-center gap-2 rounded-full bg-[var(--bg-card)] px-3 py-2 shadow-md border border-[var(--border-subtle)] transition-transform duration-200 ease-out ${
            isOpeningChat ? "translate-y-14 border-[#0068DA]/70" : "translate-y-0"
          }`}
        >
          <Sparkles className="w-5 h-5 text-[#0068DA] shrink-0 ml-1" />
          <input
            type="text"
            value={input}
            onFocus={onOpenChat}
            onClick={onOpenChat}
            onChange={(e) => setInput(e.target.value)}
            placeholder={placeholder}
            className="flex-1 bg-transparent text-[14px] outline-none placeholder:text-[var(--text-muted)] min-w-0 cursor-text"
          />
          <input
            ref={fileRef}
            type="file"
            accept="image/*"
            capture="environment"
            className="hidden"
            onChange={(e) => {
              const file = e.target.files?.[0];
              if (file) onQuickSend("", file);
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
            className="p-1.5 rounded-full text-[var(--text-secondary)] hover:bg-[var(--bg-card-soft)]"
          >
            <Mic className="w-4 h-4" />
          </button>
          <button
            type="submit"
            aria-label="Send"
            className="w-8 h-8 rounded-full bg-[#0068DA] text-white flex items-center justify-center shrink-0"
          >
            <ArrowUp className="w-4 h-4" />
          </button>
        </form>

        {/* Horizontal Module Pill Dock */}
        <div
          className={`flex items-center gap-2 overflow-x-auto no-scrollbar pb-0.5 transition-all duration-200 ease-out ${
            isOpeningChat ? "translate-y-8 opacity-0 pointer-events-none" : "translate-y-0 opacity-100"
          }`}
        >
          <button
            type="button"
            onClick={() => onSelectTab("overview")}
            className={`shrink-0 h-14 px-3.5 rounded-[16px] bg-[var(--bg-card)] border flex items-center justify-center transition-all ${
              activeTab === "overview"
                ? "border-[#0068DA] ring-1 ring-[#0068DA]"
                : "border-[var(--border-subtle)]"
            }`}
          >
            <Heart className="w-5 h-5 text-[#FF375F]" />
          </button>

          <button
            type="button"
            onClick={() => onSelectTab("fitness")}
            className={`shrink-0 h-14 px-3 rounded-[16px] bg-[var(--bg-card)] border flex items-center gap-2.5 transition-all ${
              activeTab === "fitness"
                ? "border-[#0068DA] ring-1 ring-[#0068DA]"
                : "border-[var(--border-subtle)]"
            }`}
          >
            {overview && <ActivityRingsSVG rings={overview.fitness.rings} size={34} />}
            <div className="text-left leading-tight">
              <div className="text-[11px] text-[var(--text-muted)]">{t.fitness}</div>
              <div className="text-xs font-bold tabular-nums">
                {overview ? `${Math.round(overview.fitness.rings.move_kcal)} cal` : "--"}
              </div>
            </div>
          </button>

          <button
            type="button"
            onClick={() => onSelectTab("food")}
            className={`shrink-0 h-14 px-3 rounded-[16px] bg-[var(--bg-card)] border flex items-center gap-2.5 transition-all ${
              activeTab === "food"
                ? "border-[#0068DA] ring-1 ring-[#0068DA]"
                : "border-[var(--border-subtle)]"
            }`}
          >
            <MacroRingSVG
              macros={{
                calories_kcal: overview?.food.calories_kcal ?? 0,
                protein_g: 40,
                fat_g: 25,
                carbs_g: 35,
                fiber_g: 0,
              }}
              size={34}
            />
            <div className="text-left leading-tight">
              <div className="text-[11px] text-[var(--text-muted)]">{t.food}</div>
              <div className="text-xs font-bold tabular-nums">
                {overview ? `${Math.round(overview.food.calories_kcal).toLocaleString()} kcal` : "--"}
              </div>
            </div>
          </button>

          {/* Live Sleep Tab Pill */}
          <button
            type="button"
            onClick={() => onSelectTab("sleep")}
            className={`shrink-0 h-14 px-3 rounded-[16px] bg-[var(--bg-card)] border flex items-center gap-2 transition-all ${
              activeTab === "sleep"
                ? "border-[#0068DA] ring-1 ring-[#0068DA]"
                : "border-[var(--border-subtle)]"
            }`}
          >
            <div className="w-8 h-8 rounded-full border-2 border-[#2D7FF9] flex items-center justify-center text-[11px] font-bold tabular-nums">
              {overview?.dock_preview.sleep.score ?? 74}
            </div>
            <div className="text-left leading-tight">
              <div className="text-[11px] text-[var(--text-muted)] inline-flex items-center gap-1">
                <Moon className="w-3 h-3" /> {t.sleep}
              </div>
              <div className="text-xs font-bold">{overview?.dock_preview.sleep.label ?? "OK"}</div>
            </div>
          </button>

          <button
            type="button"
            onClick={() => onReadonlyToast(t.readonlyPreview)}
            className="shrink-0 h-14 px-3 rounded-[16px] bg-[var(--bg-card)] border border-[var(--border-subtle)] flex items-center gap-2 opacity-85"
          >
            <div className="w-8 h-8 rounded-full border-2 border-[#34C759] flex items-center justify-center text-[11px] font-bold tabular-nums">
              {overview?.dock_preview.readiness.score ?? 7}
            </div>
            <div className="text-left leading-tight">
              <div className="text-[11px] text-[var(--text-muted)] inline-flex items-center gap-1">
                <Zap className="w-3 h-3" /> {t.readiness}
              </div>
              <div className="text-xs font-bold">{overview?.dock_preview.readiness.label ?? "Ready"}</div>
            </div>
          </button>
        </div>
      </div>
    </div>
  );
}
