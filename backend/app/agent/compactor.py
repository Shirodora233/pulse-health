from __future__ import annotations

import asyncio
from typing import Any
from uuid import UUID

from app.domain.entities import ChatMessage, ChatSession
from app.domain.enums import ChatRole
from app.domain.repositories import BaseChatRepository, BaseLLMProvider


class ConversationCompactor:
    """Pure OOP context manager: background compaction at ~50k chars, hard cap at 100k chars."""

    SOFT_LIMIT_CHARS: int = 50_000
    HARD_LIMIT_CHARS: int = 100_000
    KEEP_RECENT_MESSAGES: int = 8

    def __init__(self, chat_repo: BaseChatRepository, llm: BaseLLMProvider) -> None:
        self._chat_repo = chat_repo
        self._llm = llm
        self._active_tasks: set[UUID] = set()

    @staticmethod
    def estimate_chars(summary_text: str, messages: list[ChatMessage]) -> int:
        return len(summary_text) + sum(len(m.content) for m in messages)

    async def prepare_context(
        self, user_id: UUID, session_id: UUID
    ) -> tuple[str, list[dict[str, Any]]]:
        """Returns (summary_text, recent_messages_for_llm), enforcing the 100k hard limit."""
        session = await self._chat_repo.get_session(user_id, session_id)
        if not session:
            return "", []

        uncompacted = await self._chat_repo.list_uncompacted_messages(
            session_id, session.compacted_before_at
        )
        total_chars = self.estimate_chars(session.summary_text, uncompacted)

        # Hard cap (100k): compact synchronously before calling LLM
        if total_chars >= self.HARD_LIMIT_CHARS and len(uncompacted) > self.KEEP_RECENT_MESSAGES:
            session = await self._compact_now(session, uncompacted)
            uncompacted = await self._chat_repo.list_uncompacted_messages(
                session_id, session.compacted_before_at
            )

        # Final hard safety clamp so prompt payload never exceeds 100k chars
        summary = session.summary_text[:12_000]
        budget = max(self.HARD_LIMIT_CHARS - len(summary), 4_000)
        selected: list[dict[str, Any]] = []
        used = 0
        for msg in reversed(uncompacted):
            if msg.role not in (ChatRole.USER, ChatRole.ASSISTANT):
                continue
            msg_len = len(msg.content)
            if used + msg_len > budget and selected:
                break
            selected.append({"role": msg.role.value, "content": msg.content})
            used += msg_len
        selected.reverse()
        return summary, selected

    async def schedule_background_if_needed(self, user_id: UUID, session_id: UUID) -> None:
        """Triggers non-blocking background compaction once context crosses ~50k chars."""
        if session_id in self._active_tasks:
            return
        session = await self._chat_repo.get_session(user_id, session_id)
        if not session:
            return
        uncompacted = await self._chat_repo.list_uncompacted_messages(
            session_id, session.compacted_before_at
        )
        if (
            self.estimate_chars(session.summary_text, uncompacted) >= self.SOFT_LIMIT_CHARS
            and len(uncompacted) > self.KEEP_RECENT_MESSAGES
        ):
            self._active_tasks.add(session_id)
            asyncio.create_task(self._run_background(session, uncompacted))

    async def _run_background(
        self, session: ChatSession, uncompacted: list[ChatMessage]
    ) -> None:
        try:
            await self._compact_now(session, uncompacted)
        except Exception:
            pass
        finally:
            self._active_tasks.discard(session.id)

    async def _compact_now(
        self, session: ChatSession, uncompacted: list[ChatMessage]
    ) -> ChatSession:
        to_compact = uncompacted[: -self.KEEP_RECENT_MESSAGES]
        if not to_compact:
            return session

        cutoff_ts = to_compact[-1].created_at
        transcript = "\n".join(
            f"{m.role.value}: {m.content[:800]}" for m in to_compact
        )[-30_000:]

        new_summary = ""
        if self._llm.is_live:
            try:
                res = await self._llm.complete_json(
                    (
                        "You are a conversation memory compactor for a personal health assistant. "
                        "Merge the existing summary and the older conversation transcript into a concise, "
                        "high-signal summary preserving user health facts, preferences, logged trends, and open goals. "
                        'Return JSON: {"summary": "..."} (under 2000 characters).'
                    ),
                    f"Existing Summary:\n{session.summary_text or 'None'}\n\nOlder Messages:\n{transcript}",
                )
                new_summary = str(res.get("summary", "")).strip()
            except Exception:
                new_summary = ""

        if not new_summary:
            # Deterministic fallback compaction
            snippets = [f"{m.role.value}: {m.content[:120]}" for m in to_compact[-12:]]
            merged = f"{session.summary_text}\n" + "\n".join(snippets)
            new_summary = merged.strip()[-4000:]

        await self._chat_repo.update_session_compaction(session.id, new_summary, cutoff_ts)
        session.summary_text = new_summary
        session.compacted_before_at = cutoff_ts
        return session
