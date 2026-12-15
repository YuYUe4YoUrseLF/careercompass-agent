import { api } from "@/lib/api";

/** A class token: the IP portrait when it exists, otherwise its glyph on a tinted coin. */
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
  const src = api.artUrl(art ?? null);
  if (src) {
    // eslint-disable-next-line @next/next/no-img-element
    return <img src={src} alt={label} width={size} height={size} className="object-contain" style={{ width: size, height: size }} />;
  }
  return (
    <span
      role="img"
      aria-label={label}
      className="display inline-flex shrink-0 items-center justify-center rounded-full border-2"
      style={{
        width: size,
        height: size,
        borderColor: color,
        background: `${color}22`,
        color,
        fontSize: size * 0.5,
        lineHeight: 1,
      }}
    >
      {glyph}
    </span>
  );
}
