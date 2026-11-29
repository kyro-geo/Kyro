import Link from "next/link";
import { Mail } from "lucide-react";
import { Logo } from "@/components/Logo";

/** Columns follow the SRS/SDS module map (M1–M10). */
const cols = [
  {
    title: "Measure",
    links: [
      ["Web crawler", "/pages"],
      ["Visibility scoring", "/dashboard"],
      ["Query simulator", "/queries"],
      ["Competitor intelligence", "/competitors"],
    ],
  },
  {
    title: "Improve",
    links: [
      ["Content optimizer", "/optimizer"],
      ["Blog article generator", "/blog"],
      ["Programmatic pages", "/pages"],
      ["Off-page planner", "/offpage"],
    ],
  },
  {
    title: "Account",
    links: [
      ["Pricing", "/#pricing"],
      ["Reports & weekly email", "/reports"],
      ["Create account", "/auth"],
      ["Sign in", "/auth?mode=signin"],
    ],
  },
] as const;

const engines = ["ChatGPT", "Gemini", "Perplexity"];

export function SiteFooter() {
  return (
    <footer className="relative border-t border-white/[0.05] bg-ink-950">
      <div aria-hidden className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-iris-400/40 to-transparent" />
      <div className="mx-auto max-w-6xl px-4 pb-10 pt-16 sm:px-6">
        <div className="grid gap-12 lg:grid-cols-[1.3fr_2fr]">
          <div className="max-w-sm">
            <Logo size="lg" />
            <p className="mt-5 text-sm leading-relaxed text-mist-400">
              Generative engine optimization for brands that want to be named when buyers ask AI. Kyro crawls, scores, rewrites and tracks, end to end.
            </p>
            <div className="mt-6 flex flex-wrap items-center gap-2">
              <span className="text-xs text-mist-500">Measured on</span>
              {engines.map((e) => <span key={e} className="rounded-full border border-white/[0.08] px-2.5 py-1 text-xs text-mist-300">{e}</span>)}
            </div>
            <a href="mailto:kyro.geo.official@gmail.com" className="mt-6 inline-flex items-center gap-2 text-sm text-mist-300 transition-colors hover:text-white">
              <Mail className="h-4 w-4 text-iris-300" />kyro.geo.official@gmail.com
            </a>
          </div>

          <div className="grid grid-cols-2 gap-8 sm:grid-cols-3">
            {cols.map((c) => (
              <div key={c.title}>
                <h3 className="text-sm font-semibold text-white">{c.title}</h3>
                <ul className="mt-4 space-y-2.5 text-sm">
                  {c.links.map(([l, h]) => (
                    <li key={l}><Link href={h} className="text-mist-400 transition-colors hover:text-white">{l}</Link></li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        </div>

        <div className="mt-14 flex flex-col gap-4 border-t border-white/[0.05] pt-6 text-xs text-mist-500 sm:flex-row sm:items-center sm:justify-between">
          <p>&copy; 2026 Kyro. A BSSE Final Year Project.</p>
          <span>Payments by Stripe (USD) and Safepay (PKR)</span>
        </div>
      </div>
    </footer>
  );
}
