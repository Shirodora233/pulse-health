"use client";

import React, { useState } from "react";
import { CheckCircle2, Circle, Plus, Utensils } from "lucide-react";
import { MacroRingSVG } from "./Rings";
import { DateStrip } from "./DateStrip";
import { getDict } from "@/lib/i18n";
import type { FoodDailyResponse, Locale } from "@/lib/types";

interface FoodViewProps {
  data: FoodDailyResponse;
  selectedDate: string;
  locale: Locale;
  onSelectDate: (d: string) => void;
  onTogglePlan: (planId: string) => Promise<void>;
  onAddMeal: (payload: {
    title: string;
    meal_type: string;
    calories_kcal: number;
    protein_g: number;
    fat_g: number;
    carbs_g: number;
    fiber_g: number;
  }) => Promise<void>;
}

export function FoodView({
  data,
  selectedDate,
  locale,
  onSelectDate,
  onTogglePlan,
  onAddMeal,
}: FoodViewProps) {
  const t = getDict(locale);
  const [showAdd, setShowAdd] = useState(false);
  const [title, setTitle] = useState("");
  const [kcal, setKcal] = useState("450");
  const [protein, setProtein] = useState("30");
  const [fat, setFat] = useState("14");
  const [carbs, setCarbs] = useState("48");
  const [submitting, setSubmitting] = useState(false);

  const doneCount = data.plans.filter((p) => p.is_completed).length;

  const macroBars = [
    { label: t.fat, color: "#FF9500", value: data.totals.fat_g, goal: data.goals.fat_goal_g },
    { label: t.protein, color: "#34C759", value: data.totals.protein_g, goal: data.goals.protein_goal_g },
    { label: t.carbs, color: "#2D7FF9", value: data.totals.carbs_g, goal: data.goals.carbs_goal_g },
    { label: t.fiber, color: "#4B659A", value: data.totals.fiber_g, goal: data.goals.fiber_goal_g },
  ];

  async function handleAdd(e: React.FormEvent) {
    e.preventDefault();
    if (!title.trim()) return;
    setSubmitting(true);
    try {
      await onAddMeal({
        title: title.trim(),
        meal_type: "meal",
        calories_kcal: parseFloat(kcal) || 450,
        protein_g: parseFloat(protein) || 0,
        fat_g: parseFloat(fat) || 0,
        carbs_g: parseFloat(carbs) || 0,
        fiber_g: 6,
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

      {/* Hero Macro Ring */}
      <div className="flex justify-center py-2">
        <MacroRingSVG macros={data.totals} size={210} showCenter />
      </div>

      {/* AI Nutrition Summary */}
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

      {/* Macro Bars */}
      <section className="space-y-3 px-1">
        {macroBars.map((bar) => {
          const pct = Math.min((bar.value / Math.max(bar.goal, 1)) * 100, 100);
          return (
            <div key={bar.label} className="grid grid-cols-[84px_1fr_64px] items-center gap-3 text-sm">
              <div className="flex items-center gap-2 font-medium">
                <span className="w-2.5 h-2.5 rounded-full shrink-0" style={{ backgroundColor: bar.color }} />
                <span className="truncate">{bar.label}</span>
              </div>
              <div className="h-2 rounded-full bg-[var(--bg-track)] overflow-hidden">
                <div
                  className="h-full rounded-full transition-all duration-500"
                  style={{ width: `${Math.max(pct, 3)}%`, backgroundColor: bar.color }}
                />
              </div>
              <span className="text-right font-semibold tabular-nums text-[13px]">
                {Math.round(bar.value)}g
              </span>
            </div>
          );
        })}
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

      {/* Recent Meals */}
      <section className="space-y-2.5">
        <div className="flex items-center justify-between px-1">
          <h2 className="text-lg font-bold">{t.recentMeals}</h2>
          <button
            type="button"
            onClick={() => setShowAdd((v) => !v)}
            className="inline-flex items-center gap-1 text-xs font-semibold text-[#0068DA]"
          >
            <Plus className="w-4 h-4" />
            {t.addMeal}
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
              placeholder={locale === "en-US" ? "e.g. Grilled Salmon Bowl" : "例如：香煎三文鱼能量碗"}
              className="w-full rounded-xl bg-[var(--bg-card-soft)] px-3 py-2 text-sm border border-[var(--border-subtle)] outline-none"
            />
            <div className="grid grid-cols-2 gap-2.5 text-xs">
              <label className="block space-y-1">
                <span className="text-[11px] font-medium text-[var(--text-muted)]">
                  {locale === "en-US" ? "Calories (kcal)" : "热量 (kcal)"}
                </span>
                <input
                  type="number"
                  min={0}
                  value={kcal}
                  onChange={(e) => setKcal(e.target.value)}
                  className="w-full rounded-xl bg-[var(--bg-card-soft)] px-2.5 py-2 text-sm border border-[var(--border-subtle)] tabular-nums"
                />
              </label>
              <label className="block space-y-1">
                <span className="text-[11px] font-medium text-[var(--text-muted)]">
                  {t.protein} (g)
                </span>
                <input
                  type="number"
                  min={0}
                  value={protein}
                  onChange={(e) => setProtein(e.target.value)}
                  className="w-full rounded-xl bg-[var(--bg-card-soft)] px-2.5 py-2 text-sm border border-[var(--border-subtle)] tabular-nums"
                />
              </label>
              <label className="block space-y-1">
                <span className="text-[11px] font-medium text-[var(--text-muted)]">
                  {t.fat} (g)
                </span>
                <input
                  type="number"
                  min={0}
                  value={fat}
                  onChange={(e) => setFat(e.target.value)}
                  className="w-full rounded-xl bg-[var(--bg-card-soft)] px-2.5 py-2 text-sm border border-[var(--border-subtle)] tabular-nums"
                />
              </label>
              <label className="block space-y-1">
                <span className="text-[11px] font-medium text-[var(--text-muted)]">
                  {t.carbs} (g)
                </span>
                <input
                  type="number"
                  min={0}
                  value={carbs}
                  onChange={(e) => setCarbs(e.target.value)}
                  className="w-full rounded-xl bg-[var(--bg-card-soft)] px-2.5 py-2 text-sm border border-[var(--border-subtle)] tabular-nums"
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
          {data.meals.map((m) => (
            <div key={m.id} className="flex items-center justify-between px-4 py-3.5">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-full bg-[var(--bg-card-soft)] flex items-center justify-center text-[var(--text-primary)]">
                  <Utensils className="w-4 h-4" />
                </div>
                <div>
                  <div className="text-[15px] font-semibold">{m.title}</div>
                  <div className="text-xs text-[var(--text-muted)] tabular-nums">
                    {Math.round(m.macros.protein_g)}g P · {Math.round(m.macros.fat_g)}g F · {Math.round(m.macros.carbs_g)}g C
                  </div>
                </div>
              </div>
              <span className="text-sm font-bold tabular-nums">
                {Math.round(m.macros.calories_kcal)} kcal
              </span>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
