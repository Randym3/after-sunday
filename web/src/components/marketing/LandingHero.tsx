import Image from "next/image";
import { LandingHeader } from "@/components/marketing/LandingHeader";
import { Eyebrow, Headline, PrimaryLink, SecondaryLink } from "@/components/marketing/ui";
import sanctuary from "../../../public/landing/sanctuary.webp";

// Seventeen specks of light, spread across the window side of the picture.
const dust = Array.from({ length: 17 }, (_, i) => ({
  left: `${68 + ((i * 17) % 28)}%`,
  top: `${8 + ((i * 23) % 70)}%`,
  animationDelay: `${-i * 0.48}s`,
}));

export function LandingHero() {
  return (
    <header className="relative isolate flex flex-col overflow-hidden bg-cream sm:min-h-[700px]">
      <div className="absolute inset-x-0 bottom-0 top-[40%] -z-30 sm:inset-y-0 sm:left-[12%] lg:left-[24%]">
        <Image
          src={sanctuary}
          alt=""
          fill
          priority
          placeholder="blur"
          sizes="(min-width: 1024px) 76vw, 100vw"
          className="object-cover object-[65%_62%] sm:object-[65%_center]"
        />
      </div>
      {/* Fade the picture into the paper behind the words. */}
      <div
        aria-hidden="true"
        className="absolute inset-0 -z-20 bg-[linear-gradient(180deg,#faf7f0_0%,#faf7f0_42%,rgb(250_247_240/92%)_49%,rgb(250_247_240/25%)_66%,transparent_80%)] sm:bg-[linear-gradient(90deg,#faf7f0_0%,rgb(250_247_240/98%)_26%,rgb(250_247_240/87%)_43%,rgb(250_247_240/25%)_74%,transparent_100%)] lg:bg-[linear-gradient(90deg,#faf7f0_0%,#faf7f0_23%,rgb(250_247_240/98%)_29%,rgb(250_247_240/91%)_37%,rgb(250_247_240/58%)_48%,transparent_69%)]"
      />
      <div
        aria-hidden="true"
        className="absolute inset-0 -z-10 sm:bg-[linear-gradient(180deg,rgb(250_247_240/75%),transparent_19%,transparent_80%,rgb(250_247_240/35%))]"
      />
      <div aria-hidden="true" className="landing-dust pointer-events-none absolute inset-0 -z-10">
        {dust.map((style, index) => (
          <i key={index} style={style} />
        ))}
      </div>

      <LandingHeader />

      <div className="mx-auto flex w-full max-w-[1240px] flex-1 items-start px-5 pb-[300px] pt-10 sm:items-center sm:px-8 sm:pb-24 lg:px-12">
        <div className="max-w-[630px]">
          <Eyebrow>For the life of the local church</Eyebrow>
          <Headline
            as="h1"
            plain="Church life goes"
            emphasis="beyond Sunday."
            className="mb-6 mt-4 text-[54px] tracking-[-0.065em] sm:text-[clamp(48px,6vw,89px)]"
          />
          <p className="max-w-[440px] text-base leading-[1.75] text-[#56574b] sm:text-lg">
            Paste Sunday&apos;s YouTube link. After Sunday brings in the
            transcript, drafts a follow-up your pastors approve, and keeps every
            sermon searchable all week.
          </p>
          <div className="mt-7 flex flex-wrap gap-3">
            <PrimaryLink href="/app/sermons/new">
              Add your first sermon <span aria-hidden="true">→</span>
            </PrimaryLink>
            <SecondaryLink href="#how-it-works">See how it works</SecondaryLink>
          </div>
          <p className="mt-6 text-xs tracking-[0.02em] text-[#6b6457]">
            AI writes drafts. Your pastors approve. Nothing sends on its own.
          </p>
        </div>
      </div>
    </header>
  );
}
