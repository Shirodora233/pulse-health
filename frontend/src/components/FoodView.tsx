"use client";

import React, { useState } from "react";
import { CheckCircle2, Circle, Plus, Utensils } from "lucide-react";
import { MacroRingSVG } from "./Rings";
import { DateStrip } from "./DateStrip";
import { SwipeableRow } from "./SwipeableRow";
import { getDict } from "@/lib/i18n";
import type { FoodDailyResponse, Locale, MealItem, PlanItem } from "@/lib/types";

interface FoodViewProps {
  data: FoodDailyResponse;
  selectedDate: string;
  locale: Locale;
  onSelectDate: (d: string) => void;
  onTogglePlan: (planId: string) => Promise<void>;
  onAddPlan: (payload: {
    module: "food";
    plan_date: string;
    title: string;
    subtitle: string;
    target_value: number;
    unit: string;
  }) => Promise<void>;
  onUpdatePlan: (
    planId: string,
    payload: { title: string; subtitle: string; target_value: number; unit: string }
  ) => Promise<void>;
  onDeletePlan: (planId: string) => Promise<void>;
  onAddMeal: (payload: {
    title: string;
    meal_type: string;
    calories_kcal: number;
    protein_g: number;
    fat_g: number;
    carbs_g: number;
    fiber_g: number;
  }) => Promise<void>;
  onUpdateMeal: (
    mealId: string,
    payload: {
      title: string;
      calories_kcal: number;
      protein_g: number;
      fat_g: number;
      carbs_g: number;
    }
  ) => Promise<void>;
  onDeleteMeal: (mealId: string) => Promise<void>;
}

export function FoodView({
  data,
  selectedDate,
  locale,
  onSelectDate,
  onTogglePlan,
  onAddPlan,
  onUpdatePlan,
  onDeletePlan,
  onAddMeal,
  onUpdateMeal,
  onDeleteMeal,
}: FoodViewProps) {
  const t = getDict(locale);
  const en = locale === "en-US";

  // Plan add/edit state
  const [showPlanForm, setShowPlanForm] = useState(false);
  const [editingPlan, setEditingPlan] = useState<PlanItem | null>(null);
  const [planTitle, setPlanTitle] = useState("");
  const [planSubtitle, setPlanSubtitle] = useState("");
  const [planTarget, setPlanTarget] = useState("450");

  // Meal add/edit state
  const [showMealForm, setShowMealForm] = useState(false);
  const [editingMeal, setEditingMeal] = useState<MealItem | null>(null);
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

  function openNewPlan() {
    setEditingPlan(null);
    setPlanTitle("");
    setPlanSubtitle("");
    setPlanTarget("450");
    setShowPlanForm((v) => (editingPlan ? true : !v));
  }

  function openEditPlan(plan: PlanItem) {
    setEditingPlan(plan);
    setPlanTitle(plan.title);
    setPlanSubtitle(plan.subtitle);
    setPlanTarget(String(Math.round(plan.target_value)));
    setShowPlanForm(true);
  }

  async function handlePlanSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!planTitle.trim()) return;
    setSubmitting(true);
    try {
      const payload = {
        title: planTitle.trim(),
        subtitle: planSubtitle.trim(),
        target_value: parseFloat(planTarget) || 450,
        unit: "kcal",
      };
      if (editingPlan) {
        await onUpdatePlan(editingPlan.id, payload);
      } else {
        await onAddPlan({ module: "food", plan_date: selectedDate, ...payload });
      }
      setShowPlanForm(false);
      setEditingPlan(null);
    } finally {
      setSubmitting(false);
    }
  }

  function openNewMeal() {
    setEditingMeal(null);
    setTitle("");
    setKcal("450");
    setProtein("30");
    setFat("14");
    setCarbs("48");
    setShowMealForm((v) => (editingMeal ? true : !v));
  }

  function openEditMeal(m: MealItem) {
    setEditingMeal(m);
    setTitle(m.title);
    setKcal(String(Math.round(m.macros.calories_kcal)));
    setProtein(String(Math.round(m.macros.protein_g)));
    setFat(String(Math.round(m.macros.fat_g)));
    setCarbs(String(Math.round(m.macros.carbs_g)));
    setShowMealForm(true);
  }

  async function handleMealSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!title.trim()) return;
    setSubmitting(true);
    try {
      if (editingMeal) {
        await onUpdateMeal(editingMeal.id, {
          title: title.trim(),
          calories_kcal: parseFloat(kcal) || 0,
          protein_g: parseFloat(protein) || 0,
          fat_g: parseFloat(fat) || 0,
          carbs_g: parseFloat(carbs) || 0,
        });
      } else {
        await onAddMeal({
          title: title.trim(),
          meal_type: "meal",
          calories_kcal: parseFloat(kcal) || 450,
          protein_g: parseFloat(protein) || 0,
          fat_g: parseFloat(fat) || 0,
          carbs_g: parseFloat(carbs) || 0,
          fiber_g: 6,
        });
      }
      setShowMealForm(false);
      setEditingMeal(null);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="space-y-5 pb-40">
      <DateStrip selectedDate={selectedDate} onSelectDate={onSelectDate} />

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
          <div className="flex items-baseline gap-2">
            <h2 className="text-lg font-bold">{t.todaysPlan}</h2>
            <span className="text-xs text-[var(--text-muted)] tabular-nums">
              {doneCount}/{data.plans.length}
            </span>
          </div>
          <button
            type="button"
            onClick={openNewPlan}
            className="inline-flex items-center gap-1 text-xs font-semibold text-[#0068DA]"
          >
            <Plus className="w-4 h-4" />
            {en ? "Add Plan" : "添加计划"}
          </button>
        </div>

        {showPlanForm && (
          <form
            onSubmit={handlePlanSubmit}
            className="rounded-[18px] bg-[var(--bg-card)] border border-[var(--border-subtle)] p-4 space-y-3"
          >
            <div className="text-xs font-bold text-[var(--text-secondary)]">
              {editingPlan ? (en ? "Edit Meal Plan" : "编辑饮食计划") : en ? "New Meal Plan" : "新增饮食计划"}
            </div>
            <input
              type="text"
              required
              value={planTitle}
              onChange={(e) => setPlanTitle(e.target.value)}
              placeholder={en ? "Plan title (e.g. High-Protein Dinner)" : "计划名称（如：高蛋白清淡晚餐）"}
              className="w-full rounded-xl bg-[var(--bg-card-soft)] px-3 py-2 text-sm border border-[var(--border-subtle)] outline-none"
            />
            <input
              type="text"
              value={planSubtitle}
              onChange={(e) => setPlanSubtitle(e.target.value)}
              placeholder={en ? "Notes (optional)" : "备注说明（可选，如：鱼肉 + 时蔬）"}
              className="w-full rounded-xl bg-[var(--bg-card-soft)] px-3 py-2 text-sm border border-[var(--border-subtle)] outline-none"
            />
            <label className="block space-y-1">
              <span className="text-[11px] font-medium text-[var(--text-muted)]">
                {en ? "Target Calories (kcal)" : "目标热量 (kcal)"}
              </span>
              <input
                type="number"
                min={50}
                value={planTarget}
                onChange={(e) => setPlanTarget(e.target.value)}
                className="w-full rounded-xl bg-[var(--bg-card-soft)] px-3 py-2 text-sm border border-[var(--border-subtle)] tabular-nums"
              />
            </label>
            <div className="flex gap-2">
              <button
                type="submit"
                disabled={submitting}
                className="flex-1 rounded-xl bg-[#0068DA] text-white py-2 text-sm font-semibold disabled:opacity-60"
              >
                {editingPlan ? (en ? "Save" : "保存修改") : t.confirmAction}
              </button>
              <button
                type="button"
                onClick={() => {
                  setShowPlanForm(false);
                  setEditingPlan(null);
                }}
                className="px-4 rounded-xl bg-[var(--bg-track)] text-[var(--text-secondary)] text-sm font-semibold"
              >
                {t.cancelAction}
              </button>
            </div>
          </form>
        )}

        <div className="rounded-[20px] bg-[var(--bg-card)] border border-[var(--border-subtle)] divide-y divide-[var(--border-subtle)] overflow-hidden">
          {data.plans.map((plan) => (
            <SwipeableRow
              key={plan.id}
              editLabel={en ? "Edit" : "编辑"}
              deleteLabel={en ? "Delete" : "删除"}
              onEdit={() => openEditPlan(plan)}
              onDelete={() => onDeletePlan(plan.id)}
            >
              <button
                type="button"
                onClick={() => onTogglePlan(plan.id)}
                className="w-full flex items-center justify-between px-4 py-3.5 text-left hover:bg-[var(--bg-card-soft)] transition-colors"
              >
                <div className="flex items-center gap-3 min-w-0">
                  {plan.is_completed ? (
                    <CheckCircle2 className="w-5 h-5 text-[#34C759] shrink-0" />
                  ) : (
                    <Circle className="w-5 h-5 text-[var(--text-muted)] shrink-0" />
                  )}
                  <div className="min-w-0">
                    <div className="flex items-center gap-1.5">
                      <span className={`text-[15px] font-semibold truncate ${plan.is_completed ? "line-through text-[var(--text-muted)]" : ""}`}>
                        {plan.title}
                      </span>
                      {plan.is_completed && plan.linked_log_id && (
                        <span className="shrink-0 text-[10px] font-semibold px-1.5 py-0.5 rounded-full bg-[#34C759]/12 text-[#34C759]">
                          {en ? "Synced" : "已同步记录"}
                        </span>
                      )}
                    </div>
                    <div className="text-xs text-[var(--text-muted)] truncate">{plan.subtitle}</div>
                  </div>
                </div>
                <span className="text-sm font-semibold tabular-nums text-[var(--text-secondary)] shrink-0 ml-2">
                  {Math.round(plan.target_value)} {plan.unit}
                </span>
              </button>
            </SwipeableRow>
          ))}
        </div>
        <p className="px-1 text-[11px] text-[var(--text-muted)]">
          {en ? "Tip: Swipe left on any item to edit or delete." : "提示：向左滑动任意计划或餐食可编辑、删除。"}
        </p>
      </section>

      {/* Recent Meals */}
      <section className="space-y-2.5">
        <div className="flex items-center justify-between px-1">
          <h2 className="text-lg font-bold">{t.recentMeals}</h2>
          <button
            type="button"
            onClick={openNewMeal}
            className="inline-flex items-center gap-1 text-xs font-semibold text-[#0068DA]"
          >
            <Plus className="w-4 h-4" />
            {t.addMeal}
          </button>
        </div>

        {showMealForm && (
          <form
            onSubmit={handleMealSubmit}
            className="rounded-[18px] bg-[var(--bg-card)] border border-[var(--border-subtle)] p-4 space-y-3"
          >
            <div className="text-xs font-bold text-[var(--text-secondary)]">
              {editingMeal ? (en ? "Edit Meal" : "编辑餐食记录") : t.addMeal}
            </div>
            <input
              type="text"
              required
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder={en ? "e.g. Grilled Salmon Bowl" : "例如：香煎三文鱼能量碗"}
              className="w-full rounded-xl bg-[var(--bg-card-soft)] px-3 py-2 text-sm border border-[var(--border-subtle)] outline-none"
            />
            <div className="grid grid-cols-2 gap-2.5 text-xs">
              <label className="block space-y-1">
                <span className="text-[11px] font-medium text-[var(--text-muted)]">
                  {en ? "Calories (kcal)" : "热量 (kcal)"}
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
            <div className="flex gap-2">
              <button
                type="submit"
                disabled={submitting}
                className="flex-1 rounded-xl bg-[#0068DA] text-white py-2 text-sm font-semibold disabled:opacity-60"
              >
                {editingMeal ? (en ? "Save" : "保存修改") : t.confirmAction}
              </button>
              <button
                type="button"
                onClick={() => {
                  setShowMealForm(false);
                  setEditingMeal(null);
                }}
                className="px-4 rounded-xl bg-[var(--bg-track)] text-[var(--text-secondary)] text-sm font-semibold"
              >
                {t.cancelAction}
              </button>
            </div>
          </form>
        )}

        <div className="rounded-[20px] bg-[var(--bg-card)] border border-[var(--border-subtle)] divide-y divide-[var(--border-subtle)] overflow-hidden">
          {data.meals.map((m) => (
            <SwipeableRow
              key={m.id}
              editLabel={en ? "Edit" : "编辑"}
              deleteLabel={en ? "Delete" : "删除"}
              onEdit={() => openEditMeal(m)}
              onDelete={() => onDeleteMeal(m.id)}
            >
              <div className="flex items-center justify-between px-4 py-3.5">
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
            </SwipeableRow>
          ))}
        </div>
      </section>
    </div>
  );
}
