import type { Metadata } from "next";
import { Inter, Newsreader } from "next/font/google";

const newsreader = Newsreader({
  variable: "--font-newsreader",
  subsets: ["latin"],
  style: ["normal", "italic"],
});

const inter = Inter({ variable: "--font-inter", subsets: ["latin"] });

export const metadata: Metadata = {
  title: "After Sunday — Church life goes beyond Sunday",
  description:
    "Turn Sunday's sermon into a follow-up your team approves, and keep every sermon searchable all week.",
};

export default function MarketingLayout({ children }: { children: React.ReactNode }) {
  return (
    <div
      className={`${newsreader.variable} ${inter.variable} flex-1 bg-cream font-body text-bark`}
    >
      {children}
    </div>
  );
}
