"use client";

import React, { useState } from "react";
import { ArrowLeft, Brain, Cpu, LogOut, Plus, Trash2 } from "lucide-react";
import { getDict } from "@/lib/i18n";
import type { Locale, MemoryItem, ThemeMode, UserProfileResponse } from "@/lib/types";

interface ProfileViewProps {
  profile: UserProfileResponse;
  memories: MemoryItem[];
  locale: Locale;
  theme: ThemeMode;
  onBack: () => void;
  onChangeLocale: (loc: Locale) => void;
  onChangeTheme: (mode: ThemeMode) => void;
  onSaveProfile: (payload: Record<string, unknown>) => Promise<void>;
  onAddMemory: (category: string, content: string) => Promise<void>;
  onDeleteMemory: (id: string) => Promise<void>;
  onSimulate: (scenario: string) => Promise<void>;
  onLogout: () => void;
}

export function ProfileView({
  profile,
  memories,
  locale,
  theme,
  onBack,
  onChangeLocale,
  onChangeTheme,
  onSaveProfile,
  onAddMemory,
  onDeleteMemory,
  onSimulate,
  onLogout,
}: ProfileViewProps) {
  const t = getDict(locale);
  const [displayName, setDisplayName] = useState(profile.display_name);
  const [moveGoal, setMoveGoal] = useState(String(profile.goals.move_goal_kcal));
  const [exerciseGoal, setExerciseGoal] = useState(String(profile.goals.exercise_goal_min));
  const [calorieGoal, setCalorieGoal] = useState(String(profile.goals.calorie_goal_kcal));
  const [proteinGoal, setProteinGoal] = useState(String(profile.goals.protein_goal_g));
  const [savedNotice, setSavedNotice] = useState(false);
  const [simBusy, setSimBusy] = useState(false);
  const [showAddMem, setShowAddMem] = useState(false);
  const [memCategory, setMemCategory] = useState("preference");
  const [memContent, setMemContent] = useState("");

  async function handleSave(e: React.FormEvent) {
    e.preventDefault();
    await onSaveProfile({
      display_name: displayName,
      locale,
      theme,
      move_goal_kcal: parseFloat(moveGoal) || 300,
      exercise_goal_min: parseInt(exerciseGoal, 10) || 30,
      calorie_goal_kcal: parseFloat(calorieGoal) || 2000,
      protein_goal_g: parseFloat(proteinGoal) || 130,
    });
    setSavedNotice(true);
    setTimeout(() => setSavedNotice(false), 2000);
  }

  async function runSim(scenario: string) {
    setSimBusy(true);
    try {
      await onSimulate(scenario);
    } finally {
      setSimBusy(false);
    }
  }

  return (
    <div className="space-y-5 pb-16">
      <div className="flex items-center justify-between pt-2">
        <button
          type="button"
          onClick={onBack}
          className="inline-flex items-center gap-1.5 text-sm font-semibold text-[#0068DA]"
        >
          <ArrowLeft className="w-4 h-4" />
          {t.insights}
        </button>
        <button
          type="button"
          onClick={onLogout}
          className="inline-flex items-center gap-1 text-xs font-semibold text-[#FF375F]"
        >
          <LogOut className="w-3.5 h-3.5" />
          {t.logout}
        </button>
      </div>

      <h1 className="text-2xl font-bold">{t.profileTitle}</h1>

      {/* Language & 3-state Appearance Control (Modern Web Guidance) */}
      <section className="rounded-[20px] bg-[var(--bg-card)] border border-[var(--border-subtle)] p-4 space-y-4">
        <div className="flex items-center justify-between">
          <span className="text-sm font-semibold">{t.language}</span>
          <div className="inline-flex rounded-xl bg-[var(--bg-card-soft)] p-1 border border-[var(--border-subtle)]">
            {(["zh-CN", "en-US"] as Locale[]).map((loc) => (
              <button
                key={loc}
                type="button"
                onClick={() => onChangeLocale(loc)}
                className={`px-3 py-1 rounded-lg text-xs font-semibold ${
                  locale === loc ? "bg-[#0068DA] text-white" : "text-[var(--text-secondary)]"
                }`}
              >
                {loc === "zh-CN" ? "中文" : "English"}
              </button>
            ))}
          </div>
        </div>

        <div className="flex items-center justify-between">
          <span className="text-sm font-semibold">{t.theme}</span>
          <div className="inline-flex rounded-xl bg-[var(--bg-card-soft)] p-1 border border-[var(--border-subtle)]">
            {(
              [
                { id: "system", label: t.themeSystem },
                { id: "light", label: t.themeLight },
                { id: "dark", label: t.themeDark },
              ] as const
            ).map((opt) => (
              <button
                key={opt.id}
                type="button"
                onClick={() => onChangeTheme(opt.id)}
                className={`px-2.5 py-1 rounded-lg text-xs font-semibold ${
                  theme === opt.id ? "bg-[#0068DA] text-white" : "text-[var(--text-secondary)]"
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>
        </div>
      </section>

      {/* Goals Form */}
      <form
        onSubmit={handleSave}
        className="rounded-[20px] bg-[var(--bg-card)] border border-[var(--border-subtle)] p-4 space-y-3"
      >
        <h2 className="text-sm font-bold">{t.goalsSection}</h2>
        <div className="space-y-2 text-xs">
          <label className="block">
            <span className="text-[var(--text-muted)]">{t.displayName}</span>
            <input
              type="text"
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
              className="mt-1 w-full rounded-xl bg-[var(--bg-card-soft)] px-3 py-2 text-sm border border-[var(--border-subtle)]"
            />
          </label>
          <div className="grid grid-cols-2 gap-2.5">
            <label className="block">
              <span className="text-[var(--text-muted)]">{t.move} (kcal)</span>
              <input
                type="number"
                value={moveGoal}
                onChange={(e) => setMoveGoal(e.target.value)}
                className="mt-1 w-full rounded-xl bg-[var(--bg-card-soft)] px-3 py-2 text-sm border border-[var(--border-subtle)]"
              />
            </label>
            <label className="block">
              <span className="text-[var(--text-muted)]">{t.exercise} (min)</span>
              <input
                type="number"
                value={exerciseGoal}
                onChange={(e) => setExerciseGoal(e.target.value)}
                className="mt-1 w-full rounded-xl bg-[var(--bg-card-soft)] px-3 py-2 text-sm border border-[var(--border-subtle)]"
              />
            </label>
            <label className="block">
              <span className="text-[var(--text-muted)]">{t.food} (kcal)</span>
              <input
                type="number"
                value={calorieGoal}
                onChange={(e) => setCalorieGoal(e.target.value)}
                className="mt-1 w-full rounded-xl bg-[var(--bg-card-soft)] px-3 py-2 text-sm border border-[var(--border-subtle)]"
              />
            </label>
            <label className="block">
              <span className="text-[var(--text-muted)]">{t.protein} (g)</span>
              <input
                type="number"
                value={proteinGoal}
                onChange={(e) => setProteinGoal(e.target.value)}
                className="mt-1 w-full rounded-xl bg-[var(--bg-card-soft)] px-3 py-2 text-sm border border-[var(--border-subtle)]"
              />
            </label>
          </div>
        </div>
        <button
          type="submit"
          className="w-full rounded-xl bg-[#0068DA] text-white py-2.5 text-sm font-semibold"
        >
          {savedNotice ? `✓ ${t.saved}` : t.saveProfile}
        </button>
      </form>

      {/* Wearable Data Simulator */}
      <section className="rounded-[20px] bg-[var(--bg-card)] border border-[var(--border-subtle)] p-4 space-y-3">
        <div className="flex items-center gap-2 text-sm font-bold">
          <Cpu className="w-4 h-4 text-[#0068DA]" />
          {t.simulatorSection}
        </div>
        <div className="grid grid-cols-1 gap-2">
          {[
            { id: "hrv_watch", label: t.simHrvWatch },
            { id: "high_intensity", label: t.simHighIntensity },
            { id: "goal_reached", label: t.simGoalReached },
          ].map((sc) => (
            <button
              key={sc.id}
              type="button"
              disabled={simBusy}
              onClick={() => runSim(sc.id)}
              className="w-full text-left px-3.5 py-2.5 rounded-xl bg-[var(--bg-card-soft)] border border-[var(--border-subtle)] text-xs font-semibold hover:border-[#0068DA] disabled:opacity-50"
            >
              {sc.label}
            </button>
          ))}
        </div>
      </section>

      {/* Agent Long-Term Memory */}
      <section className="rounded-[20px] bg-[var(--bg-card)] border border-[var(--border-subtle)] p-4 space-y-3">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2 text-sm font-bold">
            <Brain className="w-4 h-4 text-[#FF375F]" />
            {t.memorySection}
          </div>
          <button
            type="button"
            onClick={() => setShowAddMem((v) => !v)}
            className="inline-flex items-center gap-1 text-xs font-semibold text-[#0068DA]"
          >
            <Plus className="w-3.5 h-3.5" />
            {locale === "en-US" ? "Add" : "添加记忆"}
          </button>
        </div>

        {showAddMem && (
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              if (!memContent.trim()) return;
              await onAddMemory(memCategory, memContent.trim());
              setMemContent("");
              setShowAddMem(false);
            }}
            className="rounded-xl bg-[var(--bg-card-soft)] p-3 space-y-2 border border-[var(--border-subtle)]"
          >
            <select
              value={memCategory}
              onChange={(e) => setMemCategory(e.target.value)}
              className="w-full rounded-lg bg-[var(--bg-card)] px-2.5 py-1.5 text-xs border border-[var(--border-subtle)]"
            >
              <option value="preference">{locale === "en-US" ? "Preference" : "饮食/运动偏好 (preference)"}</option>
              <option value="allergy">{locale === "en-US" ? "Allergy" : "过敏源/忌口 (allergy)"}</option>
              <option value="injury">{locale === "en-US" ? "Injury" : "伤病/身体限制 (injury)"}</option>
              <option value="goal">{locale === "en-US" ? "Goal" : "健康目标 (goal)"}</option>
              <option value="routine">{locale === "en-US" ? "Routine" : "作息/日常习惯 (routine)"}</option>
            </select>
            <input
              type="text"
              required
              value={memContent}
              onChange={(e) => setMemContent(e.target.value)}
              placeholder={locale === "en-US" ? "e.g. Allergic to peanuts" : "例如：对花生过敏，右膝不宜剧烈跳跃"}
              className="w-full rounded-lg bg-[var(--bg-card)] px-2.5 py-1.5 text-xs border border-[var(--border-subtle)] outline-none"
            />
            <button
              type="submit"
              className="w-full rounded-lg bg-[#0068DA] text-white py-1.5 text-xs font-semibold"
            >
              {t.confirmAction}
            </button>
          </form>
        )}
        {memories.length === 0 ? (
          <p className="text-xs text-[var(--text-muted)]">{t.noMemories}</p>
        ) : (
          <div className="space-y-2">
            {memories.map((m) => (
              <div
                key={m.id}
                className="flex items-start justify-between gap-2 rounded-xl bg-[var(--bg-card-soft)] p-3 text-xs"
              >
                <div>
                  <span className="inline-block uppercase text-[10px] font-bold text-[#0068DA] mb-0.5">
                    {m.category}
                  </span>
                  <div className="text-[var(--text-primary)] leading-relaxed">{m.content}</div>
                </div>
                <button
                  type="button"
                  onClick={() => onDeleteMemory(m.id)}
                  aria-label="Delete memory"
                  className="text-[var(--text-muted)] hover:text-[#FF375F] p-1"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
