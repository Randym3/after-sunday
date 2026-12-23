"use client";

import { useCallback, useEffect, useRef, useState } from "react";

type Source = { title: string; reference: string };
type Example = { question: string; answer: string; sources: Source[] };

// Sample sermons, written for this page. Not a real church's teaching.
const examples: Example[] = [
  {
    question: "What have we taught about forgiveness?",
    answer:
      "Forgiveness came up as a response to grace, not a feeling we wait for [1]. Matthew 18 tied it to the size of the debt we have been forgiven [1]. In the Joseph series, forgiveness came before trust was rebuilt [2].",
    sources: [
      { title: "Seventy Times Seven", reference: "Matthew 18:21–35" },
      { title: "Meant for Good", reference: "Genesis 50:15–21" },
    ],
  },
  {
    question: "How do we care for someone who is grieving?",
    answer:
      "Show up and stay. The Romans 12 sermon called the church to weep with those who weep, not to fix the grief [1]. The sermon on Lazarus noted that Jesus wept, even knowing what he was about to do [2].",
    sources: [
      { title: "Let Love Be Genuine", reference: "Romans 12:9–18" },
      { title: "Jesus Wept", reference: "John 11:28–44" },
    ],
  },
  {
    question: "What does it mean to be a living sacrifice?",
    answer:
      "Offering ordinary life to God, not only Sunday [1]. The sermon on Romans 12:1 described worship as how we work, rest and treat people [1]. The next week showed Scripture renewing the mind through daily habits [2].",
    sources: [
      { title: "Living Sacrifices", reference: "Romans 12:1" },
      { title: "Renewed Minds", reference: "Romans 12:2" },
    ],
  },
];

type Phase = "idle" | "searching" | "writing" | "done";

const tokenize = (text: string) => text.match(/\[\d+\]|\S+\s*/g) ?? [];

export function ArchivePreview() {
  const [selected, setSelected] = useState(0);
  const [phase, setPhase] = useState<Phase>("idle");
  const [shown, setShown] = useState(0);
  const rootRef = useRef<HTMLDivElement>(null);
  const timers = useRef<number[]>([]);

  const example = examples[selected];
  const tokens = tokenize(example.answer);

  const play = useCallback((index: number) => {
    timers.current.forEach(window.clearTimeout);
    timers.current.length = 0;
    setSelected(index);

    const total = tokenize(examples[index].answer).length;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      setShown(total);
      setPhase("done");
      return;
    }

    setShown(0);
    setPhase("searching");
    timers.current.push(
      window.setTimeout(() => {
        setPhase("writing");
        for (let i = 1; i <= total; i += 1) {
          timers.current.push(
            window.setTimeout(() => {
              setShown(i);
              if (i === total) setPhase("done");
            }, i * 45),
          );
        }
      }, 700),
    );
  }, []);

  // Play the first example once, when it scrolls into view.
  useEffect(() => {
    const node = rootRef.current;
    if (!node) return;
    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) {
          play(0);
          observer.disconnect();
        }
      },
      { threshold: 0.4 },
    );
    observer.observe(node);
    const pending = timers.current;
    return () => {
      observer.disconnect();
      pending.forEach(window.clearTimeout);
    };
  }, [play]);

  return (
    <div ref={rootRef} className="rounded-2xl border border-line bg-white p-4 shadow-[0_30px_70px_-40px_rgb(31_42_35/45%)] sm:p-6">
      <div className="flex flex-wrap gap-2" role="group" aria-label="Sample questions">
        {examples.map((item, index) => (
          <button
            key={item.question}
            type="button"
            onClick={() => play(index)}
            aria-pressed={index === selected}
            className={`rounded-full border px-3.5 py-2 text-left text-xs font-medium transition ${
              index === selected
                ? "border-forest bg-forest text-white"
                : "border-line bg-cream text-bark hover:border-forest/40"
            }`}
          >
            {item.question}
          </button>
        ))}
      </div>

      <div className="mt-6 min-h-[260px]" aria-live="polite">
        <p className="ml-auto w-fit max-w-[85%] rounded-2xl rounded-br-md bg-sage px-4 py-2.5 text-sm">
          {example.question}
        </p>

        {phase === "searching" || phase === "idle" ? (
          <div className="mt-5 space-y-2.5" aria-label="Searching your sermons">
            <p className="text-xs text-stone">Searching your sermons…</p>
            <div className="skeleton-line h-3 w-11/12 rounded" />
            <div className="skeleton-line h-3 w-9/12 rounded" />
            <div className="skeleton-line h-3 w-10/12 rounded" />
          </div>
        ) : (
          <>
            <p className="mt-5 text-[15px] leading-7 text-bark">
              {tokens.slice(0, shown).map((token, index) =>
                /^\[\d+\]$/.test(token) ? (
                  <span
                    key={index}
                    className="mx-0.5 inline-flex h-5 min-w-5 items-center justify-center rounded bg-sage px-1 align-text-top text-[11px] font-semibold text-forest"
                  >
                    {token.slice(1, -1)}
                  </span>
                ) : (
                  <span key={index}>{token}</span>
                ),
              )}
              {phase === "writing" ? <span className="writing-caret" aria-hidden="true" /> : null}
            </p>

            <div className="mt-5 grid gap-2 sm:grid-cols-2">
              {example.sources.map((source, index) => (
                <div key={source.title} className="rise-in rounded-lg border border-line bg-cream px-3 py-2.5">
                  <p className="text-xs font-semibold">
                    <span className="mr-1.5 text-forest">{index + 1}</span>
                    {source.title}
                  </p>
                  <p className="mt-0.5 text-[11px] text-stone">{source.reference}</p>
                </div>
              ))}
            </div>
          </>
        )}
      </div>
    </div>
  );
}
