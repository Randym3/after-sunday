"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { Card } from "@/components/ui/Card";
import { listSermons } from "@/lib/api/sermons";
import type { Sermon } from "@/types/sermon";

interface NextStep {
  sermon: Sermon;
  action: string;
}

/** What each sermon needs from staff next, most urgent first. */
function nextSteps(sermons: Sermon[]): NextStep[] {
  const steps: NextStep[] = [];
  for (const sermon of sermons) {
    if (sermon.aiDraftStatus === "draft_ready") steps.push({ sermon, action: "Review the follow-up draft" });
    else if (sermon.aiDraftStatus === "approved" && sermon.emailStatus !== "sent") steps.push({ sermon, action: "Send the approved follow-up" });
    else if (sermon.transcriptStatus === "failed") steps.push({ sermon, action: "Transcript failed, add one by hand" });
    else if (sermon.transcriptStatus === "ready" && sermon.aiDraftStatus === "not_started" && sermon.contentType !== "discussion" && sermon.contentType !== "other")
      steps.push({ sermon, action: "Generate a follow-up draft" });
  }
  return steps.slice(0, 5);
}

function MetricCard({ label, value }: { label: string; value: number | null }) {
  return (
    <Card>
      <p className="text-sm text-ink-soft">{label}</p>
      {value === null ? (
        <p className="skeleton-line mt-3 h-10 w-12 rounded-lg!" />
      ) : (
        <p className="mt-3 text-4xl font-semibold text-ink">{value}</p>
      )}
    </Card>
  );
}

export function DashboardMetrics() {
  const [sermons, setSermons] = useState<Sermon[] | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    let cancelled = false;
    listSermons().then(
      (data) => !cancelled && setSermons(data),
      () => !cancelled && setError(true)
    );
    return () => {
      cancelled = true;
    };
  }, []);

  if (error) {
    return <p className="text-sm text-ink-soft">Couldn&apos;t load your sermons. Refresh the page to try again.</p>;
  }

  const steps = sermons ? nextSteps(sermons) : [];
  const count = (test: (s: Sermon) => boolean) => (sermons ? sermons.filter(test).length : null);

  return (
    <div className="space-y-4">
      <div className="grid gap-4 md:grid-cols-3">
        <MetricCard label="Sermons" value={count(() => true)} />
        <MetricCard label="Drafts needing review" value={count((s) => s.aiDraftStatus === "draft_ready")} />
        <MetricCard label="Follow-ups sent" value={count((s) => s.emailStatus === "sent")} />
      </div>

      {sermons && sermons.length === 0 ? (
        <Card>
          <p className="text-base font-semibold text-ink">Add your first sermon</p>
          <p className="mt-1 text-sm leading-6 text-ink-soft">
            Paste a YouTube link or a transcript. After Sunday drafts a follow-up for you to review.
          </p>
          <Link href="/app/sermons/new" className="mt-4 inline-flex rounded-full bg-primary px-5 py-2.5 text-sm font-medium text-white hover:bg-primary-strong">
            Add a sermon
          </Link>
        </Card>
      ) : null}

      {steps.length > 0 ? (
        <Card>
          <h2 className="text-base font-semibold text-ink">Up next</h2>
          <ul className="mt-3 divide-y divide-edge">
            {steps.map(({ sermon, action }) => (
              <li key={sermon.id}>
                <Link href={`/app/sermons/${sermon.id}`} className="flex items-center justify-between gap-4 py-3 text-sm hover:text-primary">
                  <span className="min-w-0">
                    <span className="block truncate font-medium text-ink">{sermon.title}</span>
                    <span className="text-ink-soft">{action}</span>
                  </span>
                  <span aria-hidden className="text-ink-soft">→</span>
                </Link>
              </li>
            ))}
          </ul>
        </Card>
      ) : null}
    </div>
  );
}
