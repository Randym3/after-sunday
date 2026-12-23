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
      className={`font-serif font-normal leading-[1.12] tracking-[-0.045em] text-bark ${className}`}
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
  "inline-flex items-center justify-center gap-2 rounded-[7px] px-5 py-3 text-sm font-semibold transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-forest";

export function PrimaryLink({ href, children }: { href: string; children: React.ReactNode }) {
  return (
    <Link
      href={href}
      className={`${buttonBase} bg-forest text-white hover:bg-forest-deep`}
    >
      {children}
    </Link>
  );
}

export function SecondaryLink({ href, children }: { href: string; children: React.ReactNode }) {
  return (
    <Link
      href={href}
      className={`${buttonBase} border border-[#bdb5a5] bg-transparent text-bark hover:bg-[#eee6d9]`}
    >
      {children}
    </Link>
  );
}

export function CrossMark({ className = "" }: { className?: string }) {
  return (
    <svg viewBox="0 0 26 34" className={className} aria-hidden="true">
      <path
        d="M13 2v28M4 11h18M7 32h12"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.7"
        strokeLinecap="round"
      />
    </svg>
  );
}

export function Eyebrow({ children }: { children: React.ReactNode }) {
  return (
    <p className="text-[11px] font-bold uppercase tracking-[0.19em] text-brass">{children}</p>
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
    sage: "bg-sage",
    deep: "bg-[#f3ede1]",
  }[tone];

  return (
    <section id={id} className={`scroll-mt-20 border-t border-line ${background}`}>
      <div className="mx-auto max-w-[1240px] px-5 py-14 sm:px-8 sm:py-[70px] lg:px-12 lg:py-[100px]">{children}</div>
    </section>
  );
}
