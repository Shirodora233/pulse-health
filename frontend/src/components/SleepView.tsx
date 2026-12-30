"use client";

import React, { useState } from "react";
import { CheckCircle2, Circle, Moon, Pencil, Plus, Sun } from "lucide-react";
import { SleepRingSVG } from "./Rings";
import { DateStrip } from "./DateStrip";
import { SwipeableRow } from "./SwipeableRow";
import { getDict } from "@/lib/i18n";
import type { Locale, PlanItem, SleepDailyResponse } from "@/lib/types";

interface SleepViewProps {
  data: SleepDailyResponse;
  selectedDate: string;
  locale: Locale;
  onSelectDate: (d: string) => void;
  onSaveSleep: (payload: {
    sleep_date: string;
    bedtime: string;
    wake_time: string;
    duration_min: number;
    deep_min?: number;
    rem_min?: number;
    awake_min?: number;
    notes?: string;
  }) => Promise<void>;
  onTogglePlan: (planId: string) => Promise<void>;
  onAddPlan: (payload: {
    module: "sleep";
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
}

export function SleepView({
  data,
  selectedDate,
  locale,
  onSelectDate,
  onSaveSleep,
  onTogglePlan,
  onAddPlan,
  onUpdatePlan,
  onDeletePlan,
}: SleepViewProps) {
  const t = getDict(locale);
  const en = locale === "en-US";
  const s = data.sleep;

  // Sleep log form state
  const [showSleepForm, setShowSleepForm] = useState(false);
  const [bedtime, setBedtime] = useState(s?.bedtime ?? "23:15");
  const [wakeTime, setWakeTime] = useState(s?.wake_time ?? "07:00");
  const [durationHrs, setDurationHrs] = useState(s ? (s.duration_min / 60).toFixed(1) : "7.5");
  const [deepMin, setDeepMin] = useState(s ? String(s.deep_min) : "90");
  const [remMin, setRemMin] = useState(s ? String(s.rem_min) : "100");
  const [awakeMin, setAwakeMin] = useState(s ? String(s.awake_min) : "20");
  const [notes, setNotes] = useState(s?.notes ?? "");

  // Plan form state
  const [showPlanForm, setShowPlanForm] = useState(false);
  const [editingPlan, setEditingPlan] = useState<PlanItem | null>(null);
  const [planTitle, setPlanTitle] = useState("");
  const [planSubtitle, setPlanSubtitle] = useState("");
  const [planTarget, setPlanTarget] = useState("30");
  const [submitting, setSubmitting] = useState(false);

  const doneCount = data.plans.filter((p) => p.is_completed).length;

  const totalDur = Math.max(s?.duration_min ?? 420, 1);
  const stages = [
    { label: en ? "Deep" : "深睡", color: "#2D7FF9", min: s?.deep_min ?? 0 },
    { label: en ? "REM" : "快速眼动", color: "#34C759", min: s?.rem_min ?? 0 },
    { label: en ? "Light" : "浅睡", color: "#5AC8FA", min: s?.light_min ?? 0 },
    { label: en ? "Awake" : "清醒", color: "#FF9500", min: s?.awake_min ?? 0 },
  ];

  function openSleepEditor() {
    setBedtime(s?.bedtime ?? "23:15");
    setWakeTime(s?.wake_time ?? "07:00");
    setDurationHrs(s ? (s.duration_min / 60).toFixed(1) : "7.5");
    setDeepMin(s ? String(s.deep_min) : "90");
    setRemMin(s ? String(s.rem_min) : "100");
    setAwakeMin(s ? String(s.awake_min) : "20");
    setNotes(s?.notes ?? "");
    setShowSleepForm((v) => !v);
  }

  async function handleSleepSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    try {
      const durMin = Math.max(Math.round((parseFloat(durationHrs) || 7.5) * 60), 60);
      await onSaveSleep({
        sleep_date: selectedDate,
        bedtime: bedtime.trim() || "23:15",
        wake_time: wakeTime.trim() || "07:00",
        duration_min: durMin,
        deep_min: parseInt(deepMin, 10) || undefined,
        rem_min: parseInt(remMin, 10) || undefined,
        awake_min: parseInt(awakeMin, 10) || undefined,
        notes: notes.trim(),
      });
      setShowSleepForm(false);
    } finally {
      setSubmitting(false);
    }
  }

  function openNewPlan() {
    setEditingPlan(null);
    setPlanTitle("");
    setPlanSubtitle("");
    setPlanTarget("30");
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
        target_value: parseFloat(planTarget) || 30,
        unit: "min",
      };
      if (editingPlan) {
        await onUpdatePlan(editingPlan.id, payload);
      } else {
        await onAddPlan({ module: "sleep", plan_date: selectedDate, ...payload });
      }
      setShowPlanForm(false);
      setEditingPlan(null);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="space-y-5 pb-40">
      <DateStrip selectedDate={selectedDate} onSelectDate={onSelectDate} />

      {/* Hero Sleep Stage Ring */}
      <div className="flex justify-center py-2">
        <SleepRingSVG
          score={s?.sleep_score ?? 0}
          durationMin={s?.duration_min ?? 0}
          deepMin={s?.deep_min ?? 1}
          remMin={s?.rem_min ?? 1}
          lightMin={s?.light_min ?? 1}
          awakeMin={s?.awake_min ?? 0}
          size={210}
          showCenter
        />
      </div>

      {/* AI Sleep Summary */}
      <section
        key={`${data.summary.title}|${data.summary.body}`}
        className={`px-1 animate-insight-reveal transition-opacity duration-300 ${
          data.summary.needs_ai_refresh ? "opacity-75" : "opacity-100"
        }`}
      >
        <div className="flex items-center justify-between gap-2">
          <h1 className="text-[24px] font-bold tracking-tight">{data.summary.title}</h1>
          <button
            type="button"
            onClick={openSleepEditor}
            className="inline-flex items-center gap-1 text-xs font-semibold text-[#0068DA] bg-[#0068DA]/10 px-2.5 py-1.5 rounded-full shrink-0"
          >
            <Pencil className="w-3 h-3" />
            {s ? (en ? "Edit Sleep" : "编辑睡眠") : en ? "Log Sleep" : "记录睡眠"}
          </button>
        </div>
        <p className="mt-1.5 text-[14px] leading-relaxed text-[var(--text-secondary)]">
          {data.summary.body}
        </p>
      </section>

      {/* Manual Sleep Log / Edit Form */}
      {showSleepForm && (
        <form
          onSubmit={handleSleepSubmit}
          className="rounded-[20px] bg-[var(--bg-card)] border border-[var(--border-subtle)] p-4 space-y-3"
        >
          <div className="text-xs font-bold text-[var(--text-secondary)]">
            {en ? "Log / Edit Nightly Sleep" : "记录 / 编辑睡眠数据"}
          </div>
          <div className="grid grid-cols-3 gap-2.5">
            <label className="block space-y-1">
              <span className="text-[11px] font-medium text-[var(--text-muted)]">
                {en ? "Bedtime" : "入睡时间"}
              </span>
              <input
                type="time"
                value={bedtime}
                onChange={(e) => setBedtime(e.target.value)}
                className="w-full rounded-xl bg-[var(--bg-card-soft)] px-2.5 py-2 text-sm border border-[var(--border-subtle)] tabular-nums"
              />
            </label>
            <label className="block space-y-1">
              <span className="text-[11px] font-medium text-[var(--text-muted)]">
                {en ? "Wake Time" : "醒来时间"}
              </span>
              <input
                type="time"
                value={wakeTime}
                onChange={(e) => setWakeTime(e.target.value)}
                className="w-full rounded-xl bg-[var(--bg-card-soft)] px-2.5 py-2 text-sm border border-[var(--border-subtle)] tabular-nums"
              />
            </label>
            <label className="block space-y-1">
              <span className="text-[11px] font-medium text-[var(--text-muted)]">
                {en ? "Hours" : "总时长 (h)"}
              </span>
              <input
                type="number"
                step="0.1"
                min="1"
                max="16"
                value={durationHrs}
                onChange={(e) => setDurationHrs(e.target.value)}
                className="w-full rounded-xl bg-[var(--bg-card-soft)] px-2.5 py-2 text-sm border border-[var(--border-subtle)] tabular-nums"
              />
            </label>
          </div>
          <div className="grid grid-cols-3 gap-2.5">
            <label className="block space-y-1">
              <span className="text-[11px] font-medium text-[var(--text-muted)]">
                {en ? "Deep (min)" : "深睡 (分)"}
              </span>
              <input
                type="number"
                min="0"
                value={deepMin}
                onChange={(e) => setDeepMin(e.target.value)}
                className="w-full rounded-xl bg-[var(--bg-card-soft)] px-2.5 py-2 text-sm border border-[var(--border-subtle)] tabular-nums"
              />
            </label>
            <label className="block space-y-1">
              <span className="text-[11px] font-medium text-[var(--text-muted)]">
                {en ? "REM (min)" : "REM (分)"}
              </span>
              <input
                type="number"
                min="0"
                value={remMin}
                onChange={(e) => setRemMin(e.target.value)}
                className="w-full rounded-xl bg-[var(--bg-card-soft)] px-2.5 py-2 text-sm border border-[var(--border-subtle)] tabular-nums"
              />
            </label>
            <label className="block space-y-1">
              <span className="text-[11px] font-medium text-[var(--text-muted)]">
                {en ? "Awake (min)" : "清醒 (分)"}
              </span>
              <input
                type="number"
                min="0"
                value={awakeMin}
                onChange={(e) => setAwakeMin(e.target.value)}
                className="w-full rounded-xl bg-[var(--bg-card-soft)] px-2.5 py-2 text-sm border border-[var(--border-subtle)] tabular-nums"
              />
            </label>
          </div>
          <input
            type="text"
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            placeholder={en ? "Notes (optional)" : "睡眠感受备注（可选，如：半夜醒了一次）"}
            className="w-full rounded-xl bg-[var(--bg-card-soft)] px-3 py-2 text-sm border border-[var(--border-subtle)] outline-none"
          />
          <div className="flex gap-2">
            <button
              type="submit"
              disabled={submitting}
              className="flex-1 rounded-xl bg-[#0068DA] text-white py-2 text-sm font-semibold disabled:opacity-60"
            >
              {t.confirmAction}
            </button>
            <button
              type="button"
              onClick={() => setShowSleepForm(false)}
              className="px-4 rounded-xl bg-[var(--bg-track)] text-[var(--text-secondary)] text-sm font-semibold"
            >
              {t.cancelAction}
            </button>
          </div>
        </form>
      )}

      {/* Sleep Stage Bars */}
      <section className="space-y-3 px-1">
        {stages.map((st) => {
          const pct = Math.min((st.min / totalDur) * 100, 100);
          return (
            <div key={st.label} className="grid grid-cols-[84px_1fr_76px] items-center gap-3 text-sm">
              <div className="flex items-center gap-2 font-medium">
                <span className="w-2.5 h-2.5 rounded-full shrink-0" style={{ backgroundColor: st.color }} />
                <span className="truncate">{st.label}</span>
              </div>
              <div className="h-2 rounded-full bg-[var(--bg-track)] overflow-hidden">
                <div
                  className="h-full rounded-full transition-all duration-500"
                  style={{ width: `${Math.max(pct, 3)}%`, backgroundColor: st.color }}
                />
              </div>
              <span className="text-right font-semibold tabular-nums text-[13px]">
                {st.min} min
              </span>
            </div>
          );
        })}
      </section>

      {/* Bedtime / Wake Time / Efficiency Card */}
      {s && (
        <section className="rounded-[20px] bg-[var(--bg-card)] border border-[var(--border-subtle)] p-4 grid grid-cols-3 gap-3 text-center">
          <div>
            <div className="text-[11px] text-[var(--text-muted)] inline-flex items-center gap-1">
              <Moon className="w-3 h-3 text-[#2D7FF9]" />
              {en ? "Bedtime" : "入睡"}
            </div>
            <div className="mt-1 text-base font-bold tabular-nums">{s.bedtime}</div>
          </div>
          <div className="border-x border-[var(--border-subtle)]">
            <div className="text-[11px] text-[var(--text-muted)] inline-flex items-center gap-1">
              <Sun className="w-3 h-3 text-[#FF9500]" />
              {en ? "Wake" : "醒来"}
            </div>
            <div className="mt-1 text-base font-bold tabular-nums">{s.wake_time}</div>
          </div>
          <div>
            <div className="text-[11px] text-[var(--text-muted)]">
              {en ? "Efficiency" : "睡眠效率"}
            </div>
            <div className="mt-1 text-base font-bold tabular-nums text-[#34C759]">
              {s.efficiency_pct}%
            </div>
          </div>
        </section>
      )}

      {/* 7-Day Sleep Trend Bar Chart */}
      {data.trend_7d.length > 0 && (
        <section className="rounded-[20px] bg-[var(--bg-card)] border border-[var(--border-subtle)] p-4 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-bold">{en ? "7-Day Sleep Trend" : "近 7 日睡眠时长"}</h2>
            <span className="text-[11px] text-[var(--text-muted)]">
              {en ? "Target 8h" : "参考 8 小时"}
            </span>
          </div>
          <div className="grid grid-cols-7 gap-2 items-end h-28 pt-2">
            {data.trend_7d.map((pt) => {
              const hPct = Math.min(Math.max((pt.duration_min / 540) * 100, 12), 100);
              const isSelected = pt.date === selectedDate;
              return (
                <button
                  key={pt.date}
                  type="button"
                  onClick={() => onSelectDate(pt.date)}
                  className="flex flex-col items-center justify-end h-full gap-1.5 group"
                >
                  <span className="text-[10px] font-semibold tabular-nums text-[var(--text-muted)]">
                    {(pt.duration_min / 60).toFixed(1)}h
                  </span>
                  <div className="w-full max-w-[24px] flex-1 flex items-end">
                    <div
                      className={`w-full rounded-t-lg transition-all duration-300 ${
                        isSelected ? "bg-[#2D7FF9]" : "bg-[#2D7FF9]/35 group-hover:bg-[#2D7FF9]/60"
                      }`}
                      style={{ height: `${hPct}%` }}
                    />
                  </div>
                  <span className="text-[10px] text-[var(--text-muted)] tabular-nums">
                    {pt.date.slice(5)}
                  </span>
                </button>
              );
            })}
          </div>
        </section>
      )}

      {/* Today's Sleep Plan */}
      <section className="space-y-2.5">
        <div className="flex items-center justify-between px-1">
          <div className="flex items-baseline gap-2">
            <h2 className="text-lg font-bold">{en ? "Wind-Down Plan" : "睡前计划"}</h2>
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
              {editingPlan ? (en ? "Edit Sleep Plan" : "编辑睡前计划") : en ? "New Sleep Plan" : "新增睡前计划"}
            </div>
            <input
              type="text"
              required
              value={planTitle}
              onChange={(e) => setPlanTitle(e.target.value)}
              placeholder={en ? "e.g. No caffeine after 15:00" : "例如：22:30 放下手机"}
              className="w-full rounded-xl bg-[var(--bg-card-soft)] px-3 py-2 text-sm border border-[var(--border-subtle)] outline-none"
            />
            <input
              type="text"
              value={planSubtitle}
              onChange={(e) => setPlanSubtitle(e.target.value)}
              placeholder={en ? "Notes (optional)" : "备注说明（可选）"}
              className="w-full rounded-xl bg-[var(--bg-card-soft)] px-3 py-2 text-sm border border-[var(--border-subtle)] outline-none"
            />
            <label className="block space-y-1">
              <span className="text-[11px] font-medium text-[var(--text-muted)]">
                {en ? "Duration (min)" : "时长 (分钟)"}
              </span>
              <input
                type="number"
                min={1}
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
                    <div className={`text-[15px] font-semibold truncate ${plan.is_completed ? "line-through text-[var(--text-muted)]" : ""}`}>
                      {plan.title}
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
      </section>
    </div>
  );
}
