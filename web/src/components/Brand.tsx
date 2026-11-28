/**
 * Brand mark: a geometric leaf whose vein is a check mark (food + checked evidence), with a small gold
 * point. Drawn on a 32×32 grid so it stays legible as a 16 px favicon, an app icon and an extension icon.
 * The same geometry is in src/app/icon.svg; the browser extension icons should reuse it.
 */
export function LogoMark({ size = 36, inverted = false, className = "" }: { size?: number; inverted?: boolean; className?: string }) {
  const tile = inverted ? "#a8b9a0" : "#163d2b";
  const leaf = inverted ? "#0f2a1e" : "#f8f5ec";
  const vein = inverted ? "#a8b9a0" : "#163d2b";
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden="true" className={`shrink-0 ${className}`}>
      <rect width="32" height="32" rx="9" fill={tile} />
      <path d="M8 24C8 14.6 13.6 8 24 8c0 10.4-6.6 16-16 16Z" fill={leaf} />
      <path d="M11.6 16.9l3.1 3.1 5.9-7" fill="none" stroke={vein} strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
      <circle cx="24" cy="8" r="1.6" fill="#c6a66b" />
    </svg>
  );
}

export function BrandMark({ compact = false, inverted = false }: { compact?: boolean; inverted?: boolean }) {
  return (
    <span className="flex items-center gap-2.5">
      <LogoMark inverted={inverted} />
      {compact ? null : (
        <span className="leading-tight">
          <span className={`block font-display text-[15px] font-bold tracking-[-0.01em] ${inverted ? "text-white" : "text-ink"}`}>Food Intelligence</span>
          <span className={`block text-[11px] ${inverted ? "text-sage" : "text-muted"}`}>Know your food</span>
        </span>
      )}
    </span>
  );
}
