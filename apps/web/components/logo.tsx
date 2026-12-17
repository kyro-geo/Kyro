export function Logo({ size = 32 }: { size?: number }) {
  return (
    <svg viewBox="0 0 40 40" width={size} height={size} aria-hidden="true">
      <rect
        x="2"
        y="2"
        width="36"
        height="36"
        rx="10"
        fill="none"
        stroke="var(--color-accent)"
        strokeWidth="2.4"
      />
      <g fill="none" stroke="currentColor" strokeWidth="3.4" strokeLinecap="round">
        <line x1="14" y1="10" x2="14" y2="30" />
        <line x1="14" y1="20.5" x2="25.5" y2="10" />
        <line x1="17.8" y1="18.4" x2="26" y2="30" />
      </g>
    </svg>
  );
}
