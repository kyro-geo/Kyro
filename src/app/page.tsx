"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { ArrowRight, Check, Globe, BarChart3, Wand2, LineChart, X, Menu } from "lucide-react";
import { Logo } from "@/components/Logo";
import { ThemeToggle } from "@/components/ThemeToggle";
import { HeroScene } from "@/components/landing/HeroScene";
import { Button, cn } from "@/components/ui/primitives";
import { TiltCard } from "@/components/ui/TiltCard";
import { Skeleton } from "@/components/ui/Skeleton";
import { usePlans } from "@/hooks/api";
import { PipelineDemo } from "@/components/landing/PipelineDemo";
import { SiteFooter } from "@/components/landing/SiteFooter";
import { CurrencyToggle, PlanCard, type Currency } from "@/components/billing/Pricing";

const steps = [
  { icon: Globe, name: "Crawl", body: "We read your site the way an AI crawler does: structure, entities, schema and gaps." },
  { icon: BarChart3, name: "Score", body: "ChatGPT, Gemini and Perplexity are asked real buyer questions. You get one Combined Visibility Index." },
  { icon: Wand2, name: "Rewrite", body: "Weak pages are rewritten with FAQs, clearer headings and ready-to-paste JSON-LD, with a fact guard." },
  { icon: LineChart, name: "Track", body: "Prompts re-run daily and a weekly email tells you what moved and what to fix next." },
];

const links = [["#how", "How it works"], ["#cvi", "Visibility Index"], ["#pricing", "Pricing"]] as const;
const ease = [0.16, 1, 0.3, 1] as const;

export default function Landing() {
  const plans = usePlans();
  const [currency, setCurrency] = useState<Currency>("usd");
  const [scrolled, setScrolled] = useState(false);
  const [menu, setMenu] = useState(false);
  useEffect(() => {
    const on = () => setScrolled(window.scrollY > 12);
    on();
    window.addEventListener("scroll", on, { passive: true });
    return () => window.removeEventListener("scroll", on);
  }, []);

  return (
    <div className="relative min-h-screen overflow-x-clip">
      <div className="dotgrid pointer-events-none absolute inset-x-0 top-0 h-[900px] [mask-image:linear-gradient(to_bottom,black,transparent)]" />
      <div className="pointer-events-none absolute right-[-10%] top-[-10%] h-[700px] w-[700px] rounded-full bg-[radial-gradient(closest-side,rgb(var(--iris-600)/0.2),transparent)]" />

      {/* nav */}
      <header className="sticky top-0 z-40 px-3 pt-3 sm:px-5">
        <nav className={cn("mx-auto grid h-14 max-w-6xl grid-cols-[1fr_auto_1fr] items-center rounded-2xl border px-3 transition-all duration-500 ease-[cubic-bezier(.16,1,.3,1)] sm:px-4",
          scrolled ? "border-white/[0.08] bg-ink-900/75 shadow-lift md:backdrop-blur-xl" : "border-transparent bg-transparent")}>
          <div><Logo /></div>
          <div className="hidden items-center gap-1 rounded-full border border-white/[0.06] bg-white/[0.02] p-1 text-sm md:flex">
            {links.map(([h, l]) => (
              <a key={h} href={h} className="rounded-full px-4 py-1.5 text-mist-300 transition-colors hover:bg-white/[0.06] hover:text-white">{l}</a>
            ))}
          </div>
          <div className="flex items-center justify-end gap-2">
            <ThemeToggle />
            <Link href="/auth?mode=signin" className="hidden rounded-lg px-3 py-1.5 text-sm font-medium text-mist-300 transition-colors hover:text-white sm:block">Sign in</Link>
            <Link href="/auth" className="hidden sm:block"><Button size="sm">Get started</Button></Link>
            <button onClick={() => setMenu(!menu)} aria-label="Menu" aria-expanded={menu} className="grid h-9 w-9 place-items-center rounded-lg text-mist-300 hover:bg-white/[0.06] md:hidden">
              {menu ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>
          </div>
        </nav>
        <AnimatePresence>
          {menu && (
            <motion.div initial={{ opacity: 0, y: -8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -8 }} transition={{ duration: 0.3, ease }}
              className="mx-auto mt-2 max-w-6xl rounded-2xl border border-white/[0.08] bg-ink-900/95 p-3 md:backdrop-blur-xl md:hidden">
              {links.map(([h, l]) => <a key={h} href={h} onClick={() => setMenu(false)} className="block rounded-lg px-3 py-2.5 text-mist-100 hover:bg-white/[0.05]">{l}</a>)}
              <div className="mt-2 grid grid-cols-2 gap-2 border-t border-white/[0.06] pt-3">
                <Link href="/auth?mode=signin"><Button variant="secondary" className="w-full">Sign in</Button></Link>
                <Link href="/auth"><Button className="w-full">Get started</Button></Link>
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </header>

      {/* hero */}
      <section className="relative mx-auto grid max-w-6xl items-center gap-12 px-4 pb-24 pt-14 sm:px-6 lg:grid-cols-[1.05fr_1fr] lg:pt-20">
        <div>
          <motion.h1
            initial={{ opacity: 0, y: 24 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 1, ease }}
            className="text-balance text-[44px] font-extrabold leading-[1.02] tracking-[-0.035em] text-white sm:text-6xl lg:text-[68px]"
          >
            Get your brand into <em className="font-extrabold not-italic text-iris-300">AI answers.</em>
          </motion.h1>
          <motion.p initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 1, delay: 0.12, ease }} className="mt-6 max-w-[34rem] text-lg leading-relaxed text-mist-300">
            When buyers ask ChatGPT, Gemini or Perplexity for a recommendation, are you named? Kyro measures it, explains why, and rewrites the pages that hold you back.
          </motion.p>
          <motion.div initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 1, delay: 0.24, ease }} className="mt-10 flex flex-wrap items-center gap-3">
            <Link href="/auth"><Button size="lg" icon={<ArrowRight className="h-4 w-4" />} className="flex-row-reverse">Start free</Button></Link>
            <a href="#how"><Button size="lg" variant="ghost">See how it works</Button></a>
          </motion.div>
          <motion.p initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 1, delay: 0.4 }} className="mt-5 text-[13px] text-mist-500">
            Free plan forever. No card needed. Pay in USD or PKR.
          </motion.p>
        </div>
        <HeroScene />
      </section>

      {/* pipeline */}
      <section id="how" className="relative scroll-mt-20 border-y border-white/[0.04] bg-ink-900/60 py-24">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <h2 className="max-w-xl text-balance text-3xl font-bold text-white sm:text-4xl">From invisible to cited in four moves</h2>
          <div className="relative mt-14 grid gap-10 md:grid-cols-4 md:gap-6">
            <div className="absolute left-0 right-0 top-7 hidden h-px bg-gradient-to-r from-transparent via-iris-500/40 to-transparent md:block" />
            {steps.map((s, i) => (
              <motion.div key={s.name} initial={{ opacity: 0, y: 24 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true, margin: "-80px" }} transition={{ duration: 0.8, delay: i * 0.1, ease }} className="group relative">
                <div className="relative mb-5 grid h-14 w-14 place-items-center rounded-2xl border border-white/10 bg-ink-800 text-iris-300 shadow-lift transition-all duration-500 ease-[cubic-bezier(.16,1,.3,1)] group-hover:-translate-y-1 group-hover:rotate-[-6deg] group-hover:border-iris-400/40 group-hover:shadow-glow">
                  <s.icon className="h-6 w-6" strokeWidth={1.75} />
                </div>
                <h3 className="text-lg font-bold text-white">{s.name}</h3>
                <p className="mt-2 text-sm leading-relaxed text-mist-400">{s.body}</p>
              </motion.div>
            ))}
          </div>
          <div className="mt-20 grid items-center gap-12 lg:grid-cols-[0.8fr_1.4fr]">
            <div>
              <h3 className="text-balance font-display text-2xl font-bold text-white sm:text-3xl">Watch one site go from unnamed to cited</h3>
              <p className="mt-4 text-mist-400">A 20-second run of the real pipeline: crawl, ask the engines, rewrite the weak page, then track the lift week over week.</p>
            </div>
            <PipelineDemo />
          </div>
        </div>
      </section>

      {/* sample CVI */}
      <section id="cvi" className="mx-auto grid max-w-6xl scroll-mt-20 items-center gap-14 px-4 py-28 sm:px-6 lg:grid-cols-[1fr_1.2fr]">
        <div>
          <h2 className="text-balance text-3xl font-bold text-white sm:text-4xl">One number for how AI sees you</h2>
          <p className="mt-4 text-mist-300">
            The Combined Visibility Index blends how often each engine actually mentions you with how ready your pages are to be cited. Engines that fail are shown as unavailable, never as zero.
          </p>
          <ul className="mt-7 space-y-3 text-sm text-mist-300">
            {["Measured on live, search-enabled engines", "Five sub-scores that point at the fix", "Side by side with up to five competitors"].map((t) => (
              <li key={t} className="flex items-center gap-3"><Check className="h-4 w-4 text-iris-300" /> {t}</li>
            ))}
          </ul>
        </div>
        <TiltCard max={6}>
          <div className="panel p-7">
            <div className="flex items-center justify-between">
              <div>
                <div className="text-sm text-mist-400">Combined Visibility Index</div>
                <div className="mt-1 flex items-baseline gap-2">
                  <span className="font-display text-6xl font-extrabold text-white">47</span>
                  <span className="text-sm font-semibold text-leaf-400">+12.4%</span>
                </div>
              </div>
              <div className="grid grid-cols-3 gap-2 text-center">
                {[["ChatGPT", 52], ["Gemini", 44], ["Perplexity", 39]].map(([n, v]) => (
                  <div key={n} className="rounded-xl bg-ink-800 px-3 py-2.5">
                    <div className="font-display text-lg font-bold text-white">{v}</div>
                    <div className="text-[10px] text-mist-400">{n}</div>
                  </div>
                ))}
              </div>
            </div>
            <div className="mt-7 space-y-3.5">
              {[["Content quality", 82], ["Semantic relevance", 41], ["Entity clarity", 29], ["FAQ coverage", 64], ["Citation & structured data", 15]].map(([l, v]) => (
                <div key={l as string}>
                  <div className="mb-1 flex justify-between text-xs"><span className="text-mist-300">{l}</span><span className="font-mono text-mist-100">{v}</span></div>
                  <div className="h-1.5 rounded-full bg-white/[0.06]">
                    <motion.div className="h-full rounded-full bg-iris-400" initial={{ width: 0 }} whileInView={{ width: `${v}%` }} viewport={{ once: true }} transition={{ duration: 1.2, ease }} />
                  </div>
                </div>
              ))}
            </div>
          </div>
        </TiltCard>
      </section>

      {/* pricing */}
      <section id="pricing" className="relative scroll-mt-20 overflow-hidden border-t border-white/[0.04] bg-ink-900/60 py-28">
        <div aria-hidden className="pointer-events-none absolute left-1/2 top-0 h-[420px] w-[820px] -translate-x-1/2 rounded-full bg-[radial-gradient(closest-side,rgb(var(--iris-600)/0.12),transparent)]" />
        <div className="relative mx-auto max-w-6xl px-4 sm:px-6">
          <div className="flex flex-col items-center text-center">
            <h2 className="max-w-2xl text-balance text-3xl font-bold text-white sm:text-[44px] sm:leading-[1.08]">Agency results without the agency invoice</h2>
            <p className="mt-4 max-w-xl text-mist-400">A GEO agency retainer starts around $1,500 a month. Kyro measures and rewrites for a fraction of that, in dollars or rupees.</p>
            <div className="mt-8"><CurrencyToggle value={currency} onChange={setCurrency} /></div>
          </div>

          <div className="mt-14 grid gap-5 md:grid-cols-3">
            {plans.error ? (
              <div className="col-span-full rounded-2xl border border-dashed border-white/10 p-8 text-center text-sm text-mist-400">
                Prices didn&apos;t load. <button onClick={() => plans.refetch()} className="font-semibold text-iris-300 hover:underline">Try again</button>
              </div>
            ) : plans.isLoading || !plans.data
              ? Array.from({ length: 3 }).map((_, i) => (
                  <div key={i} className="panel space-y-4 p-7">
                    <Skeleton className="h-4 w-20" /><Skeleton className="h-10 w-28" /><Skeleton className="h-3 w-full" /><Skeleton className="h-3 w-4/5" /><Skeleton className="h-10 w-full" />
                  </div>
                ))
              : plans.data.map((p, i) => (
                  <PlanCard key={p.id} plan={p} currency={currency} index={i} action={
                    <Link href={`/auth?plan=${p.id}`}>
                      <Button variant={p.highlighted ? "primary" : "secondary"} className="w-full">{p.price === 0 ? "Start free" : `Choose ${p.name}`}</Button>
                    </Link>
                  } />
                ))}
          </div>

          <div className="mx-auto mt-8 flex max-w-3xl flex-col items-center justify-between gap-4 rounded-2xl border border-dashed border-white/10 px-6 py-5 text-sm sm:flex-row">
            <div className="flex items-center gap-3">
              <span className="font-display text-2xl font-extrabold text-mist-400 line-through decoration-rose-400/60">$1,500+</span>
              <span className="text-mist-400">Typical GEO agency, per month</span>
            </div>
            <ul className="flex flex-wrap gap-x-5 gap-y-1 text-mist-500">
              {["6-month minimum", "Reports, not rewrites", "Weeks, not minutes"].map((f) => (
                <li key={f} className="flex items-center gap-1.5"><X className="h-3.5 w-3.5 text-rose-400/70" />{f}</li>
              ))}
            </ul>
          </div>
        </div>
      </section>

      {/* closing CTA */}
      <section className="mx-auto max-w-6xl px-4 py-24 sm:px-6">
        <div className="relative overflow-hidden rounded-[28px] border border-iris-400/20 bg-gradient-to-br from-iris-600/25 via-ink-900 to-ink-900 px-8 py-16 text-center sm:px-16">
          <div aria-hidden className="dotgrid pointer-events-none absolute inset-0 opacity-40 [mask-image:radial-gradient(ellipse_at_center,black,transparent_70%)]" />
          <h2 className="relative mx-auto max-w-2xl text-balance text-3xl font-bold text-white sm:text-[44px] sm:leading-[1.08]">The next buyer is asking an AI right now</h2>
          <p className="relative mx-auto mt-4 max-w-lg text-mist-300">Find out whether it names you, and fix it if it doesn&apos;t.</p>
          <Link href="/auth" className="relative mt-9 inline-block"><Button size="lg" icon={<ArrowRight className="h-4 w-4" />} className="flex-row-reverse">Create your free account</Button></Link>
        </div>
      </section>

      <SiteFooter />
    </div>
  );
}
