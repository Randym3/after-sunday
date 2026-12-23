import { HeroPreview } from "@/components/marketing/HeroPreview";
import { LandingHeader } from "@/components/marketing/LandingHeader";
import { Headline, PrimaryLink, SecondaryLink } from "@/components/marketing/ui";

export function LandingHero() {
  return (
    <div className="relative overflow-hidden">
      {/* Morning light through a sanctuary window. */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_at_78%_8%,rgb(246_206_140/55%),transparent_55%),radial-gradient(ellipse_at_95%_70%,rgb(232_236_223/90%),transparent_60%)]"
      />
      <svg
        aria-hidden="true"
        viewBox="0 0 400 560"
        className="pointer-events-none absolute -right-24 top-10 hidden h-[640px] text-[#e7d6b8] lg:block"
      >
        <path
          d="M20 560V200C20 100 110 20 200 20s180 80 180 180v360"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
        />
        <path d="M200 20v540M20 300h360" stroke="currentColor" strokeWidth="1" opacity="0.6" />
      </svg>

      <LandingHeader />

      <section className="relative mx-auto grid max-w-[1160px] gap-14 px-5 pb-20 pt-12 sm:px-8 sm:pt-20 lg:grid-cols-[1fr_1fr] lg:items-center lg:pb-28">
        <div>
          <Headline
            as="h1"
            plain="Church life goes"
            emphasis="beyond Sunday."
            className="text-[3.4rem] sm:text-7xl lg:text-[5.4rem]"
          />
          <p className="mt-7 max-w-lg text-lg leading-8 text-stone">
            Paste Sunday&apos;s YouTube link. After Sunday brings in the transcript,
            drafts a follow-up your pastors approve, and keeps every sermon
            searchable all week.
          </p>
          <div className="mt-9 flex flex-col gap-3 sm:flex-row">
            <PrimaryLink href="/app/sermons/new">
              Add your first sermon <span aria-hidden="true">→</span>
            </PrimaryLink>
            <SecondaryLink href="#how-it-works">See how it works</SecondaryLink>
          </div>
          <p className="mt-7 flex items-center gap-2 text-sm text-stone">
            <span className="h-2 w-2 rounded-full bg-moss" aria-hidden="true" />
            AI writes drafts. Your pastors approve. Nothing sends on its own.
          </p>
        </div>

        <HeroPreview />
      </section>
    </div>
  );
}
