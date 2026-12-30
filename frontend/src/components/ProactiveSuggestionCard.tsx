"use client";

import React, { useRef, useState } from "react";
import { CalendarCheck, Check, MessageCircle, Sparkles, X } from "lucide-react";
import type { Locale, ProactiveSuggestion } from "@/lib/types";

interface ProactiveSuggestionCardProps {
  suggestion: ProactiveSuggestion;
  locale: Locale;
  onAccept: () => Promise<void>;
  onDiscuss: () => void;
  onDismiss: () => void;
}

export function ProactiveSuggestionCard({
  suggestion,
  locale,
  onAccept,
  onDiscuss,
  onDismiss,
}: ProactiveSuggestionCardProps) {
  const en = locale === "en-US";
  const [dragY, setDragY] = useState(0);
  const [dragging, setDragging] = useState(false);
  const [dismissing, setDismissing] = useState(false);
  const [applying, setApplying] = useState(false);
  const startYRef = useRef<number | null>(null);

  const action = suggestion.proposed_action;
  const hasExecutableAction = Boolean(action && action.operation && action.operation !== "none");

  function beginDrag(clientY: number) {
    startYRef.current = clientY;
    setDragging(true);
  }

  function moveDrag(clientY: number) {
    if (startYRef.current === null) return;
    const dy = Math.max(0, clientY - startYRef.current);
    setDragY(dy);
  }

  function endDrag() {
    if (startYRef.current === null) return;
    startYRef.current = null;
    setDragging(false);
    if (dragY > 44) {
      triggerDismiss();
    } else {
      setDragY(0);
    }
  }

  function triggerDismiss() {
    setDismissing(true);
    setDragY(120);
    setTimeout(() => {
      onDismiss();
    }, 180);
  }

  async function handleAccept() {
    setApplying(true);
    try {
      await onAccept();
    } finally {
      setApplying(false);
    }
  }

  const opacity = dismissing ? 0 : Math.max(0.25, 1 - dragY / 140);

  return (
    <div
      onTouchStart={(e) => beginDrag(e.touches[0].clientY)}
      onTouchMove={(e) => moveDrag(e.touches[0].clientY)}
      onTouchEnd={endDrag}
      onMouseDown={(e) => {
        if (e.button === 0 && (e.target as HTMLElement).closest("button") === null) {
          beginDrag(e.clientY);
        }
      }}
      onMouseMove={(e) => {
        if (dragging) moveDrag(e.clientY);
      }}
      onMouseUp={endDrag}
      onMouseLeave={() => {
        if (dragging) endDrag();
      }}
      style={{
        transform: `translateY(${dragY}px)`,
        opacity,
        transition: dragging ? "none" : "transform 220ms cubic-bezier(0.22, 1, 0.36, 1), opacity 200ms ease-out",
      }}
      className="animate-suggestion-rise rounded-[22px] bg-[var(--bg-card)]/96 backdrop-blur-md border border-[var(--border-subtle)] shadow-lg px-4 pt-2 pb-3.5 select-none cursor-grab active:cursor-grabbing"
    >
      {/* Top Drag Handle Pill (Swipe down to dismiss) */}
      <div className="flex justify-center pb-2">
        <span className="w-9 h-1 rounded-full bg-[var(--bg-track)]" />
      </div>

      {/* Header Row */}
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-center gap-1.5">
          <span className="inline-flex items-center gap-1 text-[11px] font-bold text-[#0068DA] bg-[#0068DA]/10 px-2.5 py-0.5 rounded-full">
            <Sparkles className="w-3 h-3" />
            {suggestion.badge || (en ? "AI Suggestion" : "AI 建议")}
          </span>
        </div>
        <button
          type="button"
          onClick={triggerDismiss}
          aria-label="Dismiss suggestion"
          className="p-1 -mr-1 -mt-0.5 rounded-full text-[var(--text-muted)] hover:bg-[var(--bg-card-soft)]"
        >
          <X className="w-3.5 h-3.5" />
        </button>
      </div>

      {/* Title & Reason */}
      <div className="mt-1.5">
        <h3 className="text-[14px] font-bold leading-snug text-[var(--text-primary)]">
          {suggestion.title}
        </h3>
        <p className="mt-1 text-[12px] leading-relaxed text-[var(--text-secondary)]">
          {suggestion.reason}
        </p>
      </div>

      {/* Proposed Plan Preview Chip */}
      {hasExecutableAction && action?.title && (
        <div className="mt-2.5 flex items-center justify-between gap-2 rounded-xl bg-[var(--bg-card-soft)] border border-[var(--border-subtle)] px-3 py-2 text-xs">
          <div className="flex items-center gap-2 min-w-0">
            <CalendarCheck className="w-3.5 h-3.5 text-[#34C759] shrink-0" />
            <span className="font-semibold truncate">{action.title}</span>
          </div>
          {action.target_value ? (
            <span className="text-[11px] font-semibold text-[var(--text-muted)] tabular-nums shrink-0">
              {action.target_value} {action.unit ?? ""}
            </span>
          ) : null}
        </div>
      )}

      {/* Action Buttons */}
      <div className="mt-3 flex items-center gap-2">
        {hasExecutableAction ? (
          <button
            type="button"
            disabled={applying}
            onClick={handleAccept}
            className="flex-1 inline-flex items-center justify-center gap-1.5 rounded-xl bg-[#0068DA] text-white py-2 text-xs font-semibold shadow-xs hover:opacity-95 disabled:opacity-60"
          >
            <Check className="w-3.5 h-3.5" />
            {applying ? "..." : suggestion.cta_label || (en ? "Apply Plan" : "采纳建议")}
          </button>
        ) : (
          <button
            type="button"
            onClick={onDiscuss}
            className="flex-1 inline-flex items-center justify-center gap-1.5 rounded-xl bg-[#0068DA] text-white py-2 text-xs font-semibold shadow-xs hover:opacity-95"
          >
            <MessageCircle className="w-3.5 h-3.5" />
            {suggestion.cta_label || (en ? "Chat with AI" : "和 AI 聊聊")}
          </button>
        )}

        {hasExecutableAction && (
          <button
            type="button"
            onClick={onDiscuss}
            className="px-3.5 inline-flex items-center justify-center gap-1 rounded-xl bg-[var(--bg-card-soft)] border border-[var(--border-subtle)] text-[var(--text-secondary)] py-2 text-xs font-semibold"
          >
            <MessageCircle className="w-3.5 h-3.5" />
            {en ? "Discuss" : "微调"}
          </button>
        )}
      </div>
    </div>
  );
}
