"use client";

import { useEffect, useState } from "react";

import { listTopics, updateSermon } from "@/lib/api/sermons";
import type { SermonUpdate } from "@/lib/api/sermons";
import { useToast } from "@/components/ui/Toast";
import { Card } from "@/components/ui/Card";
import type { ContentType, Sermon } from "@/types/sermon";

const TYPE_OPTIONS: { value: ContentType; label: string }[] = [
  { value: "sermon", label: "Sermon" },
  { value: "discussion", label: "Discussion" },
  { value: "other", label: "Other" },
];

const MAX_TOPICS = 8;

const selectClass =
  "mt-2 w-full rounded-2xl border border-edge bg-panel-2 px-4 py-3 text-sm text-ink outline-none transition focus:border-primary disabled:opacity-60";

export function SermonClassification({
  sermon,
  onSaved,
}: {
  sermon: Sermon;
  onSaved: (server: Sermon) => void;
}) {
  const [allTopics, setAllTopics] = useState<string[]>([]);
  const [saving, setSaving] = useState(false);
  const { toast } = useToast();
  const topics = sermon.topics ?? [];

  useEffect(() => {
    listTopics().then(setAllTopics, () => {});
  }, []);

  async function save(patch: SermonUpdate) {
    setSaving(true);
    try {
      onSaved(await updateSermon(sermon.id, patch));
      toast("Saved", "success");
    } catch {
      toast("Could not save. Try again.", "error");
    } finally {
      setSaving(false);
    }
  }

  return (
    <Card>
      <h2 className="text-lg font-semibold text-ink">Type and topics</h2>
      <p className="mt-1 text-sm text-ink-soft">
        {sermon.contentAnalyzedAt
          ? "Suggested by AI from the transcript. Correct anything that's off."
          : "Set automatically once the transcript is ready, or choose them yourself."}
      </p>

      <div className="mt-5 grid gap-5 sm:grid-cols-[minmax(0,14rem)_1fr]">
        <div>
          <label htmlFor="content-type" className="text-sm font-medium text-ink">
            Type
          </label>
          <select
            id="content-type"
            value={sermon.contentType ?? ""}
            disabled={saving}
            onChange={(event) =>
              void save({ contentType: event.target.value as ContentType })
            }
            className={selectClass}
          >
            {sermon.contentType ? null : <option value="">Not classified yet</option>}
            {TYPE_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="add-topic" className="text-sm font-medium text-ink">
            Topics
          </label>
          <ul className="mt-2 flex flex-wrap gap-2" aria-label="Topics">
            {topics.length === 0 ? (
              <li className="text-sm text-ink-soft">No topics yet.</li>
            ) : null}
            {topics.map((topic) => (
              <li
                key={topic}
                className="inline-flex items-center gap-1 rounded-full bg-primary/10 py-1 pl-3 pr-1 text-xs font-medium text-primary"
              >
                {topic}
                <button
                  type="button"
                  disabled={saving}
                  aria-label={`Remove ${topic}`}
                  onClick={() => void save({ topics: topics.filter((t) => t !== topic) })}
                  className="flex h-5 w-5 items-center justify-center rounded-full hover:bg-primary/20 disabled:opacity-60"
                >
                  ×
                </button>
              </li>
            ))}
          </ul>
          <select
            id="add-topic"
            value=""
            disabled={saving || topics.length >= MAX_TOPICS || allTopics.length === 0}
            onChange={(event) => {
              if (event.target.value) {
                void save({ topics: [...topics, event.target.value] });
              }
            }}
            className={selectClass}
          >
            <option value="">
              {topics.length >= MAX_TOPICS ? `Up to ${MAX_TOPICS} topics` : "Add a topic…"}
            </option>
            {allTopics
              .filter((topic) => !topics.includes(topic))
              .map((topic) => (
                <option key={topic} value={topic}>
                  {topic}
                </option>
              ))}
          </select>
        </div>
      </div>
    </Card>
  );
}
