import { Headline, Section } from "@/components/marketing/ui";

const days = [
  {
    day: "Sunday",
    title: "Preach.",
    body: "Stream the sermon to YouTube like you already do.",
    screen: "youtube.com/watch?v=…",
  },
  {
    day: "Monday",
    title: "Paste the link.",
    body: "The title, preacher and date fill in. The transcript arrives on its own.",
    screen: "Captions importing…",
  },
  {
    day: "Tuesday",
    title: "Approve the draft.",
    body: "Edit it until it sounds like your church. Send yourself a test first.",
    screen: "Draft → Approved",
  },
  {
    day: "Wednesday",
    title: "Send it.",
    body: "Pick a group or your whole list. It goes out from your church's name.",
    screen: "Sent to 48 people",
  },
];

export function WeekSection() {
  return (
    <Section id="how-it-works" tone="sage">
      <div className="grid gap-6 lg:grid-cols-[1fr_0.9fr] lg:items-end">
        <Headline plain="One sermon," emphasis="all week long." className="text-4xl sm:text-6xl" />
        <p className="max-w-md text-base leading-7 text-stone">
          A few short steps across an ordinary week. Your
          team is in charge of every word that goes out.
        </p>
      </div>

      <ol className="mt-14 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {days.map((item, index) => (
          <li key={item.day} className="flex flex-col rounded-2xl border border-line/80 bg-white/70 p-5">
            <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-moss">
              {String(index + 1).padStart(2, "0")} · {item.day}
            </p>
            <h3 className="mt-4 font-serif text-2xl tracking-[-0.02em]">{item.title}</h3>
            <p className="mt-2 flex-1 text-sm leading-6 text-stone">{item.body}</p>
            <p className="mt-5 rounded-lg bg-cream px-3 py-2 font-mono text-[11px] text-forest">
              {item.screen}
            </p>
          </li>
        ))}
      </ol>
    </Section>
  );
}
