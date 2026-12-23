import { AskSection } from "@/components/marketing/AskSection";
import { FeatureRows } from "@/components/marketing/FeatureRows";
import { LandingFooter } from "@/components/marketing/LandingFooter";
import { LandingHero } from "@/components/marketing/LandingHero";
import { LeadersSection } from "@/components/marketing/LeadersSection";
import { ScriptureBand } from "@/components/marketing/ScriptureBand";
import { ValuesSection } from "@/components/marketing/ValuesSection";
import { WeekSection } from "@/components/marketing/WeekSection";

export default function MarketingHomePage() {
  return (
    <>
      <LandingHero />
      <ScriptureBand />
      <main>
        <FeatureRows />
        <WeekSection />
        <AskSection />
        <LeadersSection />
        <ValuesSection />
      </main>
      <LandingFooter />
    </>
  );
}
