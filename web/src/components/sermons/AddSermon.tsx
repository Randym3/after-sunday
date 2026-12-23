"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useId, useState } from "react";

import { useToast } from "@/components/ui/Toast";
import { listMembers } from "@/lib/api/members";
import { createSermon } from "@/lib/api/sermons";
import { previewYoutubeVideo, type YoutubePreview } from "@/lib/api/youtube";
import { cn } from "@/lib/utils/cn";
import type { CreateSermonInput } from "@/types/sermon";

type Source = "youtube" | "transcript";

type Details = Pick<CreateSermonInput, "title" | "preacher" | "scriptureReference" | "preachedAt">;

type Preview =
  | { state: "idle" }
  | { state: "loading" }
  | { state: "ready"; video: YoutubePreview }
  | { state: "error"; message: string };

const YOUTUBE_URL = /^(https?:\/\/)?((www|m)\.)?(youtube\.com\/(watch\?.*v=|live\/|shorts\/)|youtu\.be\/)[\w-]{6,}/i;

const inputClass =
  "w-full rounded-2xl border border-edge bg-panel-2 px-4 py-3 text-sm text-ink placeholder:text-ink-soft/70 focus:outline-none";

/** Loads video details as soon as a YouTube link is pasted, cancelling stale requests. */
function useYoutubePreview(url: string): Preview {
  const [result, setResult] = useState<{ url: string; preview: Preview } | null>(null);
  const trimmed = url.trim();
  const looksValid = YOUTUBE_URL.test(trimmed);

  useEffect(() => {
    if (!looksValid) return;
    const controller = new AbortController();
    const handle = window.setTimeout(() => {
      previewYoutubeVideo(trimmed, controller.signal).then(
        (video) => setResult({ url: trimmed, preview: { state: "ready", video } }),
        (error: unknown) => {
          if (controller.signal.aborted) return;
          const message = error instanceof Error ? error.message : "Couldn't load that video.";
          setResult({ url: trimmed, preview: { state: "error", message } });
        }
      );
    }, 300);
    return () => {
      window.clearTimeout(handle);
      controller.abort();
    };
  }, [trimmed, looksValid]);

  if (!trimmed) return { state: "idle" };
  if (!looksValid) return { state: "error", message: "Paste a link to a YouTube video, like youtube.com/watch?v=…" };
  // Until this exact link has an answer, show it as loading (never the previous video).
  return result?.url === trimmed ? result.preview : { state: "loading" };
}

function formatDuration(seconds: number | null): string | null {
  if (!seconds) return null;
  const h = Math.floor(seconds / 3600);
  const m = Math.round((seconds % 3600) / 60);
  return h ? `${h} hr ${m} min` : `${m} min`;
}

function VideoCard({ preview }: { preview: Preview }) {
  if (preview.state === "idle") return null;
  if (preview.state === "error") {
    return <p className="text-sm text-coral">{preview.message}</p>;
  }
  if (preview.state === "loading") {
    return (
      <div className="flex gap-4 rounded-2xl border border-edge p-3" role="status" aria-label="Loading video details">
        <div className="skeleton-line aspect-video w-36 shrink-0 rounded-xl!" />
        <div className="flex-1 space-y-2 py-1">
          <div className="skeleton-line h-3.5 w-4/5" />
          <div className="skeleton-line h-3 w-1/2" />
        </div>
      </div>
    );
  }
  const { video } = preview;
  const meta = [video.channelName, formatDuration(video.durationSeconds)].filter(Boolean).join(" · ");
  return (
    <div className="rise-in space-y-3">
      <div className="flex gap-4 rounded-2xl border border-edge p-3">
        {video.thumbnailUrl ? (
          // eslint-disable-next-line @next/next/no-img-element -- remote YouTube thumbnail; no image domain config needed
          <img src={video.thumbnailUrl} alt="" className="aspect-video w-36 shrink-0 rounded-xl object-cover" />
        ) : null}
        <div className="min-w-0 py-1">
          <p className="line-clamp-2 text-sm font-semibold text-ink">{video.title}</p>
          {meta ? <p className="mt-1 text-xs text-ink-soft">{meta}</p> : null}
        </div>
      </div>
      {video.existingSermonId ? (
        <p className="rounded-2xl bg-amber-50 px-4 py-3 text-sm text-amber-900">
          This video is already in your archive.{" "}
          <Link href={`/app/sermons/${video.existingSermonId}`} className="font-semibold underline underline-offset-2">
            Open that sermon
          </Link>
        </p>
      ) : null}
    </div>
  );
}

function Field({ label, hint, children, htmlFor }: {
  label: string;
  hint?: string;
  htmlFor: string;
  children: React.ReactNode;
}) {
  return (
    <div className="space-y-1.5">
      <label htmlFor={htmlFor} className="text-sm font-medium text-ink">
        {label}
        {hint ? <span className="ml-1.5 font-normal text-ink-soft">{hint}</span> : null}
      </label>
      {children}
    </div>
  );
}

export function AddSermon() {
  const router = useRouter();
  const { toast } = useToast();
  const id = useId();
  const [source, setSource] = useState<Source>("youtube");
  const [url, setUrl] = useState("");
  const [transcript, setTranscript] = useState("");
  const [details, setDetails] = useState<Details>({ title: "", preacher: "", scriptureReference: "", preachedAt: "" });
  const [edited, setEdited] = useState<Set<keyof Details>>(new Set());
  const [preachers, setPreachers] = useState<string[]>([]);
  const [submitting, setSubmitting] = useState(false);
  const [showErrors, setShowErrors] = useState(false);
  const preview = useYoutubePreview(url);

  useEffect(() => {
    listMembers().then(
      (members) => setPreachers(members.map((m) => `${m.firstName} ${m.lastName}`.trim())),
      () => {}
    );
  }, []);

  // The video fills in any field the person hasn't typed in themselves.
  const video = source === "youtube" && preview.state === "ready" ? preview.video : null;
  const suggested: Details = {
    title: video?.title ?? "",
    preacher: "",
    scriptureReference: video?.scriptureReference ?? "",
    preachedAt: video?.uploadDate ?? "",
  };
  const value = (field: keyof Details) => (edited.has(field) ? details[field] : details[field] || suggested[field]) ?? "";
  const setField = (field: keyof Details, next: string) => {
    setDetails((current) => ({ ...current, [field]: next }));
    setEdited((current) => new Set(current).add(field));
  };

  const sourceError =
    source === "youtube"
      ? preview.state === "ready"
        ? video?.existingSermonId
          ? "This video is already in your archive."
          : null
        : preview.state === "error"
          ? preview.message
          : "Paste the sermon's YouTube link."
      : transcript.trim()
        ? null
        : "Paste the sermon transcript.";
  const titleError = value("title").trim() ? null : "Give the sermon a title.";

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (sourceError || titleError) {
      setShowErrors(true);
      return;
    }
    setSubmitting(true);
    try {
      const sermon = await createSermon({
        title: value("title").trim(),
        preacher: value("preacher").trim() || undefined,
        scriptureReference: value("scriptureReference").trim() || undefined,
        preachedAt: value("preachedAt") || undefined,
        sourceType: source,
        youtubeUrl: source === "youtube" ? url.trim() : undefined,
        transcript: source === "transcript" ? transcript.trim() : undefined,
      });
      toast(
        source === "youtube" ? "Sermon added. Captions are importing in the background." : "Sermon added.",
        "success"
      );
      router.push(`/app/sermons/${sermon.id}`);
    } catch (error) {
      toast(error instanceof Error ? error.message : "Couldn't add the sermon. Please try again.", "error");
      setSubmitting(false);
    }
  }

  return (
    <form onSubmit={submit} noValidate className="mx-auto max-w-2xl space-y-4">
      <section className="space-y-4 rounded-3xl bg-panel p-6 shadow-card">
        <div className="flex items-center justify-between gap-4">
          <h2 className="text-base font-semibold text-ink">1. Where is the sermon?</h2>
          <div role="tablist" aria-label="Sermon source" className="flex rounded-full bg-panel-2 p-1 text-sm">
            {(["youtube", "transcript"] as const).map((option) => (
              <button
                key={option}
                type="button"
                role="tab"
                aria-selected={source === option}
                onClick={() => setSource(option)}
                className={cn(
                  "rounded-full px-4 py-1.5 font-medium transition",
                  source === option ? "bg-panel text-ink shadow-sm" : "text-ink-soft hover:text-ink"
                )}
              >
                {option === "youtube" ? "YouTube link" : "Paste transcript"}
              </button>
            ))}
          </div>
        </div>

        {source === "youtube" ? (
          <>
            <input
              id={`${id}-url`}
              aria-label="YouTube link"
              type="url"
              inputMode="url"
              autoFocus
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              placeholder="https://www.youtube.com/watch?v=…"
              className={inputClass}
            />
            {url.trim() ? (
              <VideoCard preview={preview} />
            ) : (
              <p className="text-sm text-ink-soft">
                We fill in the details from the video and import its captions for you.
              </p>
            )}
          </>
        ) : (
          <>
            <textarea
              id={`${id}-transcript`}
              aria-label="Transcript"
              value={transcript}
              onChange={(e) => setTranscript(e.target.value)}
              rows={10}
              placeholder="Paste the full sermon transcript here."
              className={cn(inputClass, "resize-y leading-6")}
            />
            {showErrors && sourceError ? <p className="text-sm text-coral">{sourceError}</p> : null}
          </>
        )}
      </section>

      <section className="space-y-4 rounded-3xl bg-panel p-6 shadow-card">
        <h2 className="text-base font-semibold text-ink">2. Check the details</h2>
        <Field label="Title" htmlFor={`${id}-title`}>
          <input
            id={`${id}-title`}
            value={value("title")}
            onChange={(e) => setField("title", e.target.value)}
            aria-invalid={showErrors && Boolean(titleError)}
            className={inputClass}
          />
          {showErrors && titleError ? <p className="text-sm text-coral">{titleError}</p> : null}
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Preacher" hint="optional" htmlFor={`${id}-preacher`}>
            <input
              id={`${id}-preacher`}
              list={`${id}-preachers`}
              value={value("preacher")}
              onChange={(e) => setField("preacher", e.target.value)}
              className={inputClass}
            />
            <datalist id={`${id}-preachers`}>
              {preachers.map((name) => (
                <option key={name} value={name} />
              ))}
            </datalist>
          </Field>
          <Field label="Date preached" hint="optional" htmlFor={`${id}-date`}>
            <input
              id={`${id}-date`}
              type="date"
              value={value("preachedAt")}
              onChange={(e) => setField("preachedAt", e.target.value)}
              className={inputClass}
            />
          </Field>
        </div>
        <Field label="Scripture" hint="optional" htmlFor={`${id}-scripture`}>
          <input
            id={`${id}-scripture`}
            value={value("scriptureReference")}
            onChange={(e) => setField("scriptureReference", e.target.value)}
            placeholder="e.g. Mark 4:35–41"
            className={inputClass}
          />
        </Field>
      </section>

      <div className="flex items-center justify-end gap-3">
        {showErrors && source === "youtube" && sourceError ? (
          <p className="mr-auto text-sm text-coral">{sourceError}</p>
        ) : null}
        <Link href="/app/sermons" className="rounded-full px-5 py-2.5 text-sm font-medium text-ink-soft hover:bg-panel-2 hover:text-ink">
          Cancel
        </Link>
        <button
          type="submit"
          disabled={submitting}
          className="rounded-full bg-primary px-6 py-2.5 text-sm font-medium text-white shadow-sm transition hover:bg-primary-strong disabled:opacity-50"
        >
          {submitting ? "Adding…" : "Add sermon"}
        </button>
      </div>
    </form>
  );
}
