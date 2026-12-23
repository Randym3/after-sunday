import { Eyebrow, Headline, PrimaryLink, SecondaryLink, Section } from "@/components/marketing/ui";

const setup = [
  { step: "Add your church", detail: "Your church's name and logo go on every email." },
  { step: "Bring in past sermons", detail: "Pull them from your YouTube channel in one go." },
  { step: "Add members and groups", detail: "Small groups, ministries, or the whole church." },
  { step: "Review each week", detail: "Approve the draft, pick who gets it, send." },
];

export function LeadersSection() {
  return (
    <Section id="leaders">
      <div className="grid gap-12 lg:grid-cols-[1fr_1fr] lg:items-center lg:gap-16">
        <div>
          <Eyebrow>For church leaders</Eyebrow>
          <Headline plain="Make it your church's." emphasis="No new system to learn." className="mt-3.5 text-[clamp(34px,4.1vw,58px)]" />
          <p className="mt-6 max-w-lg text-base leading-7 text-stone">
            Members don&apos;t need an account. They get a warm email from your
            church. Staff do the rest from one simple dashboard.
          </p>
          <div className="mt-8 flex flex-col gap-3 sm:flex-row">
            <PrimaryLink href="/app/dashboard">
              Open the dashboard <span aria-hidden="true">→</span>
            </PrimaryLink>
            <SecondaryLink href="/app/members">Add your members</SecondaryLink>
          </div>
        </div>

        <div className="rounded-xl border border-line bg-[#fffefa] p-6 sm:p-8">
          <h3 className="font-serif text-2xl tracking-[-0.02em]">Set up in an afternoon.</h3>
          <ol className="mt-5 divide-y divide-line">
            {setup.map((item, index) => (
              <li key={item.step} className="py-4">
                <p className="text-sm font-semibold">
                  {String(index + 1).padStart(2, "0")} · {item.step}
                </p>
                <p className="mt-1 text-xs text-stone">{item.detail}</p>
              </li>
            ))}
          </ol>
        </div>
      </div>
    </Section>
  );
}
