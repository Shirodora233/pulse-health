"use client";

import React from "react";

interface DateStripProps {
  selectedDate: string;
  onSelectDate: (dateStr: string) => void;
}

export function DateStrip({ selectedDate, onSelectDate }: DateStripProps) {
  const days = React.useMemo(() => {
    const list: Array<{ iso: string; weekday: string; dayNum: number }> = [];
    const today = new Date();
    const weekdays = ["S", "M", "T", "W", "T", "F", "S"];
    for (let offset = 6; offset >= 0; offset--) {
      const d = new Date(today);
      d.setDate(today.getDate() - offset);
      const iso = d.toISOString().slice(0, 10);
      list.push({ iso, weekday: weekdays[d.getDay()], dayNum: d.getDate() });
    }
    return list;
  }, []);

  return (
    <div className="flex items-center justify-between px-2 py-2">
      {days.map((d) => {
        const active = d.iso === selectedDate;
        return (
          <button
            key={d.iso}
            type="button"
            onClick={() => onSelectDate(d.iso)}
            className={`flex flex-col items-center justify-center w-10 h-12 rounded-full transition-colors ${
              active
                ? "bg-[#0068DA] text-white shadow-sm"
                : "text-[var(--text-secondary)] hover:bg-[var(--bg-card)]"
            }`}
          >
            <span className={`text-[11px] font-medium ${active ? "text-white/85" : "text-[var(--text-muted)]"}`}>
              {d.weekday}
            </span>
            <span className="text-sm font-semibold tabular-nums">{d.dayNum}</span>
          </button>
        );
      })}
    </div>
  );
}
