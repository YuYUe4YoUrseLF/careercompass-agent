import { api } from "@/lib/api";

/** A class token: the IP portrait when it exists, otherwise its glyph on a coin tinted with the character's colour.
 *  The glyph is always ink, so pale character colours stay readable (>= 6.6:1 on every tint). */
export function Token({
  glyph,
  color,
  art,
  size = 56,
  label,
}: {
  glyph: string;
  color: string;
  art?: string | null;
  size?: number;
  label: string;
}) {
  const full = api.artUrl(art ?? null);
  // small tokens use the 256px avatar produced next to every full portrait
  const src = full && size <= 128 ? full.replace("/assets/ip/full/", "/assets/ip/avatar/") : full;
  if (src) {
    // eslint-disable-next-line @next/next/no-img-element
    return <img src={src} alt={label} width={size} height={size} className="object-contain" style={{ width: size, height: size }} />;
  }
  return (
    <span
      role="img"
      aria-label={label}
      className="display inline-flex shrink-0 items-center justify-center rounded-full border-2 border-ink text-ink"
      style={{
        width: size,
        height: size,
        background: `color-mix(in srgb, ${color} 22%, #fffaf0)`,
        boxShadow: `inset 0 0 0 ${Math.max(2, Math.round(size / 18))}px ${color}`,
        fontSize: size * 0.5,
        lineHeight: 1,
      }}
    >
      {glyph}
    </span>
  );
}
