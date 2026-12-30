"use client";

import React from "react";
import { ChevronRight, Heart, MoreHorizontal, Sparkles } from "lucide-react";
import { ActivityRingsSVG } from "./Rings";
import { getDict } from "@/lib/i18n";
import type { Locale, OverviewResponse, TabView } from "@/lib/types";

interface OverviewViewProps {
  data: OverviewResponse;
  locale: Locale;
  onNavigate: (tab: TabView) => void;
  onAskAbout: (prompt: string, module: "overview" | "fitness" | "food") => void;
}

export function OverviewView({ data, locale, onNavigate, onAskAbout }: OverviewViewProps) {
  const t = getDict(locale);
  const { insight, heart, fitness } = data;

  return (
    <div className="space-y-4 pb-40">
      {/* Proactive Insight Banner */}
      <section className="pt-2 px-1">
        <div className="flex items-start justify-between gap-3">
          <div>
            <h1 className="text-[28px] font-bold tracking-tight leading-tight">
              {insight.headline}
            </h1>
            <p className="mt-2 text-[14px] leading-relaxed text-[var(--text-secondary)]">
              {insight.body}
            </p>
          </div>
          <button
            type="button"
            onClick={() => onNavigate("profile")}
            aria-label={t.profileTitle}
            className="shrink-0 w-9 h-9 rounded-full bg-[var(--bg-track)] flex items-center justify-center text-[var(--text-secondary)] hover:opacity-80 transition-opacity"
          >
            <MoreHorizontal className="w-5 h-5" />
          </button>
        </div>
        <button
          type="button"
          onClick={() =>
            onAskAbout(
              locale === "en-US"
                ? "Why is my HRV lower today and what should I do?"
                : "为什么我今天 HRV 偏低？今天应该怎么安排运动和恢复？",
              "overview"
            )
          }
          className="mt-3 inline-flex items-center gap-1.5 text-xs font-semibold text-[#0068DA] bg-[#0068DA]/10 px-3 py-1.5 rounded-full"
        >
          <Sparkles className="w-3.5 h-3.5" />
          {locale === "en-US" ? "Ask AI why" : "向 AI 追问原因"}
        </button>
      </section>

      {/* Heart & Vitals Card */}
      <section className="rounded-[22px] bg-[var(--bg-card)] p-5 shadow-xs border border-[var(--border-subtle)]">
        <div className="flex items-center justify-between">
          <span className="text-sm font-semibold text-[var(--text-secondary)] inline-flex items-center gap-1">
            {t.heart}
            <ChevronRight className="w-4 h-4 text-[var(--text-muted)]" />
          </span>
          <span className="text-xs text-[var(--text-muted)]">{heart.updated_label}</span>
        </div>

        <div className="mt-3 flex items-center justify-between">
          <div>
            <div className="flex items-baseline gap-1.5">
              <span className="text-[32px] font-bold tracking-tight tabular-nums">
                {heart.latest_bpm}
              </span>
              <span className="text-base font-semibold">BPM</span>
            </div>
            <div className="mt-1 text-xs text-[var(--text-muted)]">{t.range}</div>
            <div className="text-[15px] font-semibold tabular-nums">
              {heart.min_bpm}–{heart.max_bpm} BPM
            </div>
          </div>
          <div className="w-16 h-16 rounded-full bg-[#FF375F]/12 flex items-center justify-center">
            <Heart className="w-10 h-10 text-[#FF375F] fill-[#FF375F]" />
          </div>
        </div>

        <div className="mt-5 grid grid-cols-2 gap-4 pt-4 border-t border-[var(--border-subtle)]">
          <div>
            <div className="text-[11px] text-[var(--text-muted)]">{t.daytimeVitals}</div>
            <div className="text-xs font-medium text-[var(--text-secondary)]">{t.heartRate}</div>
            <div className="mt-1 text-lg font-bold tabular-nums">{heart.daytime_avg_bpm} BPM</div>
            <div className="text-xs text-[var(--text-muted)]">{heart.daytime_status}</div>
          </div>
          <div>
            <div className="text-[11px] text-[var(--text-muted)]">{t.daytimeVitals}</div>
            <div className="text-xs font-medium text-[var(--text-secondary)]">{t.recoveryHrv}</div>
            <div className="mt-1 text-lg font-bold tabular-nums">
              {heart.latest_hrv_ms} MS {heart.hrv_delta_ms < 0 ? "↓" : ""}
            </div>
            <div className="text-xs text-[var(--text-muted)]">{heart.hrv_status}</div>
          </div>
        </div>
      </section>

      {/* Fitness Summary Card */}
      <section
        onClick={() => onNavigate("fitness")}
        role="button"
        tabIndex={0}
        onKeyDown={(e) => e.key === "Enter" && onNavigate("fitness")}
        className="rounded-[22px] bg-[var(--bg-card)] p-5 shadow-xs border border-[var(--border-subtle)] cursor-pointer hover:border-[#0068DA]/40 transition-colors"
      >
        <div className="flex items-center justify-between">
          <span className="text-sm font-semibold text-[var(--text-secondary)] inline-flex items-center gap-1">
            {t.fitness}
            <ChevronRight className="w-4 h-4 text-[var(--text-muted)]" />
          </span>
        </div>

        <div className="mt-3 flex items-center justify-between gap-4">
          <div className="space-y-2.5 text-[15px] font-semibold tabular-nums">
            <div className="flex items-center gap-2">
              <span className="w-2.5 h-2.5 rounded-full bg-[#FA114F]" />
              <span>
                {Math.round(fitness.rings.move_kcal)}/{Math.round(fitness.rings.move_goal)} cal
              </span>
            </div>
            <div className="flex items-center gap-2">
              <span className="w-2.5 h-2.5 rounded-full bg-[#92E82A]" />
              <span>
                {fitness.rings.exercise_min}/{fitness.rings.exercise_goal} min
              </span>
            </div>
            <div className="flex items-center gap-2">
              <span className="w-2.5 h-2.5 rounded-full bg-[#00D4FF]" />
              <span>
                {fitness.rings.stand_hrs}/{fitness.rings.stand_goal} hrs
              </span>
            </div>
          </div>
          <ActivityRingsSVG rings={fitness.rings} size={104} />
        </div>

        <div className="mt-5 grid grid-cols-2 gap-4 pt-4 border-t border-[var(--border-subtle)]">
          <div>
            <div className="text-xs text-[var(--text-muted)]">{t.steps}</div>
            <div className="mt-0.5 text-lg font-bold tabular-nums">
              {fitness.steps.toLocaleString()}
            </div>
            <div className="text-xs text-[var(--text-muted)] tabular-nums">
              {t.avg}: {fitness.steps_avg_7d.toLocaleString()}
            </div>
          </div>
          <div>
            <div className="text-xs text-[var(--text-muted)]">{t.cardioFitness}</div>
            <div className="mt-0.5 text-lg font-bold tabular-nums">
              {fitness.vo2_max} <span className="text-xs font-semibold">VO₂ max</span>
            </div>
            <div className="text-xs text-[var(--text-muted)]">{fitness.vo2_level}</div>
          </div>
        </div>
      </section>

      <p className="px-2 text-[11px] leading-relaxed text-[var(--text-muted)] text-center">
        {t.disclaimer}
      </p>
    </div>
  );
}
