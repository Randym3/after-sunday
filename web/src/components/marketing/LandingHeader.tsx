import Link from "next/link";
import { CrossMark } from "@/components/marketing/ui";

const navItems = [
  { label: "How it works", href: "#how-it-works" },
  { label: "Ask the Archive", href: "#ask" },
  { label: "For church leaders", href: "#leaders" },
];

export function LandingHeader() {
  return (
    <header className="sticky top-0 z-40 border-b border-transparent bg-cream/80 backdrop-blur-md supports-[backdrop-filter]:bg-cream/65">
      <nav
        aria-label="Main navigation"
        className="mx-auto flex max-w-[1160px] items-center justify-between px-5 py-4 sm:px-8"
      >
        <Link href="/" className="flex items-center gap-2.5 text-bark">
          <CrossMark className="h-6 w-4 text-[#b0763f]" />
          <span className="font-serif text-2xl tracking-[-0.04em]">After Sunday</span>
        </Link>

        <div className="flex items-center gap-7">
          {navItems.map((item) => (
            <a
              key={item.href}
              href={item.href}
              className="hidden text-sm text-stone transition hover:text-bark md:inline"
            >
              {item.label}
            </a>
          ))}
          <Link
            href="/app/dashboard"
            className="rounded-lg bg-forest px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-forest-deep"
          >
            Open the app <span aria-hidden="true">↗</span>
          </Link>
        </div>
      </nav>
    </header>
  );
}
