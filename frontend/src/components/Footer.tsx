import Logo from "./Logo";
import Reveal from "./Reveal";
import { ArrowUpRight, GithubIcon } from "./icons";

export default function Footer() {
  return (
    <footer id="about" className="relative overflow-hidden border-t border-line bg-void">
      <div className="mx-auto max-w-[1440px] px-6 pt-24 lg:px-10 lg:pt-28">
        <Reveal>
          <div className="grid gap-12 border-b border-line pb-16 lg:grid-cols-[1.25fr_0.75fr] lg:gap-20">
            <div>
              <p className="eyebrow flex items-center gap-3">
                <span className="h-1.5 w-1.5 rounded-full bg-signal" />
                About
              </p>
              <h2 className="mt-8 max-w-[18ch] text-[clamp(1.9rem,4.2vw,3.5rem)] font-medium leading-[1.06] tracking-[-0.035em]">
                A restoration engine for the parts of history{" "}
                <span className="text-mist">that are disappearing.</span>
              </h2>
              <p className="mt-6 max-w-md text-sm leading-relaxed text-mist">
                Vena is open source and runs entirely on free infrastructure. The reconstruction is honest
                about its own uncertainty — open the studio and see it on your own photograph.
              </p>
              <div className="mt-8 flex flex-col gap-3 sm:flex-row">
                <a href="#studio" className="btn btn-primary btn-lg">
                  Open the studio
                  <ArrowUpRight className="h-4 w-4" />
                </a>
                <a
                  href="https://github.com/Mohith417/Vena"
                  target="_blank"
                  rel="noreferrer"
                  className="btn btn-ghost btn-lg"
                >
                  <GithubIcon className="h-4 w-4" />
                  Source on GitHub
                </a>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-8 self-end sm:gap-12">
              <div>
                <p className="field-label">Engine</p>
                <ul className="mt-4 space-y-3 text-sm text-mist">
                  <li>
                    <a href="#method" className="transition hover:text-ink">
                      Method
                    </a>
                  </li>
                  <li>
                    <a href="#studio" className="transition hover:text-ink">
                      Restore studio
                    </a>
                  </li>
                  <li>
                    <span className="text-dim">API · v0.2</span>
                  </li>
                </ul>
              </div>
              <div>
                <p className="field-label">Project</p>
                <ul className="mt-4 space-y-3 text-sm text-mist">
                  <li>
                    <a
                      href="https://github.com/Mohith417/Vena"
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 transition hover:text-ink"
                    >
                      GitHub
                      <ArrowUpRight className="h-3 w-3" />
                    </a>
                  </li>
                  <li>
                    <a
                      href="https://github.com/Mohith417/Vena#readme"
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 transition hover:text-ink"
                    >
                      Documentation
                      <ArrowUpRight className="h-3 w-3" />
                    </a>
                  </li>
                  <li>
                    <span className="text-dim">MIT</span>
                  </li>
                </ul>
              </div>
            </div>
          </div>
        </Reveal>

        <div className="flex flex-col gap-6 py-9 md:flex-row md:items-center md:justify-between">
          <Logo />
          <div className="flex flex-wrap items-center gap-x-7 gap-y-2 font-mono text-[9px] uppercase tracking-[0.2em] text-dim">
            <span>Built with PyTorch · LaMa · FastAPI</span>
            <span aria-hidden="true" className="hidden h-1 w-1 rounded-full bg-white/20 sm:block" />
            <span>© 2026 Vena</span>
          </div>
        </div>
      </div>

      <div
        aria-hidden="true"
        className="pointer-events-none select-none px-4 pb-3 text-center text-[clamp(3.5rem,18vw,15rem)] font-semibold leading-[0.72] tracking-[-0.055em] text-white/[0.035]"
      >
        VENA
      </div>
    </footer>
  );
}
