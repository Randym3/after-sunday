import { Eyebrow, Headline, Section } from "@/components/marketing/ui";

const features = [
  {
    title: "Every sermon, in one place.",
    body: "Paste a YouTube link or bring in past sermons from your channel. Transcripts, summaries and Scripture references stay together.",
    status: "Transcript ready",
  },
  {
    title: "A follow-up worth reading.",
    body: "After Sunday drafts a summary, takeaways and reflection questions. Your team edits and approves it, then sends it to a group or your whole list.",
    status: "Approved by Pastor Mike",
  },
  {
    title: "What has our church taught?",
    body: "Ask a question and get an answer drawn only from your own sermons, with the passages it came from.",
    status: "Answer with 3 sources",
  },
];

export function FeatureRows() {
  return (
    <Section>
      <Eyebrow>From the pulpit to the person</Eyebrow>
      <div className="mt-3.5 grid gap-6 lg:grid-cols-[1fr_0.9fr] lg:items-end">
        <Headline
          plain="The Word doesn't stop"
          emphasis="at the church door."
          className="text-[clamp(34px,4.1vw,58px)]"
        />
        <p className="max-w-md text-base leading-7 text-stone">
          One sermon a week becomes a follow-up for your people and a library
          your leaders can search.
        </p>
      </div>

      <div className="mt-14 divide-y divide-line border-y border-line">
        {features.map((feature) => (
          <article
            key={feature.title}
            className="grid gap-3 py-8 md:grid-cols-[0.9fr_1.3fr_auto] md:items-center md:gap-10"
          >
            <h3 className="font-serif text-2xl tracking-[-0.02em]">{feature.title}</h3>
            <p className="text-sm leading-6 text-stone">{feature.body}</p>
            <span className="w-fit rounded-[5px] bg-[#e6eddf] px-2.5 py-1.5 text-[11px] font-medium text-moss">
              ✓ {feature.status}
            </span>
          </article>
        ))}
      </div>
    </Section>
  );
}
