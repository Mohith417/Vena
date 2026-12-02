import Reveal from "./Reveal";

const STACK = ["PyTorch", "Big-LaMa", "U-Net", "FastAPI", "OpenCV", "React", "Hugging Face"];

export default function Manifesto() {
  return (
    <section id="method" className="relative overflow-hidden border-t border-line bg-void">
      <div className="mx-auto max-w-[1440px] px-6 pb-24 pt-24 lg:px-10 lg:pb-28 lg:pt-32">
        <Reveal>
          <p className="eyebrow flex items-center gap-3">
            <span className="h-1.5 w-1.5 rounded-full bg-signal" />
            Manifesto
          </p>
        </Reveal>

        <Reveal delay={80}>
          <h2 className="mt-10 max-w-[20ch] text-[clamp(1.9rem,4.6vw,4.1rem)] font-medium leading-[1.08] tracking-[-0.035em]">
            We work on the <span className="text-signal">damage</span>, not around it — measuring every
            scratch and missing corner, then rebuilding only what the photograph{" "}
            <span className="text-mist">can no longer prove.</span>
          </h2>
        </Reveal>

        <Reveal delay={160}>
          <div className="mt-14 grid gap-8 border-t border-line pt-8 text-sm leading-relaxed text-mist md:grid-cols-3">
            <p>
              Restoration is not a filter. Each image is analysed before a single pixel is replaced, so the
              reconstruction answers to the damage that is actually there.
            </p>
            <p>
              The engine never claims certainty it does not have. Every fill carries a confidence value, and
              you can see the map behind it.
            </p>
            <p>
              Built entirely on open models and free infrastructure. No paid APIs, no permanent archive, no
              uploads left behind after fifteen minutes.
            </p>
          </div>
        </Reveal>
      </div>

      <div className="border-t border-line py-10">
        <Reveal>
          <p className="mb-8 text-center font-mono text-[9px] uppercase tracking-[0.36em] text-dim">
            Running on a fully open stack
          </p>
        </Reveal>
        <div className="marquee relative overflow-hidden [mask-image:linear-gradient(to_right,transparent,black_12%,black_88%,transparent)]">
          <div className="marquee-track flex w-max items-center gap-14 pr-14">
            {[0, 1].map((copy) => (
              <div key={copy} className="flex shrink-0 items-center gap-14" aria-hidden={copy === 1}>
                {STACK.map((name) => (
                  <span
                    key={`${copy}-${name}`}
                    className="whitespace-nowrap text-[clamp(1.1rem,2.4vw,1.7rem)] font-medium uppercase tracking-[0.14em] text-white/30 transition-colors hover:text-white/60"
                  >
                    {name}
                  </span>
                ))}
              </div>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
