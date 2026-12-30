"use client";

import React, { useMemo } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { IntelligentUIWidget } from "./IntelligentUIWidget";

type ContentSegment =
  | { kind: "markdown"; text: string }
  | { kind: "ui"; rawJson: string }
  | { kind: "ui_loading" };

function parseSegments(content: string): ContentSegment[] {
  const segments: ContentSegment[] = [];
  const regex = /```ui\s*\n([\s\S]*?)```/g;
  let lastIndex = 0;
  let match: RegExpExecArray | null;

  while ((match = regex.exec(content)) !== null) {
    if (match.index > lastIndex) {
      segments.push({ kind: "markdown", text: content.slice(lastIndex, match.index) });
    }
    segments.push({ kind: "ui", rawJson: match[1] });
    lastIndex = regex.lastIndex;
  }

  const tail = content.slice(lastIndex);
  // Handle an unclosed ```ui fence while SSE is still streaming
  const pendingIdx = tail.indexOf("```ui");
  if (pendingIdx !== -1) {
    const before = tail.slice(0, pendingIdx);
    if (before.trim()) {
      segments.push({ kind: "markdown", text: before });
    }
    segments.push({ kind: "ui_loading" });
  } else if (tail) {
    segments.push({ kind: "markdown", text: tail });
  }

  return segments;
}

export function RichMessageRenderer({
  content,
  isUser = false,
}: {
  content: string;
  isUser?: boolean;
}) {
  const segments = useMemo(() => parseSegments(content), [content]);

  if (isUser) {
    return <div className="whitespace-pre-wrap">{content}</div>;
  }

  return (
    <div className="space-y-1.5 break-words">
      {segments.map((seg, idx) => {
        if (seg.kind === "ui") {
          return <IntelligentUIWidget key={idx} rawJson={seg.rawJson} />;
        }
        if (seg.kind === "ui_loading") {
          return (
            <div
              key={idx}
              className="rounded-[18px] bg-[var(--bg-card-soft)] border border-[var(--border-subtle)] p-4 my-2 animate-pulse"
            >
              <div className="h-3 w-24 rounded bg-[var(--bg-track)] mb-3" />
              <div className="h-20 w-full rounded-xl bg-[var(--bg-track)]/70" />
            </div>
          );
        }
        return (
          <ReactMarkdown
            key={idx}
            remarkPlugins={[remarkGfm]}
            components={{
              p: ({ children }) => <p className="leading-relaxed my-1.5 first:mt-0 last:mb-0">{children}</p>,
              strong: ({ children }) => <strong className="font-semibold text-[var(--text-primary)]">{children}</strong>,
              ul: ({ children }) => <ul className="list-disc pl-5 space-y-1 my-1.5">{children}</ul>,
              ol: ({ children }) => <ol className="list-decimal pl-5 space-y-1 my-1.5">{children}</ol>,
              li: ({ children }) => <li className="leading-relaxed">{children}</li>,
              h1: ({ children }) => <h3 className="text-base font-bold mt-2 mb-1">{children}</h3>,
              h2: ({ children }) => <h4 className="text-[15px] font-bold mt-2 mb-1">{children}</h4>,
              h3: ({ children }) => <h5 className="text-sm font-semibold mt-2 mb-1">{children}</h5>,
              blockquote: ({ children }) => (
                <blockquote className="border-l-2 border-[#0068DA] pl-3 my-2 text-[var(--text-secondary)]">
                  {children}
                </blockquote>
              ),
              table: ({ children }) => (
                <div className="overflow-x-auto my-2 rounded-xl border border-[var(--border-subtle)]">
                  <table className="w-full text-xs border-collapse tabular-nums">{children}</table>
                </div>
              ),
              thead: ({ children }) => (
                <thead className="bg-[var(--bg-card-soft)] text-[var(--text-secondary)]">{children}</thead>
              ),
              th: ({ children }) => (
                <th className="px-2.5 py-1.5 text-left font-semibold border-b border-[var(--border-subtle)]">
                  {children}
                </th>
              ),
              td: ({ children }) => (
                <td className="px-2.5 py-1.5 border-b border-[var(--border-subtle)] last:border-b-0">
                  {children}
                </td>
              ),
              code: ({ children }) => (
                <code className="px-1.5 py-0.5 rounded-md bg-[var(--bg-card-soft)] text-[12px] font-mono">
                  {children}
                </code>
              ),
            }}
          >
            {seg.text}
          </ReactMarkdown>
        );
      })}
    </div>
  );
}
