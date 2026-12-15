import { Token } from "./Token";

/** The guild master, an orange cat called Ping, speaking in a bubble. */
export function Ping({ children, compact = false }: { children: React.ReactNode; compact?: boolean }) {
  return (
    <div className="flex items-start gap-3">
      <Token glyph="猫" color="#FB923C" size={compact ? 44 : 56} label="转职所所长 橘猫 Ping" />
      <div className="relative rounded-2xl border-2 border-ink bg-[#fffaf0] px-4 py-3 text-[15px] leading-relaxed shadow-[3px_3px_0_var(--color-ink)]">
        <span
          aria-hidden
          className="absolute -left-[9px] top-4 h-4 w-4 rotate-45 border-b-2 border-l-2 border-ink bg-[#fffaf0]"
        />
        <span className="relative">{children}</span>
      </div>
    </div>
  );
}
