import Link from "next/link";
import { useId } from "react";

/**
 * Kyro mark. A K whose stem is the brand, whose lower leg is the answer path,
 * and whose upper arm resolves into a four-point spark: the moment an AI cites you.
 */
export function LogoMark({ className = "h-7 w-7" }: { className?: string }) {
  const id = useId().replace(/:/g, "");
  return (
    <svg viewBox="0 0 40 40" className={className} aria-hidden="true">
      <defs>
        <linearGradient id={`${id}b`} x1="4" y1="2" x2="36" y2="38" gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor="#c3c6ff" />
          <stop offset=".55" stopColor="#8286f7" />
          <stop offset="1" stopColor="#4d4fc4" />
        </linearGradient>
        <radialGradient id={`${id}h`} cx="12" cy="6" r="22" gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor="#fff" stopOpacity=".45" />
          <stop offset="1" stopColor="#fff" stopOpacity="0" />
        </radialGradient>
      </defs>
      <rect width="40" height="40" rx="11" fill={`url(#${id}b)`} />
      <rect width="40" height="40" rx="11" fill={`url(#${id}h)`} />
      <rect x=".5" y=".5" width="39" height="39" rx="10.5" fill="none" stroke="#fff" strokeOpacity=".18" />
      {/* stem */}
      <path d="M13 10.5v19" stroke="#0b0d14" strokeWidth="4.2" strokeLinecap="round" />
      {/* lower leg */}
      <path d="M17.4 20.4 26 29.5" stroke="#0b0d14" strokeWidth="4.2" strokeLinecap="round" />
      {/* upper arm into spark */}
      <path d="M17.4 20.4 23.2 14.3" stroke="#0b0d14" strokeWidth="4.2" strokeLinecap="round" />
      <path d="M27.2 6.6c.5 2.6 1.6 3.7 4.2 4.2-2.6.5-3.7 1.6-4.2 4.2-.5-2.6-1.6-3.7-4.2-4.2 2.6-.5 3.7-1.6 4.2-4.2Z" fill="#0b0d14" />
    </svg>
  );
}

export function Logo({ href = "/", size = "md" }: { href?: string; size?: "md" | "lg" }) {
  return (
    <Link href={href} className="group inline-flex items-center gap-2.5 rounded-lg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-iris-400/60" aria-label="Kyro home">
      <span className="drop-shadow-[0_6px_14px_rgba(99,102,232,.45)] transition-transform duration-500 ease-[cubic-bezier(.16,1,.3,1)] group-hover:-rotate-6 group-hover:scale-105">
        <LogoMark className={size === "lg" ? "h-9 w-9" : "h-7 w-7"} />
      </span>
      <span className={`font-display font-extrabold tracking-[-0.04em] text-white ${size === "lg" ? "text-2xl" : "text-xl"}`}>
        kyro<span className="text-iris-300">.</span>
      </span>
    </Link>
  );
}
