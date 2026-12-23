import { ArchivePreview } from "@/components/marketing/ArchivePreview";
import { Headline, Section } from "@/components/marketing/ui";

export function AskSection() {
  return (
    <Section id="ask" tone="deep">
      <div className="grid gap-12 lg:grid-cols-[0.85fr_1.15fr] lg:items-center lg:gap-16">
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-moss">Ask the Archive</p>
          <Headline
            plain="What has our church"
            emphasis="already taught?"
            className="mt-4 text-4xl sm:text-6xl"
          />
          <p className="mt-6 max-w-md text-base leading-7 text-stone">
            Small group leaders and staff can ask a question and get an answer
            from your own sermons in seconds. Every answer shows the passages it
            came from, so you can check it before you use it.
          </p>
          <p className="mt-5 text-sm text-stone">Try a question. These answers use sample sermons.</p>
        </div>

        <ArchivePreview />
      </div>
    </Section>
  );
}
