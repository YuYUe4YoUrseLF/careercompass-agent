/** Progress shown as an experience bar. */
export function ExpBar({ value, max }: { value: number; max: number }) {
  const pct = Math.max(0, Math.min(100, Math.round((value / Math.max(max, 1)) * 100)));
  return (
    <div className="flex items-center gap-2">
      <span aria-hidden className="pixel text-xs text-ink-soft">
        EXP
      </span>
      <div
        className="h-3 w-28 overflow-hidden rounded-full border-2 border-ink bg-paper-deep sm:w-40"
        role="progressbar"
        aria-label="答题进度"
        aria-valuemin={0}
        aria-valuemax={max}
        aria-valuenow={value}
        aria-valuetext={`已答 ${value} 题，共约 ${max} 题`}
      >
        <div className="h-full bg-gold transition-[width] duration-500" style={{ width: `${pct}%` }} />
      </div>
      <span aria-hidden className="pixel text-xs tabular-nums">
        {value}/{max}
      </span>
    </div>
  );
}
