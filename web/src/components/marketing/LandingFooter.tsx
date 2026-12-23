import Link from "next/link";

const links = [
  { label: "Dashboard", href: "/app/dashboard" },
  { label: "Sermons", href: "/app/sermons" },
  { label: "Ask the Archive", href: "/app/ask" },
];

export function LandingFooter() {
  return (
    <footer className="border-t border-line bg-cream">
      <div className="mx-auto flex max-w-[1160px] flex-col gap-4 px-5 py-8 text-xs text-stone sm:flex-row sm:items-center sm:justify-between sm:px-8">
        <p>After Sunday · Built for the local church.</p>
        <nav aria-label="Footer" className="flex gap-5">
          {links.map((link) => (
            <Link key={link.href} href={link.href} className="hover:text-bark">
              {link.label}
            </Link>
          ))}
        </nav>
      </div>
    </footer>
  );
}
