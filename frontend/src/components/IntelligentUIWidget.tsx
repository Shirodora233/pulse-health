"use client";

import React, { useState } from "react";

interface LineChartPoint {
  label: string;
  value: number;
}

interface LineChartSpec {
  type: "line_chart";
  title?: string;
  metric?: string;
  value?: string | number;
  unit?: string;
  color?: string;
  points: LineChartPoint[];
}

interface KpiItem {
  label: string;
  value: string | number;
  unit?: string;
  delta?: string;
  trend?: "up" | "down" | "neutral";
}

interface KpiGridSpec {
  type: "kpi_grid";
  title?: string;
  items: KpiItem[];
}

interface ProgressRingSpec {
  type: "progress_ring";
  title?: string;
  percent: number;
  center_label?: string;
  headline?: string;
  current?: string | number;
  target?: string | number;
  unit?: string;
  color?: string;
}

interface BarListItem {
  label: string;
  value: number;
  target: number;
  unit?: string;
  color?: string;
}

interface BarListSpec {
  type: "bar_list";
  title?: string;
  items: BarListItem[];
}

export type IntelligentUISpec =
  | LineChartSpec
  | KpiGridSpec
  | ProgressRingSpec
  | BarListSpec;

function buildSmoothPath(coords: Array<{ x: number; y: number }>): string {
  if (coords.length === 0) return "";
  if (coords.length === 1) return `M ${coords[0].x} ${coords[0].y}`;
  let d = `M ${coords[0].x.toFixed(1)} ${coords[0].y.toFixed(1)}`;
  for (let i = 0; i < coords.length - 1; i++) {
    const p0 = coords[Math.max(i - 1, 0)];
    const p1 = coords[i];
    const p2 = coords[i + 1];
    const p3 = coords[Math.min(i + 2, coords.length - 1)];
    const cp1x = p1.x + (p2.x - p0.x) / 6;
    const cp1y = p1.y + (p2.y - p0.y) / 6;
    const cp2x = p2.x - (p3.x - p1.x) / 6;
    const cp2y = p2.y - (p3.y - p1.y) / 6;
    d += ` C ${cp1x.toFixed(1)} ${cp1y.toFixed(1)}, ${cp2x.toFixed(1)} ${cp2y.toFixed(1)}, ${p2.x.toFixed(1)} ${p2.y.toFixed(1)}`;
  }
  return d;
}

function LineChartWidget({ spec }: { spec: LineChartSpec }) {
  const points = (spec.points ?? []).filter(
    (p) => typeof p.value === "number" && !Number.isNaN(p.value)
  );
  const [activeIdx, setActiveIdx] = useState<number>(Math.max(points.length - 1, 0));

  if (points.length === 0) return null;

  const color = spec.color || "#0068DA";
  const values = points.map((p) => p.value);
  const rawMin = Math.min(...values);
  const rawMax = Math.max(...values);
  const pad = Math.max((rawMax - rawMin) * 0.2, 2);
  const minVal = Math.floor(rawMin - pad);
  const maxVal = Math.ceil(rawMax + pad);
  const span = Math.max(maxVal - minVal, 1);

  const width = 300;
  const height = 148;
  const padX = 14;
  const padTop = 16;
  const padBottom = 14;
  const plotW = width - padX * 2;
  const plotH = height - padTop - padBottom;

  const coords = points.map((p, idx) => {
    const x =
      points.length === 1
        ? width / 2
        : padX + (idx / (points.length - 1)) * plotW;
    const y = padTop + (1 - (p.value - minVal) / span) * plotH;
    return { x, y, ...p };
  });

  const safeIdx = Math.min(activeIdx, coords.length - 1);
  const activePoint = coords[safeIdx];
  const pathD = buildSmoothPath(coords);

  return (
    <div className="animate-insight-reveal rounded-[18px] bg-[var(--bg-card)] border border-[var(--border-subtle)] p-4 shadow-xs my-2.5">
      {spec.title && (
        <div className="text-[11px] font-medium text-[var(--text-muted)] mb-2">
          {spec.title}
        </div>
      )}

      {/* Left vertical accent bar + active metric value */}
      <div className="flex items-center justify-between mb-3">
        <div className="flex items-stretch gap-2.5">
          <span
            className="w-1 rounded-full shrink-0"
            style={{ backgroundColor: color }}
          />
          <div>
            <div className="text-xs text-[var(--text-secondary)] leading-tight">
              {spec.metric || spec.title || "Metric"}
            </div>
            <div className="text-lg font-bold tabular-nums leading-tight mt-0.5">
              {activePoint ? activePoint.value : spec.value}
              {spec.unit && (
                <span className="text-xs font-medium text-[var(--text-muted)] ml-1">
                  {spec.unit}
                </span>
              )}
            </div>
          </div>
        </div>
        {activePoint && (
          <span className="text-xs font-semibold text-[var(--text-secondary)] tabular-nums">
            {activePoint.label}
          </span>
        )}
      </div>

      {/* Smooth SVG Line Chart */}
      <div className="relative">
        <div className="flex items-center justify-between text-[10px] text-[var(--text-muted)] tabular-nums mb-0.5">
          <span>
            {maxVal} {spec.unit ?? ""}
          </span>
        </div>

        <svg
          viewBox={`0 0 ${width} ${height}`}
          className="w-full h-36 overflow-visible select-none"
        >
          {/* Dashed horizontal gridlines */}
          {[0, 0.5, 1].map((t, i) => {
            const y = padTop + t * plotH;
            return (
              <line
                key={i}
                x1={padX}
                x2={width - padX}
                y1={y}
                y2={y}
                stroke="var(--border-subtle)"
                strokeDasharray="3 3"
                strokeWidth="1"
              />
            );
          })}

          {/* Vertical highlight line on selected point */}
          {activePoint && (
            <line
              x1={activePoint.x}
              x2={activePoint.x}
              y1={padTop}
              y2={height - padBottom}
              stroke="var(--border-subtle)"
              strokeWidth="1.5"
            />
          )}

          {/* Smooth Bezier curve */}
          <path
            d={pathD}
            fill="none"
            stroke={color}
            strokeWidth="2.5"
            strokeLinecap="round"
          />

          {/* Interactive hit targets + active dot */}
          {coords.map((pt, idx) => (
            <g
              key={idx}
              onClick={() => setActiveIdx(idx)}
              onMouseEnter={() => setActiveIdx(idx)}
              className="cursor-pointer"
            >
              <circle cx={pt.x} cy={pt.y} r="12" fill="transparent" />
              {idx === safeIdx && (
                <circle
                  cx={pt.x}
                  cy={pt.y}
                  r="4.5"
                  fill={color}
                  stroke="var(--bg-card)"
                  strokeWidth="2"
                />
              )}
            </g>
          ))}
        </svg>

        <div className="flex items-center justify-between text-[10px] text-[var(--text-muted)] tabular-nums mt-0.5">
          <span>
            {minVal} {spec.unit ?? ""}
          </span>
          <span>{points[0]?.label}</span>
          {points.length > 2 && (
            <span>{points[Math.floor(points.length / 2)]?.label}</span>
          )}
          <span>{points[points.length - 1]?.label}</span>
        </div>
      </div>
    </div>
  );
}

function KpiGridWidget({ spec }: { spec: KpiGridSpec }) {
  const items = spec.items ?? [];
  if (items.length === 0) return null;

  return (
    <div className="animate-insight-reveal rounded-[18px] bg-[var(--bg-card)] border border-[var(--border-subtle)] p-4 shadow-xs my-2.5">
      {spec.title && (
        <div className="text-[11px] font-medium text-[var(--text-muted)] mb-3">
          {spec.title}
        </div>
      )}
      <div
        className={`grid gap-4 ${
          items.length >= 3 ? "grid-cols-3" : "grid-cols-2"
        }`}
      >
        {items.map((item, idx) => {
          const trendColor =
            item.trend === "up"
              ? "text-[#34C759]"
              : item.trend === "down"
                ? "text-[#FF375F]"
                : "text-[var(--text-muted)]";
          return (
            <div key={idx} className="min-w-0">
              <div className="text-xs text-[var(--text-secondary)] truncate">
                {item.label}
              </div>
              <div className="mt-1 text-[24px] font-bold leading-none tabular-nums">
                {item.value}
              </div>
              {item.unit && (
                <div className="text-xs text-[var(--text-muted)] mt-0.5">
                  {item.unit}
                </div>
              )}
              {item.delta && (
                <div className={`text-xs font-semibold mt-1.5 tabular-nums ${trendColor}`}>
                  {item.delta}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

function ProgressRingWidget({ spec }: { spec: ProgressRingSpec }) {
  const pct = Math.max(0, Math.min(Math.round(spec.percent ?? 0), 100));
  const color = spec.color || "#34C759";
  const r = 42;
  const circumference = 2 * Math.PI * r;
  const dashOffset = circumference * (1 - pct / 100);

  return (
    <div className="animate-insight-reveal rounded-[18px] bg-[var(--bg-card)] border border-[var(--border-subtle)] p-4 shadow-xs my-2.5">
      {spec.title && (
        <div className="text-[11px] font-medium text-[var(--text-muted)] mb-3">
          {spec.title}
        </div>
      )}
      <div className="flex items-center gap-4">
        <div className="relative w-24 h-24 shrink-0 flex items-center justify-center">
          <svg viewBox="0 0 104 104" className="w-full h-full -rotate-90">
            <circle
              cx="52"
              cy="52"
              r={r}
              fill="none"
              stroke="var(--bg-track)"
              strokeWidth="10"
            />
            <circle
              cx="52"
              cy="52"
              r={r}
              fill="none"
              stroke={color}
              strokeWidth="10"
              strokeLinecap="round"
              strokeDasharray={circumference}
              strokeDashoffset={dashOffset}
              className="transition-all duration-500 ease-out"
            />
          </svg>
          <div className="absolute inset-0 flex flex-col items-center justify-center text-center">
            <span className="text-lg font-bold leading-none tabular-nums">
              {pct}%
            </span>
            {spec.center_label && (
              <span className="text-[10px] text-[var(--text-muted)] mt-1">
                {spec.center_label}
              </span>
            )}
          </div>
        </div>

        <div className="min-w-0">
          {spec.headline && (
            <div className="text-xs text-[var(--text-secondary)]">
              {spec.headline}
            </div>
          )}
          <div className="mt-1 text-xl font-bold tabular-nums">
            {spec.current}
            {spec.target !== undefined && (
              <span className="text-[var(--text-muted)] font-semibold">
                {" "}
                / {spec.target}
              </span>
            )}
          </div>
          {spec.unit && (
            <div className="text-xs text-[var(--text-muted)] mt-0.5">
              {spec.unit}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

function BarListWidget({ spec }: { spec: BarListSpec }) {
  const items = spec.items ?? [];
  if (items.length === 0) return null;

  return (
    <div className="animate-insight-reveal rounded-[18px] bg-[var(--bg-card)] border border-[var(--border-subtle)] p-4 shadow-xs my-2.5 space-y-2.5">
      {spec.title && (
        <div className="text-[11px] font-medium text-[var(--text-muted)]">
          {spec.title}
        </div>
      )}
      {items.map((item, idx) => {
        const pct = Math.min(
          Math.max((item.value / Math.max(item.target, 1)) * 100, 3),
          100
        );
        const color = item.color || "#0068DA";
        return (
          <div key={idx} className="space-y-1">
            <div className="flex items-center justify-between text-xs">
              <span className="font-medium flex items-center gap-1.5">
                <span
                  className="w-2 h-2 rounded-full"
                  style={{ backgroundColor: color }}
                />
                {item.label}
              </span>
              <span className="font-semibold tabular-nums text-[var(--text-secondary)]">
                {item.value}/{item.target} {item.unit ?? ""}
              </span>
            </div>
            <div className="h-2 rounded-full bg-[var(--bg-track)] overflow-hidden">
              <div
                className="h-full rounded-full transition-all duration-500"
                style={{ width: `${pct}%`, backgroundColor: color }}
              />
            </div>
          </div>
        );
      })}
    </div>
  );
}

export function IntelligentUIWidget({ rawJson }: { rawJson: string }) {
  let spec: IntelligentUISpec | null = null;
  try {
    spec = JSON.parse(rawJson.trim()) as IntelligentUISpec;
  } catch {
    return null;
  }
  if (!spec || typeof spec !== "object" || !("type" in spec)) return null;

  switch (spec.type) {
    case "line_chart":
      return <LineChartWidget spec={spec} />;
    case "kpi_grid":
      return <KpiGridWidget spec={spec} />;
    case "progress_ring":
      return <ProgressRingWidget spec={spec} />;
    case "bar_list":
      return <BarListWidget spec={spec} />;
    default:
      return null;
  }
}
