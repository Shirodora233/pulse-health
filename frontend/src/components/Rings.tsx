"use client";

import React from "react";
import type { ActivityRingsData, MacroData } from "@/lib/types";

interface ActivityRingsProps {
  rings: ActivityRingsData;
  size?: number;
  showCenter?: boolean;
}

export function ActivityRingsSVG({ rings, size = 180, showCenter = false }: ActivityRingsProps) {
  const cx = 100;
  const cy = 100;
  const strokeWidth = size < 60 ? 18 : 16;
  const configs = [
    { r: 82, ratio: Math.min(Math.max(rings.move_ratio, 0.03), 1), color: "#FA114F", track: "rgba(250,17,79,0.18)" },
    { r: 62, ratio: Math.min(Math.max(rings.exercise_ratio, 0.03), 1), color: "#92E82A", track: "rgba(146,232,42,0.18)" },
    { r: 42, ratio: Math.min(Math.max(rings.stand_ratio, 0.03), 1), color: "#00D4FF", track: "rgba(0,212,255,0.18)" },
  ];

  return (
    <div className="relative inline-flex items-center justify-center" style={{ width: size, height: size }}>
      <svg viewBox="0 0 200 200" width={size} height={size} className="-rotate-90">
        {configs.map((cfg, idx) => {
          const circumference = 2 * Math.PI * cfg.r;
          const dashOffset = circumference * (1 - cfg.ratio);
          return (
            <g key={idx}>
              <circle
                cx={cx}
                cy={cy}
                r={cfg.r}
                fill="none"
                stroke={cfg.track}
                strokeWidth={strokeWidth}
              />
              <circle
                cx={cx}
                cy={cy}
                r={cfg.r}
                fill="none"
                stroke={cfg.color}
                strokeWidth={strokeWidth}
                strokeLinecap="round"
                strokeDasharray={circumference}
                strokeDashoffset={dashOffset}
                className="transition-all duration-500 ease-out"
              />
            </g>
          );
        })}
      </svg>
      {showCenter && (
        <div className="absolute inset-0 flex flex-col items-center justify-center text-center">
          <span className="text-[28px] font-bold leading-none tabular-nums">
            {Math.round(rings.move_kcal)}
          </span>
          <span className="text-xs font-medium text-[var(--text-muted)] mt-0.5">cal</span>
        </div>
      )}
    </div>
  );
}

interface MacroRingProps {
  macros: MacroData;
  size?: number;
  showCenter?: boolean;
}

export function MacroRingSVG({ macros, size = 180, showCenter = false }: MacroRingProps) {
  const r = 74;
  const circumference = 2 * Math.PI * r;
  const totalGrams = Math.max(macros.protein_g + macros.fat_g + macros.carbs_g, 1);

  const segments = [
    { ratio: macros.protein_g / totalGrams, color: "#34C759" },
    { ratio: macros.fat_g / totalGrams, color: "#FF7043" },
    { ratio: macros.carbs_g / totalGrams, color: "#2D7FF9" },
  ];

  let cumulative = 0;

  return (
    <div className="relative inline-flex items-center justify-center" style={{ width: size, height: size }}>
      <svg viewBox="0 0 200 200" width={size} height={size} className="-rotate-90">
        <circle
          cx="100"
          cy="100"
          r={r}
          fill="none"
          stroke="var(--bg-track)"
          strokeWidth={size < 60 ? 22 : 20}
        />
        {segments.map((seg, idx) => {
          const arcLen = Math.max(seg.ratio * circumference - 14, 6);
          const offset = -cumulative * circumference;
          cumulative += seg.ratio;
          return (
            <circle
              key={idx}
              cx="100"
              cy="100"
              r={r}
              fill="none"
              stroke={seg.color}
              strokeWidth={size < 60 ? 22 : 20}
              strokeLinecap="round"
              strokeDasharray={`${arcLen} ${circumference}`}
              strokeDashoffset={offset}
              className="transition-all duration-500 ease-out"
            />
          );
        })}
      </svg>
      {showCenter && (
        <div className="absolute inset-0 flex flex-col items-center justify-center text-center">
          <span className="text-[28px] font-bold leading-none tabular-nums">
            {Math.round(macros.calories_kcal).toLocaleString()}
          </span>
          <span className="text-xs font-medium text-[var(--text-muted)] mt-1">kcal</span>
        </div>
      )}
    </div>
  );
}

interface SleepRingProps {
  score: number;
  durationMin: number;
  deepMin: number;
  remMin: number;
  lightMin: number;
  awakeMin: number;
  size?: number;
  showCenter?: boolean;
}

export function SleepRingSVG({
  score,
  durationMin,
  deepMin,
  remMin,
  lightMin,
  awakeMin,
  size = 180,
  showCenter = false,
}: SleepRingProps) {
  const r = 74;
  const circumference = 2 * Math.PI * r;
  const total = Math.max(deepMin + remMin + lightMin + awakeMin, 1);

  const segments = [
    { ratio: deepMin / total, color: "#2D7FF9" },
    { ratio: remMin / total, color: "#34C759" },
    { ratio: lightMin / total, color: "#5AC8FA" },
    { ratio: awakeMin / total, color: "#FF9500" },
  ];

  let cumulative = 0;
  const hrs = Math.floor(durationMin / 60);
  const mins = durationMin % 60;

  return (
    <div className="relative inline-flex items-center justify-center" style={{ width: size, height: size }}>
      <svg viewBox="0 0 200 200" width={size} height={size} className="-rotate-90">
        <circle
          cx="100"
          cy="100"
          r={r}
          fill="none"
          stroke="var(--bg-track)"
          strokeWidth={size < 60 ? 22 : 20}
        />
        {segments.map((seg, idx) => {
          const arcLen = Math.max(seg.ratio * circumference - 12, 5);
          const offset = -cumulative * circumference;
          cumulative += seg.ratio;
          return (
            <circle
              key={idx}
              cx="100"
              cy="100"
              r={r}
              fill="none"
              stroke={seg.color}
              strokeWidth={size < 60 ? 22 : 20}
              strokeLinecap="round"
              strokeDasharray={`${arcLen} ${circumference}`}
              strokeDashoffset={offset}
              className="transition-all duration-500 ease-out"
            />
          );
        })}
      </svg>
      {showCenter && (
        <div className="absolute inset-0 flex flex-col items-center justify-center text-center">
          <span className="text-[32px] font-bold leading-none tabular-nums">{score}</span>
          <span className="text-xs font-medium text-[var(--text-muted)] mt-1 tabular-nums">
            {hrs}h {mins}m
          </span>
        </div>
      )}
    </div>
  );
}
