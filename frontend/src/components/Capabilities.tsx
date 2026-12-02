import Reveal from "./Reveal";
import { ArrowUpRight } from "./icons";

const CAPABILITIES = [
  {
    number: "01",
    title: "Damage detection",
    body: "A hybrid detector maps scratches, stains, holes and faded emulsion before anything is rebuilt.",
  },
  {
    number: "02",
    title: "Neural reconstruction",
    body: "Big-LaMa reconstructs only the missing regions, with an OpenCV fallback when weights cannot load.",
  },
  {
    number: "03",
    title: "Confidence mapping",
    body: "Test-time augmentation measures how much of each fill was inferred rather than actually seen.",
  },
  {
    number: "04",
    title: "Quality scoring",
    body: "A no-reference score for sharpness, contrast, noise and exposure — before and after restoration.",
  },
];

export default function Capabilities() {
  return (
    <section className="border-t border-line bg-void">
      <div className="mx-auto max-w-[1440px] px-6 py-24 lg:px-10 lg:py-32">
        <Reveal>
          <p className="eyebrow flex items-center gap-3">
            <span className="h-1.5 w-1.5 rounded-full bg-signal" />
            Capabilities
          </p>
        </Reveal>

        <Reveal delay={80}>
          <div className="mt-8 flex flex-col justify-between gap-6 md:flex-row md:items-end">
            <h2 className="max-w-[14ch] text-[clamp(2.2rem,5.4vw,4.6rem)] font-medium leading-[1.02] tracking-[-0.04em]">
              Built end to end,
              <br />
              <span className="text-mist">pixel by pixel.</span>
            </h2>
            <p className="max-w-xs text-sm leading-relaxed text-mist md:text-right">
              Four stages, one pass. Nothing is uploaded to a third party and nothing is fine-tuned on your
              photograph.
            </p>
          </div>
        </Reveal>

        <div className="mt-16 border-t border-line">
          {CAPABILITIES.map((item, index) => (
            <Reveal key={item.number} delay={index * 60}>
              <a
                href="#studio"
                className="group relative grid grid-cols-[auto_1fr] items-start gap-x-6 gap-y-3 border-b border-line py-9 transition-colors duration-300 hover:bg-white/[0.015] md:grid-cols-[72px_1.1fr_1fr_32px] md:items-center md:gap-8 md:py-10"
              >
                <span className="pointer-events-none absolute left-0 top-0 h-px w-16 bg-signal/70 transition-all duration-700 ease-out group-hover:w-full" />
                <span className="font-mono text-[11px] tracking-[0.2em] text-signal/80">{item.number}</span>
                <h3 className="text-[clamp(1.4rem,3vw,2.1rem)] font-medium tracking-[-0.03em] text-ink transition-transform duration-500 group-hover:translate-x-1">
                  {item.title}
                </h3>
                <p className="col-span-2 max-w-md text-sm leading-relaxed text-mist md:col-span-1">
                  {item.body}
                </p>
                <span className="hidden justify-self-end text-dim transition group-hover:text-ink md:block">
                  <ArrowUpRight className="h-5 w-5" />
                </span>
              </a>
            </Reveal>
          ))}
        </div>
      </div>
    </section>
  );
}
