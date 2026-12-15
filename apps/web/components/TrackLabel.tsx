/** Track name in ink with a colour swatch: track colours are too light for small text on parchment. */
export function TrackLabel({ name, color, className = "" }: { name: string; color: string; className?: string }) {
  return (
    <span className={`inline-flex items-center gap-2 ${className}`}>
      <span aria-hidden className="inline-block h-3 w-3 shrink-0 rounded-sm border-2 border-ink" style={{ background: color }} />
      {name}
    </span>
  );
}
