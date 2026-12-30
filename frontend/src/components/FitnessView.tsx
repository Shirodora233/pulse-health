"use client";

import React, { useState } from "react";
import { Activity, CheckCircle2, Circle, Footprints, Plus } from "lucide-react";
import { ActivityRingsSVG } from "./Rings";
import { DateStrip } from "./DateStrip";
import { SwipeableRow } from "./SwipeableRow";
import { getDict } from "@/lib/i18n";
import type { FitnessDailyResponse, Locale, PlanItem, WorkoutItem } from "@/lib/types";

interface FitnessViewProps {
  data: FitnessDailyResponse;
  selectedDate: string;
  locale: Locale;
  onSelectDate: (d: string) => void;
  onTogglePlan: (planId: string) => Promise<void>;
  onAddPlan: (payload: {
    module: "fitness";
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
  onAddWorkout: (payload: { title: string; category: string; duration_min: number }) => Promise<void>;
  onUpdateWorkout: (
    workoutId: string,
    payload: { title: string; category: string; duration_min: number; calories_kcal: number }
  ) => Promise<void>;
  onDeleteWorkout: (workoutId: string) => Promise<void>;
}

export function FitnessView({
  data,
  selectedDate,
  locale,
  onSelectDate,
  onTogglePlan,
  onAddPlan,
  onUpdatePlan,
  onDeletePlan,
  onAddWorkout,
  onUpdateWorkout,
  onDeleteWorkout,
}: FitnessViewProps) {
  const t = getDict(locale);
  const en = locale === "en-US";

  // Plan add/edit state
  const [showPlanForm, setShowPlanForm] = useState(false);
  const [editingPlan, setEditingPlan] = useState<PlanItem | null>(null);
  const [planTitle, setPlanTitle] = useState("");
  const [planSubtitle, setPlanSubtitle] = useState("");
  const [planTarget, setPlanTarget] = useState("20");
  const [planUnit, setPlanUnit] = useState("min");

  // Workout add/edit state
  const [showWorkoutForm, setShowWorkoutForm] = useState(false);
  const [editingWorkout, setEditingWorkout] = useState<WorkoutItem | null>(null);
  const [title, setTitle] = useState("");
  const [duration, setDuration] = useState("20");
  const [calories, setCalories] = useState("100");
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

  function openNewPlan() {
    setEditingPlan(null);
    setPlanTitle("");
    setPlanSubtitle("");
    setPlanTarget("20");
    setPlanUnit("min");
    setShowPlanForm((v) => (editingPlan ? true : !v));
  }

  function openEditPlan(plan: PlanItem) {
    setEditingPlan(plan);
    setPlanTitle(plan.title);
    setPlanSubtitle(plan.subtitle);
    setPlanTarget(String(Math.round(plan.target_value)));
    setPlanUnit(plan.unit || "min");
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
        target_value: parseFloat(planTarget) || 20,
        unit: planUnit.trim() || "min",
      };
      if (editingPlan) {
        await onUpdatePlan(editingPlan.id, payload);
      } else {
        await onAddPlan({ module: "fitness", plan_date: selectedDate, ...payload });
      }
      setShowPlanForm(false);
      setEditingPlan(null);
    } finally {
      setSubmitting(false);
    }
  }

  function openNewWorkout() {
    setEditingWorkout(null);
    setTitle("");
    setCategory("walk");
    setDuration("20");
    setCalories("100");
    setShowWorkoutForm((v) => (editingWorkout ? true : !v));
  }

  function openEditWorkout(w: WorkoutItem) {
    setEditingWorkout(w);
    setTitle(w.title);
    setCategory(w.category);
    setDuration(String(w.duration_min));
    setCalories(String(Math.round(w.calories_kcal)));
    setShowWorkoutForm(true);
  }

  async function handleWorkoutSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!title.trim()) return;
    setSubmitting(true);
    try {
      if (editingWorkout) {
        await onUpdateWorkout(editingWorkout.id, {
          title: title.trim(),
          category,
          duration_min: Math.max(parseInt(duration, 10) || 20, 1),
          calories_kcal: Math.max(parseFloat(calories) || 0, 0),
        });
      } else {
        await onAddWorkout({
          title: title.trim(),
          category,
          duration_min: Math.max(parseInt(duration, 10) || 20, 1),
        });
      }
      setShowWorkoutForm(false);
      setEditingWorkout(null);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="space-y-5 pb-40">
      <DateStrip selectedDate={selectedDate} onSelectDate={onSelectDate} />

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
              {editingPlan ? (en ? "Edit Plan" : "编辑计划") : en ? "New Fitness Plan" : "新增运动计划"}
            </div>
            <input
              type="text"
              required
              value={planTitle}
              onChange={(e) => setPlanTitle(e.target.value)}
              placeholder={en ? "Plan title (e.g. Evening Stretch)" : "计划名称（如：晚间拉伸）"}
              className="w-full rounded-xl bg-[var(--bg-card-soft)] px-3 py-2 text-sm border border-[var(--border-subtle)] outline-none"
            />
            <input
              type="text"
              value={planSubtitle}
              onChange={(e) => setPlanSubtitle(e.target.value)}
              placeholder={en ? "Notes (optional)" : "备注说明（可选，如：低强度 HRV 恢复）"}
              className="w-full rounded-xl bg-[var(--bg-card-soft)] px-3 py-2 text-sm border border-[var(--border-subtle)] outline-none"
            />
            <div className="grid grid-cols-2 gap-2.5">
              <label className="block space-y-1">
                <span className="text-[11px] font-medium text-[var(--text-muted)]">
                  {en ? "Target" : "目标数值"}
                </span>
                <input
                  type="number"
                  min={1}
                  value={planTarget}
                  onChange={(e) => setPlanTarget(e.target.value)}
                  className="w-full rounded-xl bg-[var(--bg-card-soft)] px-3 py-2 text-sm border border-[var(--border-subtle)] tabular-nums"
                />
              </label>
              <label className="block space-y-1">
                <span className="text-[11px] font-medium text-[var(--text-muted)]">
                  {en ? "Unit" : "单位"}
                </span>
                <select
                  value={planUnit}
                  onChange={(e) => setPlanUnit(e.target.value)}
                  className="w-full rounded-xl bg-[var(--bg-card-soft)] px-3 py-2 text-sm border border-[var(--border-subtle)]"
                >
                  <option value="min">min / 分钟</option>
                  <option value="cal">cal / 大卡</option>
                </select>
              </label>
            </div>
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
          {en ? "Tip: Swipe left on any item to edit or delete." : "提示：向左滑动任意计划或记录可编辑、删除。"}
        </p>
      </section>

      {/* Recent Activity */}
      <section className="space-y-2.5">
        <div className="flex items-center justify-between px-1">
          <h2 className="text-lg font-bold">{t.recentActivity}</h2>
          <button
            type="button"
            onClick={openNewWorkout}
            className="inline-flex items-center gap-1 text-xs font-semibold text-[#0068DA]"
          >
            <Plus className="w-4 h-4" />
            {t.addWorkout}
          </button>
        </div>

        {showWorkoutForm && (
          <form
            onSubmit={handleWorkoutSubmit}
            className="rounded-[18px] bg-[var(--bg-card)] border border-[var(--border-subtle)] p-4 space-y-3"
          >
            <div className="text-xs font-bold text-[var(--text-secondary)]">
              {editingWorkout ? (en ? "Edit Workout" : "编辑运动记录") : t.addWorkout}
            </div>
            <input
              type="text"
              required
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder={en ? "e.g. Evening Walk" : "例如：晚间快走"}
              className="w-full rounded-xl bg-[var(--bg-card-soft)] px-3 py-2 text-sm border border-[var(--border-subtle)] outline-none"
            />
            <div className={`grid gap-2.5 ${editingWorkout ? "grid-cols-3" : "grid-cols-2"}`}>
              <label className="block space-y-1">
                <span className="text-[11px] font-medium text-[var(--text-muted)]">
                  {en ? "Category" : "运动类型"}
                </span>
                <select
                  value={category}
                  onChange={(e) => setCategory(e.target.value)}
                  className="w-full rounded-xl bg-[var(--bg-card-soft)] px-2.5 py-2 text-sm border border-[var(--border-subtle)]"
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
                  {en ? "Duration (min)" : "时长 (分钟)"}
                </span>
                <input
                  type="number"
                  min={1}
                  max={300}
                  value={duration}
                  onChange={(e) => setDuration(e.target.value)}
                  className="w-full rounded-xl bg-[var(--bg-card-soft)] px-2.5 py-2 text-sm border border-[var(--border-subtle)] tabular-nums"
                />
              </label>
              {editingWorkout && (
                <label className="block space-y-1">
                  <span className="text-[11px] font-medium text-[var(--text-muted)]">
                    {en ? "Calories (cal)" : "消耗 (cal)"}
                  </span>
                  <input
                    type="number"
                    min={0}
                    value={calories}
                    onChange={(e) => setCalories(e.target.value)}
                    className="w-full rounded-xl bg-[var(--bg-card-soft)] px-2.5 py-2 text-sm border border-[var(--border-subtle)] tabular-nums"
                  />
                </label>
              )}
            </div>
            <div className="flex gap-2">
              <button
                type="submit"
                disabled={submitting}
                className="flex-1 rounded-xl bg-[#0068DA] text-white py-2 text-sm font-semibold disabled:opacity-60"
              >
                {editingWorkout ? (en ? "Save" : "保存修改") : t.confirmAction}
              </button>
              <button
                type="button"
                onClick={() => {
                  setShowWorkoutForm(false);
                  setEditingWorkout(null);
                }}
                className="px-4 rounded-xl bg-[var(--bg-track)] text-[var(--text-secondary)] text-sm font-semibold"
              >
                {t.cancelAction}
              </button>
            </div>
          </form>
        )}

        <div className="rounded-[20px] bg-[var(--bg-card)] border border-[var(--border-subtle)] divide-y divide-[var(--border-subtle)] overflow-hidden">
          {data.workouts.map((w) => (
            <SwipeableRow
              key={w.id}
              editLabel={en ? "Edit" : "编辑"}
              deleteLabel={en ? "Delete" : "删除"}
              onEdit={() => openEditWorkout(w)}
              onDelete={() => onDeleteWorkout(w.id)}
            >
              <div className="flex items-center justify-between px-4 py-3.5">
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
            </SwipeableRow>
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
