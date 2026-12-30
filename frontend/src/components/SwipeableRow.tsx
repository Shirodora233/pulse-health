"use client";

import React, { useRef, useState } from "react";
import { Pencil, Trash2 } from "lucide-react";

interface SwipeableRowProps {
  children: React.ReactNode;
  editLabel: string;
  deleteLabel: string;
  onEdit: () => void;
  onDelete: () => Promise<void> | void;
}

const ACTION_WIDTH = 132;

export function SwipeableRow({
  children,
  editLabel,
  deleteLabel,
  onEdit,
  onDelete,
}: SwipeableRowProps) {
  const [offsetX, setOffsetX] = useState(0);
  const [dragging, setDragging] = useState(false);
  const startXRef = useRef<number | null>(null);
  const baseOffsetRef = useRef(0);
  const movedRef = useRef(false);

  function begin(clientX: number) {
    startXRef.current = clientX;
    baseOffsetRef.current = offsetX;
    movedRef.current = false;
    setDragging(true);
  }

  function move(clientX: number) {
    if (startXRef.current === null) return;
    const dx = clientX - startXRef.current;
    if (Math.abs(dx) > 6) movedRef.current = true;
    const next = Math.max(-ACTION_WIDTH, Math.min(0, baseOffsetRef.current + dx));
    setOffsetX(next);
  }

  function end() {
    if (startXRef.current === null) return;
    startXRef.current = null;
    setDragging(false);
    setOffsetX((curr) => (curr < -ACTION_WIDTH / 2.2 ? -ACTION_WIDTH : 0));
  }

  return (
    <div className="relative overflow-hidden bg-[var(--bg-card)] select-none">
      {/* Revealed Right-Side Action Buttons */}
      <div
        className="absolute inset-y-0 right-0 flex items-stretch"
        style={{ width: ACTION_WIDTH }}
      >
        <button
          type="button"
          onClick={() => {
            setOffsetX(0);
            onEdit();
          }}
          className="flex-1 bg-[#0068DA] text-white flex flex-col items-center justify-center gap-0.5 text-[11px] font-semibold active:opacity-80"
        >
          <Pencil className="w-4 h-4" />
          <span>{editLabel}</span>
        </button>
        <button
          type="button"
          onClick={async () => {
            setOffsetX(0);
            await onDelete();
          }}
          className="flex-1 bg-[#FF375F] text-white flex flex-col items-center justify-center gap-0.5 text-[11px] font-semibold active:opacity-80"
        >
          <Trash2 className="w-4 h-4" />
          <span>{deleteLabel}</span>
        </button>
      </div>

      {/* Foreground Draggable Content */}
      <div
        onTouchStart={(e) => begin(e.touches[0].clientX)}
        onTouchMove={(e) => move(e.touches[0].clientX)}
        onTouchEnd={end}
        onMouseDown={(e) => {
          if (e.button === 0) begin(e.clientX);
        }}
        onMouseMove={(e) => {
          if (dragging) move(e.clientX);
        }}
        onMouseUp={end}
        onMouseLeave={() => {
          if (dragging) end();
        }}
        onClickCapture={(e) => {
          if (movedRef.current) {
            e.stopPropagation();
            movedRef.current = false;
          } else if (offsetX < 0) {
            e.stopPropagation();
            setOffsetX(0);
          }
        }}
        style={{
          transform: `translateX(${offsetX}px)`,
          transition: dragging ? "none" : "transform 220ms cubic-bezier(0.22, 1, 0.36, 1)",
        }}
        className="relative z-10 bg-[var(--bg-card)]"
      >
        {children}
      </div>
    </div>
  );
}
