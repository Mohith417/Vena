import HeroScene from "./HeroScene";
import { ArrowRight, ArrowUpRight } from "./icons";

export default function Hero() {
  return (
    <section id="top" className="relative min-h-[100svh] overflow-hidden">
      <HeroScene />

      {/* Scrim keeps the headline legible over the brightest chrome. */}
      <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(70%_55%_at_50%_46%,rgba(5,6,10,0.55),rgba(5,6,10,0.18)_55%,transparent_78%)]" />
      <div className="pointer-events-none absolute inset-x-0 bottom-0 h-56 bg-gradient-to-b from-transparent to-void" />

      <div className="relative z-10 mx-auto flex min-h-[100svh] max-w-[1440px] flex-col items-center justify-center px-6 pb-28 pt-32 text-center lg:px-10">
        <p className="eyebrow flex flex-wrap items-center justify-center gap-x-3 gap-y-2 text-center">
          <span className="pulse-dot inline-block h-1.5 w-1.5 shrink-0 rounded-full bg-signal" />
          <span>Historical image reconstruction</span>
          <span className="hidden text-dim sm:inline">—</span>
          <span className="hidden text-dim sm:inline">est. 2026</span>
        </p>

        <h1 className="mt-8 max-w-[16ch] text-[clamp(3rem,8.6vw,8.2rem)] font-medium leading-[0.92] tracking-[-0.045em] text-balance">
          <span className="block">We restore what</span>
          <span className="text-metal block">time erased</span>
        </h1>

        <p className="mt-8 max-w-[46ch] text-[15px] leading-relaxed text-mist sm:text-[17px]">
          Vena finds the damage in historical photographs, reconstructs the missing regions and shows you
          exactly how far to trust every restored pixel.
        </p>

        <div className="mt-10 flex w-full flex-col items-center justify-center gap-3 sm:w-auto sm:flex-row">
          <a href="#studio" className="btn btn-primary btn-lg w-full sm:w-auto">
            Restore a photograph
            <ArrowRight className="h-4 w-4" />
          </a>
          <a href="#method" className="btn btn-ghost btn-lg w-full sm:w-auto">
            See the method
            <ArrowUpRight className="h-4 w-4 text-mist" />
          </a>
        </div>

        <div className="mt-14 flex flex-wrap items-center justify-center gap-x-8 gap-y-3 font-mono text-[10px] uppercase tracking-[0.22em] text-dim">
          <span>LaMa reconstruction</span>
          <span className="hidden h-1 w-1 rounded-full bg-white/20 sm:block" />
          <span>Per-pixel confidence</span>
          <span className="hidden h-1 w-1 rounded-full bg-white/20 sm:block" />
          <span>No archive kept</span>
        </div>
      </div>

      <div className="absolute inset-x-0 bottom-8 z-10 flex flex-col items-center gap-3">
        <span className="font-mono text-[9px] uppercase tracking-[0.4em] text-dim">Scroll</span>
        <span className="relative block h-10 w-px overflow-hidden bg-white/10">
          <span className="absolute inset-x-0 top-0 h-4 animate-[scroll-hint_2.4s_ease-in-out_infinite] bg-gradient-to-b from-transparent via-ice to-transparent" />
        </span>
      </div>
    </section>
  );
}
