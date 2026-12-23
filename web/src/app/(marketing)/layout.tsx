import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "After Sunday — Church life goes beyond Sunday",
  description:
    "Turn Sunday's sermon into a follow-up your team approves, and keep every sermon searchable all week.",
};

export default function MarketingLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex-1 bg-cream font-body text-bark">
      <a
        href="#how-it-works"
        className="absolute -top-20 left-2.5 z-50 bg-white p-2.5 text-forest-deep focus:top-2.5"
      >
        Skip to how it works
      </a>
      {children}
    </div>
  );
}
