import Link from "next/link";
import { Headline, Section } from "@/components/marketing/ui";

export function ValuesSection() {
  return (
    <>
      <Section tone="deep">
        <div className="grid gap-10 lg:grid-cols-[1.1fr_0.9fr] lg:items-center lg:gap-16">
          <div>
            <Headline plain="Technology should serve the church." emphasis="Never replace it." className="text-4xl sm:text-5xl" />
            <p className="mt-6 max-w-lg text-base leading-7 text-stone">
              AI writes a first draft. A pastor reads it, edits it and decides
              whether it goes out. Changing an approved draft means approving it
              again. Nothing is ever sent on its own.
            </p>
          </div>
          <blockquote className="border-l-2 border-moss/40 pl-6 font-serif text-2xl italic leading-snug text-[#3c4640]">
            Discipleship is not a program. It is the ordinary life of God&apos;s
            people together.
          </blockquote>
        </div>
      </Section>

      <section className="bg-gradient-to-br from-forest to-forest-deep px-5 py-24 text-center text-white">
        <h2 className="font-serif text-4xl tracking-[-0.03em] sm:text-6xl">Let&apos;s be a church on Monday, too.</h2>
        <p className="mx-auto mt-5 max-w-md text-base leading-7 text-white/75">
          Start with last Sunday&apos;s sermon. You&apos;ll have a draft to read in a few minutes.
        </p>
        <Link
          href="/app/sermons/new"
          className="mt-9 inline-flex rounded-lg bg-white px-5 py-3 text-sm font-semibold text-forest-deep transition hover:bg-cream"
        >
          Add your first sermon <span className="ml-2" aria-hidden="true">→</span>
        </Link>
      </section>
    </>
  );
}
