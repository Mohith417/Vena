import { useCallback, useRef, useState, type KeyboardEvent, type PointerEvent } from "react";

interface BeforeAfterProps {
  before: string;
  after: string;
  beforeLabel?: string;
  afterLabel?: string;
}

/** Pointer + keyboard driven comparison slider. */
export default function BeforeAfter({
  before,
  after,
  beforeLabel = "Before",
  afterLabel = "Restored",
}: BeforeAfterProps) {
  const [position, setPosition] = useState(54);
  const containerRef = useRef<HTMLDivElement | null>(null);
  const dragging = useRef(false);

  const moveTo = useCallback((clientX: number) => {
    const node = containerRef.current;
    if (!node) return;
    const rect = node.getBoundingClientRect();
    if (!rect.width) return;
    const next = ((clientX - rect.left) / rect.width) * 100;
    setPosition(Math.min(100, Math.max(0, next)));
  }, []);

  const onPointerDown = (event: PointerEvent<HTMLDivElement>) => {
    dragging.current = true;
    event.currentTarget.setPointerCapture(event.pointerId);
    moveTo(event.clientX);
  };

  const onPointerMove = (event: PointerEvent<HTMLDivElement>) => {
    if (!dragging.current) return;
    moveTo(event.clientX);
  };

  const endDrag = (event: PointerEvent<HTMLDivElement>) => {
    dragging.current = false;
    if (event.currentTarget.hasPointerCapture(event.pointerId)) {
      event.currentTarget.releasePointerCapture(event.pointerId);
    }
  };

  const onKeyDown = (event: KeyboardEvent<HTMLButtonElement>) => {
    const step = event.shiftKey ? 10 : 2;
    if (event.key === "ArrowLeft") {
      event.preventDefault();
      setPosition((value) => Math.max(0, value - step));
    } else if (event.key === "ArrowRight") {
      event.preventDefault();
      setPosition((value) => Math.min(100, value + step));
    } else if (event.key === "Home") {
      event.preventDefault();
      setPosition(0);
    } else if (event.key === "End") {
      event.preventDefault();
      setPosition(100);
    }
  };

  return (
    <div
      ref={containerRef}
      onPointerDown={onPointerDown}
      onPointerMove={onPointerMove}
      onPointerUp={endDrag}
      onPointerCancel={endDrag}
      className="relative h-full w-full touch-none select-none overflow-hidden bg-[#07080d]"
    >
      <img
        src={before}
        alt="Original damaged photograph"
        draggable={false}
        className="pointer-events-none absolute inset-0 h-full w-full object-contain"
      />

      <div className="absolute inset-0" style={{ clipPath: `inset(0 0 0 ${position}%)` }}>
        <img
          src={after}
          alt="Restored photograph"
          draggable={false}
          className="pointer-events-none absolute inset-0 h-full w-full object-contain"
        />
      </div>

      <span className="pointer-events-none absolute left-4 top-4 rounded-full border border-white/10 bg-void/70 px-3 py-1 font-mono text-[9px] uppercase tracking-[0.24em] text-mist backdrop-blur-sm">
        {beforeLabel}
      </span>
      <span className="pointer-events-none absolute right-4 top-4 rounded-full border border-white/10 bg-void/70 px-3 py-1 font-mono text-[9px] uppercase tracking-[0.24em] text-ice backdrop-blur-sm">
        {afterLabel}
      </span>

      <div
        className="pointer-events-none absolute inset-y-0 z-10 w-px bg-white/70 shadow-[0_0_18px_rgba(200,231,255,0.55)]"
        style={{ left: `${position}%` }}
      />
      <button
        type="button"
        aria-label="Compare original and restored image. Use the arrow keys to move the divider."
        onKeyDown={onKeyDown}
        className="pointer-events-none absolute top-1/2 z-20 flex h-11 w-11 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full border border-white/40 bg-void/60 text-ink shadow-[0_0_30px_rgba(0,0,0,0.6)] backdrop-blur-md"
        style={{ left: `${position}%` }}
      >
        <svg viewBox="0 0 24 24" fill="none" className="h-4 w-4" aria-hidden="true">
          <path d="M9 7 4 12l5 5M15 7l5 5-5 5" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </button>
    </div>
  );
}
