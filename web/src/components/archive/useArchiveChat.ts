"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { streamArchiveAnswer } from "@/lib/api/archive";
import { ApiError } from "@/lib/api/client";
import type {
  ArchiveAssistantMessage,
  ArchiveChatMessage,
  ArchiveHistoryTurn,
} from "@/types/archive";

// The API accepts at most 10 history turns of 4000 characters each.
const MAX_HISTORY_TURNS = 10;
const MAX_TURN_CHARS = 4000;

function toHistory(messages: ArchiveChatMessage[]): ArchiveHistoryTurn[] {
  return messages
    .filter((m) => m.role === "user" || (m.phase === "done" && m.content.trim()))
    .map(({ role, content }) => ({ role, content: content.slice(0, MAX_TURN_CHARS) }))
    .slice(-MAX_HISTORY_TURNS);
}

/** Conversation state for Ask the Archive, with streamed answers and a stop button. */
export function useArchiveChat() {
  const [messages, setMessages] = useState<ArchiveChatMessage[]>([]);
  const abortRef = useRef<AbortController | null>(null);
  const busy = messages.some(
    (m) => m.role === "assistant" && (m.phase === "searching" || m.phase === "writing")
  );

  useEffect(() => () => abortRef.current?.abort(), []);

  const updateLast = useCallback(
    (change: (message: ArchiveAssistantMessage) => ArchiveAssistantMessage) => {
      setMessages((current) => {
        const last = current.at(-1);
        if (last?.role !== "assistant") return current;
        return [...current.slice(0, -1), change(last)];
      });
    },
    []
  );

  const run = useCallback(
    async (question: string, before: ArchiveChatMessage[]) => {
      const trimmed = question.trim();
      if (!trimmed || busy) return;

      const history = toHistory(before);
      setMessages([
        ...before,
        { role: "user", content: trimmed },
        { role: "assistant", phase: "searching", content: "", sources: [] },
      ]);

      const controller = new AbortController();
      abortRef.current = controller;
      try {
        for await (const event of streamArchiveAnswer(trimmed, history, controller.signal)) {
          if (event.type === "sources") {
            updateLast((m) => ({ ...m, phase: "writing", sources: event.sources }));
          } else if (event.type === "delta") {
            updateLast((m) => ({ ...m, phase: "writing", content: m.content + event.text }));
          } else if (event.type === "done") {
            updateLast((m) => ({ ...m, phase: "done" }));
          } else {
            updateLast((m) => ({ ...m, phase: "error", errorMessage: event.message }));
          }
        }
        // A stream that ends without done or error was cut off in transit.
        updateLast((m) =>
          m.phase === "writing" || m.phase === "searching"
            ? { ...m, phase: "error", errorMessage: "The connection dropped before the answer finished." }
            : m
        );
      } catch (error) {
        if (controller.signal.aborted) {
          updateLast((m) => ({ ...m, phase: "done", content: m.content.trimEnd() }));
          return;
        }
        const message =
          error instanceof ApiError
            ? error.message
            : "Something went wrong while searching the archive.";
        updateLast((m) => ({ ...m, phase: "error", errorMessage: message }));
      } finally {
        if (abortRef.current === controller) abortRef.current = null;
      }
    },
    [busy, updateLast]
  );

  const ask = useCallback((question: string) => run(question, messages), [run, messages]);

  const stop = useCallback(() => abortRef.current?.abort(), []);

  /** Ask the question behind a failed answer again. */
  const retry = useCallback(() => {
    const lastQuestion = messages.findLast((m) => m.role === "user");
    if (!lastQuestion || busy) return;
    void run(lastQuestion.content, messages.slice(0, -2));
  }, [run, busy, messages]);

  const reset = useCallback(() => {
    abortRef.current?.abort();
    setMessages([]);
  }, []);

  return { messages, busy, ask, stop, retry, reset };
}
