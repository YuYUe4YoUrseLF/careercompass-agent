/** Track name with a small colour dot: track colours are accents, never text colours. */
export function TrackLabel({ name, color, className = "" }: { name: string; color: string; className?: string }) {
  return (
    <span className={`inline-flex items-center gap-2 ${className}`}>
      <span aria-hidden className="inline-block h-2 w-2 shrink-0 rounded-full" style={{ background: color }} />
      {name}
    </span>
  );
}
