"use client";

import { useCallback, useState } from "react";

import { askArchive } from "@/lib/api/archive";
import { ApiError } from "@/lib/api/client";
import { useToast } from "@/components/ui/Toast";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import type { ArchiveCitation, AskResponse } from "@/types/archive";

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

function AnswerText({ text }: { text: string }) {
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
              href={`#citation-${match[1]}`}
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

export function AskArchive() {
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<AskResponse | null>(null);
  const { toast } = useToast();

  const submit = useCallback(async () => {
    const trimmed = question.trim();
    if (!trimmed || loading) return;
    setLoading(true);
    setResult(null);
    try {
      const response = await askArchive(trimmed);
      setResult(response);
    } catch (error) {
      const message =
        error instanceof ApiError
          ? error.message
          : "Something went wrong while searching the archive.";
      toast(message, "error");
    } finally {
      setLoading(false);
    }
  }, [question, loading, toast]);

  return (
    <div className="space-y-6">
      <Card>
        <form
          onSubmit={(event) => {
            event.preventDefault();
            void submit();
          }}
          className="flex flex-col gap-3 sm:flex-row"
        >
          <input
            type="text"
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            placeholder="Ask about past sermons — e.g. “What has the pastor said about fear?”"
            maxLength={1000}
            aria-label="Your question"
            className="w-full rounded-full border border-edge bg-panel-2 px-5 py-3 text-sm text-ink placeholder:text-ink-soft/70 focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20"
          />
          <Button type="submit" disabled={loading || !question.trim()}>
            {loading ? "Searching…" : "Ask"}
          </Button>
        </form>
      </Card>

      {loading ? (
        <Card>
          <AskingSwirl />
        </Card>
      ) : null}

      {result ? (
        <>
          <Card>
            <div className="mb-4 flex items-center justify-between gap-4">
              <h2 className="text-sm font-semibold uppercase tracking-widest text-mint">
                Draft answer
              </h2>
              <span className="text-xs text-ink-soft">
                {result.retrieved} passage{result.retrieved === 1 ? "" : "s"} found
                {result.aiModel ? ` · ${result.aiProvider}/${result.aiModel}` : ""}
              </span>
            </div>
            <AnswerText text={result.answer} />
            <p className="mt-4 text-xs leading-5 text-ink-soft">
              AI-generated draft for staff review — verify the cited passages
              before using this content anywhere.
            </p>
          </Card>

          {result.citations.length > 0 ? (
            <div className="space-y-3">
              <h2 className="text-sm font-semibold uppercase tracking-widest text-mint">
                Cited passages
              </h2>
              {result.citations.map((citation, index) => (
                <a
                  key={`${citation.sermonId}-${citation.chunkIndex}`}
                  id={`citation-${index + 1}`}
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
                          [{index + 1}]{" "}
                          {citation.title ?? "Untitled sermon"}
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
          ) : null}
        </>
      ) : null}

      {!loading && !result ? (
        <Card className="bg-panel-2">
          <p className="text-sm leading-6 text-ink-soft">
            Ask a question and After Sunday will search every indexed sermon
            transcript, then draft an answer with citations to the passages it
            used. The archive grows as sermons are added.
          </p>
        </Card>
      ) : null}
    </div>
  );
}
