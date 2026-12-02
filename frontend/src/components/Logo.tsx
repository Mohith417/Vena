export default function Logo({ withWordmark = true }: { withWordmark?: boolean }) {
  return (
    <a href="#top" aria-label="Vena — back to top" className="group inline-flex items-center gap-3">
      <img
        src="/brand/vena-mark.png"
        alt=""
        width={40}
        height={40}
        draggable={false}
        className="h-9 w-9 mix-blend-screen transition-transform duration-500 ease-out group-hover:scale-105"
      />
      {withWordmark && (
        <span className="text-[15px] font-semibold uppercase leading-none tracking-[0.44em] text-ink">
          Vena
        </span>
      )}
    </a>
  );
}
