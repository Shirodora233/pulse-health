"use client";

import React, { useState } from "react";
import { CheckCircle2, Circle, Footprints, Plus, Activity } from "lucide-react";
import { ActivityRingsSVG } from "./Rings";
import { DateStrip } from "./DateStrip";
import { getDict } from "@/lib/i18n";
import type { FitnessDailyResponse, Locale } from "@/lib/types";

interface FitnessViewProps {
  data: FitnessDailyResponse;
  selectedDate: string;
  locale: Locale;
  onSelectDate: (d: string) => void;
  onTogglePlan: (planId: string) => Promise<void>;
  onAddWorkout: (payload: { title: string; category: string; duration_min: number }) => Promise<void>;
}

export function FitnessView({
  data,
  selectedDate,
  locale,
  onSelectDate,
  onTogglePlan,
  onAddWorkout,
}: FitnessViewProps) {
  const t = getDict(locale);
  const [showAdd, setShowAdd] = useState(false);
  const [title, setTitle] = useState("");
  const [duration, setDuration] = useState("20");
  const [category, setCategory] = useState("walk");
  const [submitting, setSubmitting] = useState(false);

  const doneCount = data.plans.filter((p) => p.is_completed).length;

  const bars = [
    {
      label: t.move,
      color: "#FA114F",
      valueText: `${Math.round(data.rings.move_kcal)}/${Math.round(data.rings.move_goal)} cal`,
      pct: Math.min(data.rings.move_ratio * 100, 100),
    },
    {
      label: t.exercise,
      color: "#92E82A",
      valueText: `${data.rings.exercise_min}/${data.rings.exercise_goal} min`,
      pct: Math.min(data.rings.exercise_ratio * 100, 100),
    },
    {
      label: t.stand,
      color: "#00D4FF",
      valueText: `${data.rings.stand_hrs}/${data.rings.stand_goal} hrs`,
      pct: Math.min(data.rings.stand_ratio * 100, 100),
    },
    {
      label: t.steps,
      color: "#4B659A",
      valueText: data.steps.toLocaleString(),
      pct: Math.min((data.steps / Math.max(data.steps_goal, 1)) * 100, 100),
    },
  ];

  async function handleAdd(e: React.FormEvent) {
    e.preventDefault();
    if (!title.trim()) return;
    setSubmitting(true);
    try {
      await onAddWorkout({
        title: title.trim(),
        category,
        duration_min: Math.max(parseInt(duration, 10) || 20, 1),
      });
      setTitle("");
      setShowAdd(false);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="space-y-5 pb-40">
      <DateStrip selectedDate={selectedDate} onSelectDate={onSelectDate} />

      {/* Hero Activity Rings */}
      <div className="flex justify-center py-2">
        <ActivityRingsSVG rings={data.rings} size={210} showCenter />
      </div>

      {/* AI Summary */}
      <section
        key={`${data.summary.title}|${data.summary.body}`}
        className={`px-1 animate-insight-reveal transition-opacity duration-300 ${
          data.summary.needs_ai_refresh ? "opacity-75" : "opacity-100"
        }`}
      >
        <h1 className="text-[24px] font-bold tracking-tight">{data.summary.title}</h1>
        <p className="mt-1.5 text-[14px] leading-relaxed text-[var(--text-secondary)]">
          {data.summary.body}
        </p>
      </section>

      {/* Metric Bars */}
      <section className="space-y-3 px-1">
        {bars.map((bar) => (
          <div key={bar.label} className="grid grid-cols-[84px_1fr_92px] items-center gap-3 text-sm">
            <div className="flex items-center gap-2 font-medium">
              <span className="w-2.5 h-2.5 rounded-full shrink-0" style={{ backgroundColor: bar.color }} />
              <span className="truncate">{bar.label}</span>
            </div>
            <div className="h-2 rounded-full bg-[var(--bg-track)] overflow-hidden">
              <div
                className="h-full rounded-full transition-all duration-500"
                style={{ width: `${Math.max(bar.pct, 3)}%`, backgroundColor: bar.color }}
              />
            </div>
            <span className="text-right font-semibold tabular-nums text-[13px]">{bar.valueText}</span>
          </div>
        ))}
      </section>

      {/* Today's Plan */}
      <section className="space-y-2.5">
        <div className="flex items-center justify-between px-1">
          <h2 className="text-lg font-bold">{t.todaysPlan}</h2>
          <span className="text-xs text-[var(--text-muted)] tabular-nums">
            {doneCount} / {data.plans.length} {t.doneOf}
          </span>
        </div>
        <div className="rounded-[20px] bg-[var(--bg-card)] border border-[var(--border-subtle)] divide-y divide-[var(--border-subtle)]">
          {data.plans.map((plan) => (
            <button
              key={plan.id}
              type="button"
              onClick={() => onTogglePlan(plan.id)}
              className="w-full flex items-center justify-between px-4 py-3.5 text-left hover:bg-[var(--bg-card-soft)] transition-colors first:rounded-t-[20px] last:rounded-b-[20px]"
            >
              <div className="flex items-center gap-3">
                {plan.is_completed ? (
                  <CheckCircle2 className="w-5 h-5 text-[#34C759] shrink-0" />
                ) : (
                  <Circle className="w-5 h-5 text-[var(--text-muted)] shrink-0" />
                )}
                <div>
                  <div className="flex items-center gap-1.5">
                    <span className={`text-[15px] font-semibold ${plan.is_completed ? "line-through text-[var(--text-muted)]" : ""}`}>
                      {plan.title}
                    </span>
                    {plan.is_completed && plan.linked_log_id && (
                      <span className="text-[10px] font-semibold px-1.5 py-0.5 rounded-full bg-[#34C759]/12 text-[#34C759]">
                        {locale === "en-US" ? "Synced" : "已同步记录"}
                      </span>
                    )}
                  </div>
                  <div className="text-xs text-[var(--text-muted)]">{plan.subtitle}</div>
                </div>
              </div>
              <span className="text-sm font-semibold tabular-nums text-[var(--text-secondary)]">
                {Math.round(plan.target_value)} {plan.unit}
              </span>
            </button>
          ))}
        </div>
      </section>

      {/* Recent Activity */}
      <section className="space-y-2.5">
        <div className="flex items-center justify-between px-1">
          <h2 className="text-lg font-bold">{t.recentActivity}</h2>
          <button
            type="button"
            onClick={() => setShowAdd((v) => !v)}
            className="inline-flex items-center gap-1 text-xs font-semibold text-[#0068DA]"
          >
            <Plus className="w-4 h-4" />
            {t.addWorkout}
          </button>
        </div>

        {showAdd && (
          <form
            onSubmit={handleAdd}
            className="rounded-[18px] bg-[var(--bg-card)] border border-[var(--border-subtle)] p-4 space-y-3"
          >
            <input
              type="text"
              required
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder={locale === "en-US" ? "e.g. Evening Walk" : "例如：晚间快走"}
              className="w-full rounded-xl bg-[var(--bg-card-soft)] px-3 py-2 text-sm border border-[var(--border-subtle)] outline-none"
            />
            <div className="grid grid-cols-2 gap-2.5">
              <label className="block space-y-1">
                <span className="text-[11px] font-medium text-[var(--text-muted)]">
                  {locale === "en-US" ? "Category" : "运动类型"}
                </span>
                <select
                  value={category}
                  onChange={(e) => setCategory(e.target.value)}
                  className="w-full rounded-xl bg-[var(--bg-card-soft)] px-3 py-2 text-sm border border-[var(--border-subtle)]"
                >
                  <option value="walk">Walk / 步行</option>
                  <option value="run">Run / 跑步</option>
                  <option value="stretch">Stretch / 拉伸</option>
                  <option value="cycling">Cycling / 骑行</option>
                  <option value="strength">Strength / 力量</option>
                </select>
              </label>
              <label className="block space-y-1">
                <span className="text-[11px] font-medium text-[var(--text-muted)]">
                  {locale === "en-US" ? "Duration (min)" : "时长 (分钟)"}
                </span>
                <input
                  type="number"
                  min={1}
                  max={300}
                  value={duration}
                  onChange={(e) => setDuration(e.target.value)}
                  className="w-full rounded-xl bg-[var(--bg-card-soft)] px-3 py-2 text-sm border border-[var(--border-subtle)] tabular-nums"
                />
              </label>
            </div>
            <button
              type="submit"
              disabled={submitting}
              className="w-full rounded-xl bg-[#0068DA] text-white py-2 text-sm font-semibold disabled:opacity-60"
            >
              {t.confirmAction}
            </button>
          </form>
        )}

        <div className="rounded-[20px] bg-[var(--bg-card)] border border-[var(--border-subtle)] divide-y divide-[var(--border-subtle)]">
          {data.workouts.map((w) => (
            <div key={w.id} className="flex items-center justify-between px-4 py-3.5">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-full bg-[var(--bg-card-soft)] flex items-center justify-center text-[var(--text-primary)]">
                  <Footprints className="w-5 h-5" />
                </div>
                <div>
                  <div className="text-[15px] font-semibold">{w.title}</div>
                  <div className="text-xs text-[var(--text-muted)] tabular-nums">
                    {w.duration_min} min
                    {w.distance_km ? ` · ${w.distance_km} km` : ""}
                    {w.avg_bpm ? ` · Avg ${w.avg_bpm} BPM` : ""}
                  </div>
                </div>
              </div>
              <span className="text-sm font-bold tabular-nums">{Math.round(w.calories_kcal)} cal</span>
            </div>
          ))}
          <div className="flex items-center justify-between px-4 py-3.5">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-full bg-[var(--bg-card-soft)] flex items-center justify-center text-[var(--text-primary)]">
                <Activity className="w-5 h-5" />
              </div>
              <div>
                <div className="text-[15px] font-semibold">{t.cardioFitness}</div>
                <div className="text-xs text-[var(--text-muted)]">
                  {data.vo2_level} · VO₂ max
                </div>
              </div>
            </div>
            <span className="text-sm font-bold tabular-nums">{data.vo2_max}</span>
          </div>
        </div>
      </section>
    </div>
  );
}
