import Link from "next/link";

/** Shared pieces of the landing page: headlines, buttons and the cross mark. */

export function Headline({
  plain,
  emphasis,
  as: Tag = "h2",
  className = "",
}: {
  plain: string;
  emphasis?: string;
  as?: "h1" | "h2";
  className?: string;
}) {
  return (
    <Tag
      className={`font-serif font-normal leading-[0.98] tracking-[-0.035em] text-bark ${className}`}
    >
      {plain}
      {emphasis ? (
        <>
          {" "}
          <em className="block text-forest">{emphasis}</em>
        </>
      ) : null}
    </Tag>
  );
}

const buttonBase =
  "inline-flex items-center justify-center gap-2 rounded-lg px-5 py-3 text-sm font-semibold transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-forest";

export function PrimaryLink({ href, children }: { href: string; children: React.ReactNode }) {
  return (
    <Link
      href={href}
      className={`${buttonBase} bg-forest text-white shadow-[0_8px_20px_-10px_rgb(34_54_42/70%)] hover:bg-forest-deep`}
    >
      {children}
    </Link>
  );
}

export function SecondaryLink({ href, children }: { href: string; children: React.ReactNode }) {
  return (
    <Link
      href={href}
      className={`${buttonBase} border border-line bg-white/80 text-bark hover:border-forest/40 hover:bg-white`}
    >
      {children}
    </Link>
  );
}

export function CrossMark({ className = "" }: { className?: string }) {
  return (
    <svg viewBox="0 0 16 24" className={className} aria-hidden="true">
      <path d="M8 1v22M2.5 7.5h11" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
    </svg>
  );
}

export function Section({
  id,
  tone = "cream",
  children,
}: {
  id?: string;
  tone?: "cream" | "sage" | "deep";
  children: React.ReactNode;
}) {
  const background = {
    cream: "bg-cream",
    sage: "bg-gradient-to-br from-sage to-[#f1f2e8]",
    deep: "bg-gradient-to-b from-cream-deep to-cream",
  }[tone];

  return (
    <section id={id} className={`scroll-mt-20 border-t border-line ${background}`}>
      <div className="mx-auto max-w-[1160px] px-5 py-20 sm:px-8 sm:py-28">{children}</div>
    </section>
  );
}
