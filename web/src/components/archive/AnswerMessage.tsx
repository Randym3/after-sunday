"use client";

import Link from "next/link";
import { memo, useState } from "react";

import type { ArchiveAssistantMessage, ArchiveCitation } from "@/types/archive";

const MARKER = /(\[\d+\])/g;

function formatDate(value: string | null): string | null {
  if (!value) return null;
  const date = new Date(`${value}T00:00:00`);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
}

function sourceMeta(source: ArchiveCitation): string {
  return [source.preacher, formatDate(source.preachedAt), source.scriptureReference]
    .filter(Boolean)
    .join(" · ");
}

/** Source numbers the answer cites, in first-cited order, ignoring numbers that don't exist. */
function citedNumbers(text: string, sourceCount: number): number[] {
  const seen: number[] = [];
  for (const match of text.matchAll(/\[(\d+)\]/g)) {
    const n = Number(match[1]);
    if (n >= 1 && n <= sourceCount && !seen.includes(n)) seen.push(n);
  }
  return seen;
}

function AnswerText({ text, anchor, sourceCount, writing }: {
  text: string;
  anchor: string;
  sourceCount: number;
  writing: boolean;
}) {
  return (
    <p className={`whitespace-pre-wrap text-[15px] leading-7 text-ink ${writing ? "writing-caret" : ""}`}>
      {text.split(MARKER).map((segment, index) => {
        const n = Number(segment.match(/^\[(\d+)\]$/)?.[1]);
        if (!n || n > sourceCount) return <span key={index}>{segment}</span>;
        return (
          <a
            key={index}
            href={`#${anchor}-${n}`}
            aria-label={`Source ${n}`}
            className="mx-0.5 inline-flex h-5 min-w-5 items-center justify-center rounded-full bg-primary/10 px-1 align-baseline text-xs font-semibold text-primary hover:bg-primary/20"
          >
            {n}
          </a>
        );
      })}
    </p>
  );
}

function SearchingPlaceholder() {
  return (
    <div role="status" aria-label="Searching the sermon archive" className="space-y-2.5 py-1">
      <p className="text-sm text-ink-soft">Searching your sermons…</p>
      <div className="skeleton-line h-3 w-11/12" />
      <div className="skeleton-line h-3 w-4/5" />
      <div className="skeleton-line h-3 w-2/3" />
    </div>
  );
}

function SourceCard({ source, number, anchor }: {
  source: ArchiveCitation;
  number: number;
  anchor: string;
}) {
  return (
    <Link
      id={`${anchor}-${number}`}
      href={`/app/sermons/${source.sermonId}`}
      className="group block scroll-mt-24 rounded-2xl border border-edge bg-panel-2 p-4 transition hover:border-primary/40 hover:bg-panel"
    >
      <div className="flex items-baseline justify-between gap-3">
        <p className="text-sm font-semibold text-ink">
          <span className="mr-1.5 text-primary">{number}</span>
          {source.title ?? "Untitled sermon"}
        </p>
        <span className="shrink-0 text-xs font-medium text-primary opacity-0 transition group-hover:opacity-100 group-focus-visible:opacity-100">
          Open →
        </span>
      </div>
      {sourceMeta(source) ? <p className="mt-0.5 text-xs text-ink-soft">{sourceMeta(source)}</p> : null}
      <p className="mt-2 line-clamp-3 text-sm leading-6 text-ink-soft">“{source.excerpt}”</p>
    </Link>
  );
}

function CopyButton({ text }: { text: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <button
      type="button"
      onClick={() => {
        void navigator.clipboard.writeText(text).then(() => {
          setCopied(true);
          window.setTimeout(() => setCopied(false), 1500);
        });
      }}
      className="rounded-full px-3 py-1 text-xs font-medium text-ink-soft transition hover:bg-panel-2 hover:text-ink"
    >
      {copied ? "Copied" : "Copy"}
    </button>
  );
}

export const AnswerMessage = memo(function AnswerMessage({ message, index, onRetry }: {
  message: ArchiveAssistantMessage;
  index: number;
  onRetry?: () => void;
}) {
  const anchor = `answer-${index}-source`;
  const { phase, content, sources } = message;

  if (phase === "error") {
    return (
      <div role="alert" className="rise-in rounded-3xl border border-red-200 bg-red-50 px-5 py-4 text-sm leading-6 text-red-800">
        {content ? <p className="mb-2 whitespace-pre-wrap text-ink">{content}</p> : null}
        <p>{message.errorMessage}</p>
        {onRetry ? (
          <button type="button" onClick={onRetry} className="mt-2 font-semibold underline underline-offset-2">
            Try again
          </button>
        ) : null}
      </div>
    );
  }

  const cited = citedNumbers(content, sources.length);
  // When nothing is cited yet (or ever), show the two best matches so staff can still check the source.
  const shown = cited.length > 0 ? cited : phase === "done" ? [1, 2].filter((n) => n <= sources.length) : [];

  return (
    <article className="rise-in rounded-3xl bg-panel p-6 shadow-card" aria-busy={phase !== "done"}>
      {phase === "searching" || (phase === "writing" && !content) ? (
        <>
          {sources.length > 0 ? (
            <p className="mb-3 text-xs font-medium text-mint">
              Found {sources.length} passage{sources.length === 1 ? "" : "s"}. Writing an answer…
            </p>
          ) : null}
          <SearchingPlaceholder />
        </>
      ) : (
        <AnswerText text={content} anchor={anchor} sourceCount={sources.length} writing={phase === "writing"} />
      )}

      {shown.length > 0 ? (
        <section className="mt-5 space-y-2" aria-label="Sources">
          <h3 className="text-xs font-semibold uppercase tracking-widest text-ink-soft">
            {cited.length > 0 ? "Sources" : "Closest passages"}
          </h3>
          {shown.map((n) => (
            <SourceCard key={n} source={sources[n - 1]} number={n} anchor={anchor} />
          ))}
        </section>
      ) : null}

      {phase === "done" && content && sources.length > 0 ? (
        <div className="mt-4 flex items-center justify-between gap-3 border-t border-edge pt-3">
          <p className="text-xs text-ink-soft">AI draft. Check the sources before using it.</p>
          <CopyButton text={content} />
        </div>
      ) : null}
    </article>
  );
});
