"use client";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { Check } from "lucide-react";
import type { Plan } from "@/lib/api/types";
import { cn } from "@/components/ui/primitives";

export type Currency = "usd" | "pkr";
const ease = [0.16, 1, 0.3, 1] as const;

export const formatPrice = (p: Plan, c: Currency) =>
  c === "usd" ? `$${p.price}` : p.pricePkr ? `Rs ${p.pricePkr.toLocaleString("en-PK")}` : "Rs 0";

/** Segmented USD / PKR switch with a sliding thumb. */
export function CurrencyToggle({ value, onChange, labels = { usd: "USD · Card", pkr: "PKR · Safepay" } }: { value: Currency; onChange: (c: Currency) => void; labels?: Record<Currency, string> }) {
  return (
    <div role="radiogroup" aria-label="Currency" className="relative inline-flex rounded-full border border-white/[0.08] bg-ink-850/80 p-1 text-sm backdrop-blur">
      {(["usd", "pkr"] as const).map((c) => (
        <button key={c} role="radio" aria-checked={value === c} onClick={() => onChange(c)}
          className={cn("relative z-10 rounded-full px-4 py-1.5 font-semibold transition-colors duration-300 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-iris-300", value === c ? "text-ink-950" : "text-mist-300 hover:text-white")}>
          {value === c && <motion.span layoutId="currency-thumb" transition={{ type: "spring", stiffness: 420, damping: 34 }} className="absolute inset-0 -z-10 rounded-full bg-iris-400 shadow-glow" />}
          {labels[c]}
        </button>
      ))}
    </div>
  );
}

/** Price that rolls vertically when the currency changes. */
export function AnimatedPrice({ plan, currency, className }: { plan: Plan; currency: Currency; className?: string }) {
  const reduce = useReducedMotion();
  const text = formatPrice(plan, currency);
  return (
    <span className={cn("relative inline-flex overflow-hidden align-bottom", className)} aria-live="polite">
      <AnimatePresence mode="popLayout" initial={false}>
        <motion.span key={text} className="tabular inline-block"
          initial={reduce ? { opacity: 0 } : { y: "100%", opacity: 0, filter: "blur(6px)" }}
          animate={{ y: 0, opacity: 1, filter: "blur(0px)" }}
          exit={reduce ? { opacity: 0 } : { y: "-100%", opacity: 0, filter: "blur(6px)" }}
          transition={{ duration: 0.55, ease }}>
          {text}
        </motion.span>
      </AnimatePresence>
    </span>
  );
}

/** One plan card. `action` renders the CTA so landing and account can differ. */
export function PlanCard({ plan, currency, index, current, action }: { plan: Plan; currency: Currency; index: number; current?: boolean; action: React.ReactNode }) {
  const hl = plan.highlighted;
  return (
    <motion.div
      initial={{ opacity: 0, y: 28 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true, margin: "-60px" }}
      transition={{ duration: 0.8, delay: index * 0.09, ease }}
      whileHover={{ y: -6 }}
      className={cn(
        "group relative flex h-full flex-col rounded-[22px] border p-7 transition-[border-color,box-shadow] duration-500",
        hl ? "border-iris-400/40 bg-gradient-to-b from-iris-600/[0.16] via-ink-900 to-ink-900 shadow-[0_30px_60px_-30px_rgb(var(--iris-600)/.6)]" : "border-white/[0.07] bg-ink-900/80 hover:border-white/[0.14] hover:shadow-lift",
        current && "ring-1 ring-iris-400/50",
      )}>
      {hl && <div aria-hidden className="pointer-events-none absolute inset-x-8 -top-px h-px bg-gradient-to-r from-transparent via-iris-300 to-transparent" />}
      <div className="flex items-center justify-between">
        <h3 className="font-display text-lg font-bold text-white">{plan.name}</h3>
        {current ? <span className="rounded-full bg-white/10 px-2.5 py-0.5 text-[11px] font-semibold text-mist-100">Current plan</span>
          : hl && <span className="rounded-full bg-iris-400 px-2.5 py-0.5 text-[11px] font-bold text-ink-950">Most picked</span>}
      </div>
      <div className="mt-5 flex items-baseline gap-1.5">
        <AnimatedPrice plan={plan} currency={currency} className="font-display text-[42px] font-extrabold leading-none tracking-[-0.03em] text-white" />
        <span className="text-sm text-mist-400">/ month</span>
      </div>
      <div className="my-6 h-px bg-white/[0.06]" />
      <ul className="flex-1 space-y-3 text-sm text-mist-300">
        {plan.features.map((f) => (
          <li key={f} className="flex gap-3"><span className="mt-0.5 grid h-4 w-4 shrink-0 place-items-center rounded-full bg-iris-400/15"><Check className="h-2.5 w-2.5 text-iris-300" strokeWidth={3} /></span>{f}</li>
        ))}
      </ul>
      <div className="mt-8">{action}</div>
    </motion.div>
  );
}
