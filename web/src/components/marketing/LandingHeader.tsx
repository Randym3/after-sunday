import Link from "next/link";
import { CrossMark } from "@/components/marketing/ui";

const navItems = [
  { label: "How it works", href: "#how-it-works" },
  { label: "Ask the Archive", href: "#ask" },
  { label: "For church leaders", href: "#leaders" },
];

export function LandingHeader() {
  return (
    <div className="relative z-10">
      <nav
        aria-label="Main navigation"
        className="mx-auto flex h-[68px] max-w-[1240px] items-center justify-between px-5 sm:h-[85px] sm:px-8 lg:px-12"
      >
        <Link href="/" className="flex items-center gap-2.5 text-bark">
          <CrossMark className="h-[31px] w-[25px] text-brass" />
          <span className="font-serif text-[23px] tracking-[-1.5px] sm:text-[27px]">After Sunday</span>
        </Link>

        <div className="flex items-center gap-[27px]">
          {navItems.map((item) => (
            <a
              key={item.href}
              href={item.href}
              className="hidden text-[13px] text-bark hover:underline md:inline"
            >
              {item.label}
            </a>
          ))}
          <Link
            href="/app/dashboard"
            className="rounded-[7px] bg-forest px-3 py-2 text-xs font-semibold sm:px-5 sm:py-3 sm:text-sm text-white transition hover:bg-forest-deep"
          >
            Open the app <span aria-hidden="true">↗</span>
          </Link>
        </div>
      </nav>
    </div>
  );
}
