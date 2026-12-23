/** A still of the app's "this week" view: the sermon, its draft, and a question. */
export function HeroPreview() {
  return (
    <div className="relative mx-auto w-full max-w-[540px]" aria-label="Preview of the After Sunday app" role="img">
      <div className="rounded-2xl border border-line bg-white/90 p-4 shadow-[0_30px_70px_-35px_rgb(31_42_35/45%)] backdrop-blur sm:p-5">
        <div className="flex items-center justify-between text-[11px] font-semibold uppercase tracking-[0.14em] text-stone">
          <span>Grace Church · This week</span>
          <span className="rounded-full bg-sage px-2.5 py-1 text-forest">2 things need you</span>
        </div>

        <div className="mt-4 rounded-xl bg-gradient-to-br from-moss to-forest-deep p-5 text-white">
          <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-white/70">
            Sunday&apos;s sermon · Romans 12:9–18
          </p>
          <p className="mt-2 font-serif text-3xl leading-none tracking-[-0.03em]">Let Love Be Genuine.</p>
          <div className="mt-4 flex flex-wrap gap-2 text-xs">
            <Pill>YouTube link added</Pill>
            <Pill>Transcript ready · 38 min</Pill>
          </div>
        </div>

        <div className="mt-3 rounded-xl border border-line bg-cream p-4">
          <div className="flex items-start justify-between gap-3">
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-stone">Follow-up draft</p>
              <p className="mt-1 font-serif text-xl tracking-[-0.02em]">Let love be genuine this week</p>
            </div>
            <span className="shrink-0 rounded-md bg-[#f6e7c8] px-2 py-1 text-[11px] font-semibold text-[#86551f]">
              Needs your approval
            </span>
          </div>
          <ul className="mt-3 space-y-1.5 text-sm text-stone">
            <li>· A short summary of the message</li>
            <li>· Three takeaways from Romans 12</li>
            <li>· Who could you weep with this week?</li>
          </ul>
          <div className="mt-4 flex gap-2">
            <span className="rounded-md border border-line bg-white px-3 py-1.5 text-xs font-semibold">Edit</span>
            <span className="rounded-md bg-forest px-3 py-1.5 text-xs font-semibold text-white">Approve</span>
          </div>
        </div>
      </div>

      <div className="absolute -bottom-8 -left-4 w-[78%] rounded-xl border border-line bg-white p-4 shadow-[0_20px_50px_-30px_rgb(31_42_35/55%)] sm:-left-10">
        <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-moss">Ask the Archive</p>
        <p className="mt-1.5 text-sm font-medium">What have we taught about forgiveness?</p>
        <p className="mt-1 text-xs text-stone">6 passages from 4 sermons · answer ready</p>
      </div>
    </div>
  );
}

function Pill({ children }: { children: React.ReactNode }) {
  return <span className="rounded-full bg-white/15 px-2.5 py-1">✓ {children}</span>;
}
