/** A thin progress line, the way system apps show progress. */
export function ProgressLine({ value, max }: { value: number; max: number }) {
  const pct = Math.max(0, Math.min(100, Math.round((value / Math.max(max, 1)) * 100)));
  return (
    <div
      className="h-[3px] w-full overflow-hidden rounded-full bg-fill"
      role="progressbar"
      aria-label="答题进度"
      aria-valuemin={0}
      aria-valuemax={max}
      aria-valuenow={value}
      aria-valuetext={`已答 ${value} 题，共约 ${max} 题`}
    >
      <div className="h-full rounded-full bg-accent transition-[width] duration-500 ease-out" style={{ width: `${pct}%` }} />
    </div>
  );
}
