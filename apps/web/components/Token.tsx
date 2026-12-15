import { api } from "@/lib/api";

/** A direction's character: the portrait when it exists, otherwise its glyph on a softly tinted disc.
 *  The glyph is always near-black, so every character colour stays readable. */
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
      className="inline-flex shrink-0 items-center justify-center rounded-full font-semibold text-ink"
      style={{
        width: size,
        height: size,
        background: `color-mix(in srgb, ${color} 16%, #f5f5f7)`,
        fontSize: size * 0.42,
        lineHeight: 1,
      }}
    >
      {glyph}
    </span>
  );
}
