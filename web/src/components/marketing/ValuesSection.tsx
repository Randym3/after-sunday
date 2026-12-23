import Link from "next/link";
import { Eyebrow, Headline, Section } from "@/components/marketing/ui";

export function ValuesSection() {
  return (
    <>
      <Section tone="deep">
        <div className="grid gap-10 lg:grid-cols-[1.1fr_0.9fr] lg:items-center lg:gap-16">
          <div>
            <Eyebrow>What matters most</Eyebrow>
            <Headline plain="Technology should serve the church." emphasis="Never replace it." className="mt-3.5 text-[clamp(34px,4.1vw,58px)]" />
            <p className="mt-6 max-w-lg text-base leading-7 text-stone">
              AI writes a first draft. A pastor reads it, edits it and decides
              whether it goes out. Changing an approved draft means approving it
              again. Nothing is ever sent on its own.
            </p>
          </div>
          <blockquote className="border-l-2 border-[#b4bc9e] py-5 pl-6 font-serif text-[25px] italic leading-[1.4] text-forest sm:text-[31px]">
            Discipleship is not a program. It is the ordinary life of God&apos;s
            people together.
          </blockquote>
        </div>
      </Section>

      <section className="bg-forest-deep px-5 py-14 text-center text-cream sm:py-[78px]">
        <h2 className="mx-auto max-w-[700px] font-serif text-[clamp(34px,4.1vw,58px)] font-normal leading-[1.12] tracking-[-0.045em]">Let&apos;s be a church on Monday, too.</h2>
        <p className="mx-auto mt-5 max-w-md text-base leading-7 text-[#d9dfd0]">
          Start with last Sunday&apos;s sermon. You&apos;ll have a draft to read in a few minutes.
        </p>
        <Link
          href="/app/sermons/new"
          className="mt-9 inline-flex rounded-[7px] bg-cream px-5 py-3 text-sm font-semibold text-forest-deep transition hover:bg-white"
        >
          Add your first sermon <span className="ml-2" aria-hidden="true">→</span>
        </Link>
      </section>
    </>
  );
}
