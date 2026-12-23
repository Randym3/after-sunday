"use client";

import { useEffect, useLayoutEffect, useRef, useState } from "react";

import { AnswerMessage } from "@/components/archive/AnswerMessage";
import { useArchiveChat } from "@/components/archive/useArchiveChat";
import { getArchiveStatus } from "@/lib/api/archive";
import type { ArchiveStatus } from "@/types/archive";

const EXAMPLE_QUESTIONS = [
  "What has our church taught about fear?",
  "How have recent sermons described prayer?",
  "What themes keep coming up in our sermons?",
];

function StatusLine({ status }: { status: ArchiveStatus | null }) {
  if (!status || status.total === 0) return null;
  const complete = status.indexed >= status.total;
  return (
    <p className="text-xs text-ink-soft">
      {complete
        ? `All ${status.total} sermons are searchable.`
        : `${status.indexed} of ${status.total} sermons are searchable so far, so answers may miss a few.`}
    </p>
  );
}

function Composer({ busy, onAsk, onStop }: {
  busy: boolean;
  onAsk: (question: string) => void;
  onStop: () => void;
}) {
  const [value, setValue] = useState("");
  const inputRef = useRef<HTMLTextAreaElement>(null);

  // Grow with the text, up to about six lines.
  useLayoutEffect(() => {
    const input = inputRef.current;
    if (!input) return;
    input.style.height = "auto";
    input.style.height = `${Math.min(input.scrollHeight, 168)}px`;
  }, [value]);

  useEffect(() => {
    if (!busy) inputRef.current?.focus();
  }, [busy]);

  function submit() {
    if (busy || !value.trim()) return;
    onAsk(value);
    setValue("");
  }

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        submit();
      }}
      className="flex items-end gap-2 rounded-3xl border border-edge bg-panel p-2 shadow-card focus-within:border-primary/50"
    >
      <label htmlFor="archive-question" className="sr-only">
        Ask about past sermons
      </label>
      <textarea
        ref={inputRef}
        id="archive-question"
        value={value}
        onChange={(event) => setValue(event.target.value)}
        onKeyDown={(event) => {
          if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
            event.preventDefault();
            submit();
          }
        }}
        placeholder="Ask about past sermons…"
        maxLength={1000}
        rows={1}
        className="max-h-42 flex-1 resize-none bg-transparent px-3 py-2 text-[15px] leading-6 text-ink placeholder:text-ink-soft/70 focus:outline-none shadow-none!"
      />
      {busy ? (
        <button
          type="button"
          onClick={onStop}
          className="rounded-full border border-edge px-4 py-2 text-sm font-medium text-ink transition hover:bg-panel-2"
        >
          Stop
        </button>
      ) : (
        <button
          type="submit"
          disabled={!value.trim()}
          className="rounded-full bg-primary px-5 py-2 text-sm font-medium text-white transition hover:bg-primary-strong disabled:opacity-40"
        >
          Ask
        </button>
      )}
    </form>
  );
}

export function AskArchive() {
  const { messages, busy, ask, stop, retry, reset } = useArchiveChat();
  const [status, setStatus] = useState<ArchiveStatus | null>(null);
  const endRef = useRef<HTMLDivElement>(null);
  const followRef = useRef(true);

  useEffect(() => {
    // Informational only: the page works without it.
    getArchiveStatus().then(setStatus, () => {});
  }, []);

  // Follow the answer as it streams, unless the reader has scrolled up to read something.
  useEffect(() => {
    const onScroll = () => {
      followRef.current =
        window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 160;
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  useEffect(() => {
    if (followRef.current) endRef.current?.scrollIntoView({ block: "end" });
  }, [messages]);

  const lastIndex = messages.length - 1;

  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-4 pb-4">
      {messages.length === 0 ? (
        <div className="rounded-3xl bg-panel p-6 shadow-card">
          <p className="text-[15px] leading-7 text-ink">
            Ask what your church has heard and taught. You get a draft answer that points to the exact sermon passages it came from.
          </p>
          <div className="mt-5 flex flex-wrap gap-2">
            {EXAMPLE_QUESTIONS.map((example) => (
              <button
                key={example}
                type="button"
                onClick={() => void ask(example)}
                className="rounded-full border border-edge bg-panel-2 px-4 py-2 text-left text-sm text-ink transition hover:border-primary/40 hover:bg-panel"
              >
                {example}
              </button>
            ))}
          </div>
          <div className="mt-5">
            <StatusLine status={status} />
          </div>
        </div>
      ) : null}

      <div role="log" aria-label="Archive conversation" className="flex flex-col gap-4">
        {messages.map((message, index) =>
          message.role === "user" ? (
            <p
              key={index}
              className="rise-in ml-auto max-w-[85%] whitespace-pre-wrap rounded-3xl bg-primary px-5 py-3 text-[15px] leading-7 text-white shadow-sm"
            >
              {message.content}
            </p>
          ) : (
            <AnswerMessage
              key={index}
              message={message}
              index={index}
              onRetry={index === lastIndex ? retry : undefined}
            />
          )
        )}
      </div>

      <div ref={endRef} />

      <div className="sticky bottom-4 z-10 mt-2 space-y-2 bg-gradient-to-t from-app via-app/90 to-transparent pt-6">
        <Composer busy={busy} onAsk={(q) => void ask(q)} onStop={stop} />
        <div className="flex items-center justify-between px-3">
          <p className="text-xs text-ink-soft">Enter to ask · Shift+Enter for a new line</p>
          {messages.length > 0 ? (
            <button
              type="button"
              onClick={reset}
              className="text-xs font-medium text-ink-soft underline-offset-2 hover:text-ink hover:underline"
            >
              New conversation
            </button>
          ) : null}
        </div>
      </div>
    </div>
  );
}
