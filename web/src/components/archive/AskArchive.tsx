"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { askArchive, getArchiveStatus } from "@/lib/api/archive";
import { ApiError } from "@/lib/api/client";
import { useToast } from "@/components/ui/Toast";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import type {
  ArchiveAssistantMessage,
  ArchiveChatMessage,
  ArchiveCitation,
  ArchiveHistoryTurn,
  ArchiveStatus,
} from "@/types/archive";

const EXAMPLE_QUESTIONS = [
  "What has our church taught about fear?",
  "How have recent sermons described prayer?",
  "What themes keep coming up in our sermons?",
];

function formatDate(value: string | null): string | null {
  if (!value) return null;
  const date = new Date(`${value}T00:00:00`);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleDateString(undefined, {
    year: "numeric",
    month: "long",
    day: "numeric",
  });
}

function citationLabel(citation: ArchiveCitation): string {
  const parts: string[] = [];
  if (citation.preacher) parts.push(citation.preacher);
  const date = formatDate(citation.preachedAt);
  if (date) parts.push(date);
  if (citation.scriptureReference) parts.push(citation.scriptureReference);
  return parts.join(" · ");
}

function AnswerText({
  text,
  citationPrefix,
}: {
  text: string;
  citationPrefix: string;
}) {
  // Render [n] markers as small citation chips; leave other text untouched.
  const segments = text.split(/(\[\d+\])/g);
  return (
    <p className="whitespace-pre-wrap text-[15px] leading-7 text-ink">
      {segments.map((segment, index) => {
        const match = segment.match(/^\[(\d+)\]$/);
        if (match) {
          return (
            <a
              key={index}
              href={`#${citationPrefix}-${match[1]}`}
              className="mx-0.5 inline-flex h-5 min-w-5 items-center justify-center rounded-full bg-primary/10 px-1 align-baseline text-xs font-semibold text-primary hover:bg-primary/20"
            >
              {match[1]}
            </a>
          );
        }
        return <span key={index}>{segment}</span>;
      })}
    </p>
  );
}

function AskingSwirl() {
  return (
    <div
      role="status"
      aria-live="polite"
      className="flex flex-col items-center justify-center py-16 text-center"
    >
      <div className="relative h-16 w-16">
        <div className="absolute inset-0 rounded-full border border-mint/20" />
        <div
          className="absolute inset-1 animate-spin rounded-full border-2 border-transparent border-r-primary border-t-primary"
          style={{ animationDuration: "1.1s" }}
        />
        <div
          className="absolute inset-4 animate-spin rounded-full border-2 border-transparent border-b-mint border-l-mint"
          style={{ animationDuration: "1.8s", animationDirection: "reverse" }}
        />
      </div>
      <p className="mt-5 text-sm text-ink-soft">
        Searching the sermon archive…
      </p>
    </div>
  );
}

function CitedPassages({
  message,
  citationPrefix,
}: {
  message: ArchiveAssistantMessage;
  citationPrefix: string;
}) {
  if (message.citations.length === 0) return null;

  return (
    <div className="mt-5 space-y-3">
      <h3 className="text-sm font-semibold uppercase tracking-widest text-mint">
        Cited passages
      </h3>
      {message.citations.map((citation, index) => (
        <a
          key={`${citation.sermonId}-${citation.chunkIndex}`}
          id={`${citationPrefix}-${index + 1}`}
          href={`/app/sermons/${citation.sermonId}`}
          onClick={(event) => {
            event.preventDefault();
            window.location.href = `/app/sermons/${citation.sermonId}`;
          }}
          className="block"
        >
          <Card className="transition hover:shadow-lg">
            <div className="flex items-start justify-between gap-4">
              <div>
                <p className="text-sm font-semibold text-ink">
                  [{index + 1}] {citation.title ?? "Untitled sermon"}
                </p>
                {citationLabel(citation) ? (
                  <p className="mt-0.5 text-xs text-ink-soft">
                    {citationLabel(citation)}
                  </p>
                ) : null}
              </div>
              <span
                className="shrink-0 text-xs font-medium text-primary hover:underline"
                aria-hidden
              >
                Open sermon →
              </span>
            </div>
            <p className="mt-3 border-l-2 border-mint/40 pl-3 text-sm italic leading-6 text-ink-soft">
              “{citation.excerpt}”
            </p>
          </Card>
        </a>
      ))}
    </div>
  );
}

function AssistantMessage({
  message,
  messageIndex,
}: {
  message: ArchiveAssistantMessage;
  messageIndex: number;
}) {
  if (message.error) {
    return (
      <div
        role="alert"
        className="rounded-3xl border border-red-200 bg-red-50 px-5 py-4 text-sm leading-6 text-red-800"
      >
        {message.content}
      </div>
    );
  }

  const citationPrefix = `citation-${messageIndex}`;
  return (
    <Card>
      <div className="mb-4 flex items-center justify-between gap-4">
        <h2 className="text-sm font-semibold uppercase tracking-widest text-mint">
          Draft answer
        </h2>
        <span className="text-right text-xs text-ink-soft">
          {message.retrieved} passage
          {message.retrieved === 1 ? "" : "s"} found
          {message.aiModel
            ? ` · ${message.aiProvider}/${message.aiModel}`
            : ""}
        </span>
      </div>
      <AnswerText text={message.content} citationPrefix={citationPrefix} />
      <p className="mt-4 text-xs leading-5 text-ink-soft">
        AI-generated draft for staff review — verify the cited passages before
        using this content anywhere.
      </p>
      <CitedPassages message={message} citationPrefix={citationPrefix} />
    </Card>
  );
}

export function AskArchive() {
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [messages, setMessages] = useState<ArchiveChatMessage[]>([]);
  const threadRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const { toast } = useToast();
  const [status, setStatus] = useState<ArchiveStatus | null>(null);

  useEffect(() => {
    // Informational only: if this fails the page still works, so stay quiet.
    getArchiveStatus().then(setStatus, () => {});
  }, []);

  useEffect(() => {
    const thread = threadRef.current;
    if (thread) thread.scrollTop = thread.scrollHeight;
  }, [messages, loading]);

  useEffect(() => {
    if (!loading) inputRef.current?.focus();
  }, [loading]);

  const submitQuestion = useCallback(
    async (value: string) => {
      const trimmed = value.trim();
      if (!trimmed || loading) return;

      const history: ArchiveHistoryTurn[] = messages
        .filter((message) => !("error" in message && message.error))
        // The API caps each history turn at 4000 chars; trim long answers instead of failing the follow-up.
        .map(({ role, content }) => ({ role, content: content.slice(0, 4000) }))
        .slice(-10);
      const userMessage = { role: "user" as const, content: trimmed };

      setMessages((current) => [...current, userMessage]);
      setQuestion("");
      setLoading(true);

      try {
        const response = await askArchive(trimmed, history);
        const assistantMessage: ArchiveAssistantMessage = {
          ...response,
          role: "assistant",
          content: response.answer,
        };
        setMessages((current) => [...current, assistantMessage]);
      } catch (error) {
        const message =
          error instanceof ApiError
            ? error.message
            : "Something went wrong while searching the archive.";
        toast(message, "error");
        setMessages((current) => [
          ...current,
          {
            role: "assistant",
            content: message,
            citations: [],
            retrieved: 0,
            aiProvider: null,
            aiModel: null,
            error: true,
          },
        ]);
      } finally {
        setLoading(false);
      }
    },
    [loading, messages, toast]
  );

  const startNewConversation = useCallback(() => {
    if (loading) return;
    setMessages([]);
    setQuestion("");
  }, [loading]);

  return (
    <div className="space-y-6">
      {status && status.total > 0 ? (
        <p className="text-sm text-ink-soft">
          {status.indexed >= status.total
            ? `All ${status.total} sermons are searchable.`
            : `${status.indexed} of ${status.total} sermons are searchable so far. Answers may miss sermons that aren't indexed yet.`}
        </p>
      ) : null}
      <div
        ref={threadRef}
        role="log"
        aria-live="polite"
        aria-label="Archive conversation"
        className="max-h-[min(62vh,720px)] space-y-4 overflow-y-auto pr-1"
      >
        {messages.length === 0 ? (
          <Card className="bg-panel-2">
            <p className="text-sm leading-6 text-ink-soft">
              Ask about what your church has heard and taught across its sermon
              archive. After Sunday will draft a grounded answer with cited
              passages for staff review.
            </p>
            <div className="mt-5 flex flex-wrap gap-2">
              {EXAMPLE_QUESTIONS.map((example) => (
                <Button
                  key={example}
                  type="button"
                  variant="secondary"
                  disabled={loading}
                  onClick={() => void submitQuestion(example)}
                  className="text-left"
                >
                  {example}
                </Button>
              ))}
            </div>
          </Card>
        ) : null}

        {messages.map((message, index) =>
          message.role === "user" ? (
            <div
              key={`${message.role}-${index}`}
              className="ml-auto max-w-3xl rounded-3xl bg-primary px-5 py-3 text-[15px] leading-7 text-white shadow-sm"
            >
              <p className="whitespace-pre-wrap">{message.content}</p>
            </div>
          ) : (
            <AssistantMessage
              key={`${message.role}-${index}`}
              message={message}
              messageIndex={index}
            />
          )
        )}

        {loading ? (
          <Card>
            <AskingSwirl />
          </Card>
        ) : null}
      </div>

      <Card>
        <form
          onSubmit={(event) => {
            event.preventDefault();
            void submitQuestion(question);
          }}
          className="flex flex-col gap-3 sm:flex-row sm:items-end"
        >
          <div className="w-full">
            <label htmlFor="archive-question" className="sr-only">
              Your question
            </label>
            <textarea
              ref={inputRef}
              id="archive-question"
              value={question}
              onChange={(event) => setQuestion(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter" && !event.shiftKey) {
                  event.preventDefault();
                  void submitQuestion(question);
                }
              }}
              placeholder="Ask a follow-up about past sermons…"
              maxLength={1000}
              rows={2}
              disabled={loading}
              className="w-full resize-none rounded-2xl border border-edge bg-panel-2 px-5 py-3 text-sm text-ink placeholder:text-ink-soft/70 focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20 disabled:cursor-not-allowed disabled:opacity-60"
            />
            <p className="mt-2 text-xs text-ink-soft">
              Press Enter to ask · Shift+Enter for a new line
            </p>
          </div>
          <Button type="submit" disabled={loading || !question.trim()}>
            {loading ? "Searching…" : "Ask"}
          </Button>
        </form>
      </Card>

      {messages.length > 0 ? (
        <div className="flex justify-end">
          <Button
            type="button"
            variant="ghost"
            disabled={loading}
            onClick={startNewConversation}
          >
            New conversation
          </Button>
        </div>
      ) : null}
    </div>
  );
}
