import { useEffect, useState } from "react";
import Logo from "./Logo";
import { CloseIcon, MenuIcon, SparkIcon } from "./icons";

const LINKS = [
  { label: "Method", href: "#method" },
  { label: "Studio", href: "#studio" },
  { label: "About", href: "#about" },
];

export default function Nav() {
  const [scrolled, setScrolled] = useState(false);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 24);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  useEffect(() => {
    if (!open) return;
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => {
      document.body.style.overflow = previous;
      window.removeEventListener("keydown", onKey);
    };
  }, [open]);

  return (
    <header
      className={`fixed inset-x-0 top-0 z-50 transition-colors duration-500 ${
        scrolled || open ? "border-b border-line bg-void/80 backdrop-blur-xl" : "border-b border-transparent"
      }`}
    >
      <div className="mx-auto flex h-[76px] max-w-[1440px] items-center justify-between px-6 lg:px-10">
        <Logo />

        <nav className="hidden items-center gap-10 md:flex" aria-label="Primary">
          {LINKS.map((link) => (
            <a
              key={link.href}
              href={link.href}
              className="font-mono text-[11px] uppercase tracking-[0.26em] text-mist transition-colors duration-300 hover:text-ink"
            >
              {link.label}
            </a>
          ))}
        </nav>

        <div className="flex items-center gap-2">
          <a
            href="#studio"
            className="hidden h-9 items-center gap-2 rounded-full border border-white/15 bg-white/[0.04] px-5 font-mono text-[10px] uppercase tracking-[0.2em] text-ink transition hover:border-white/30 hover:bg-white/[0.08] sm:inline-flex"
          >
            <SparkIcon className="h-3.5 w-3.5 text-ice" />
            Restore
          </a>
          <button
            type="button"
            onClick={() => setOpen((value) => !value)}
            aria-label={open ? "Close menu" : "Open menu"}
            aria-expanded={open}
            className="icon-btn md:hidden"
          >
            {open ? <CloseIcon /> : <MenuIcon />}
          </button>
        </div>
      </div>

      {open && (
        <div className="border-t border-line bg-void/95 backdrop-blur-xl md:hidden">
          <nav className="mx-auto flex max-w-[1440px] flex-col px-6 py-6" aria-label="Mobile">
            {LINKS.map((link) => (
              <a
                key={link.href}
                href={link.href}
                onClick={() => setOpen(false)}
                className="flex items-center justify-between border-b border-line py-4 font-mono text-[11px] uppercase tracking-[0.26em] text-mist transition hover:text-ink"
              >
                {link.label}
                <span aria-hidden="true" className="text-dim">
                  ↗
                </span>
              </a>
            ))}
            <a
              href="#studio"
              onClick={() => setOpen(false)}
              className="btn btn-primary mt-6 h-12 w-full"
            >
              Restore a photograph
            </a>
          </nav>
        </div>
      )}
    </header>
  );
}
