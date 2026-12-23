import { Eyebrow, Headline, Section } from "@/components/marketing/ui";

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
      <Eyebrow>How it works</Eyebrow>
      <div className="mt-3.5 grid gap-6 lg:grid-cols-[1fr_0.9fr] lg:items-end">
        <Headline plain="One sermon," emphasis="all week long." className="text-[clamp(34px,4.1vw,58px)]" />
        <p className="max-w-md text-base leading-7 text-stone">
          A few short steps across an ordinary week. Your
          team is in charge of every word that goes out.
        </p>
      </div>

      <ol className="mt-9 grid grid-cols-2 gap-2.5 sm:gap-3.5 lg:grid-cols-4">
        {days.map((item, index) => (
          <li key={item.day} className="flex flex-col rounded-lg border border-[#d7d9cb] bg-[#f8f8ef] p-4 sm:p-5">
            <p className="text-[10px] font-bold uppercase tracking-[0.13em] text-forest">
              {String(index + 1).padStart(2, "0")} · {item.day}
            </p>
            <h3 className="mt-3 font-serif text-xl tracking-[-0.03em] sm:text-[23px]">{item.title}</h3>
            <p className="mt-2 flex-1 text-xs leading-5 text-stone sm:text-sm sm:leading-6">{item.body}</p>
            <p className="mt-5 rounded-lg bg-cream px-3 py-2 font-mono text-[11px] text-forest">
              {item.screen}
            </p>
          </li>
        ))}
      </ol>
    </Section>
  );
}
