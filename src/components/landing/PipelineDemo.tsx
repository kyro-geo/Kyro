"use client";
import { useEffect, useRef, useState } from "react";
import { AnimatePresence, motion, useInView, useReducedMotion } from "framer-motion";
import { BarChart3, Check, Globe, LineChart, Mail, Pause, Play, RotateCcw, Wand2, X } from "lucide-react";
import { cn } from "@/components/ui/primitives";

const ease = [0.16, 1, 0.3, 1] as const;
const SCENE_MS = 5200;

const scenes = [
  { id: "crawl", icon: Globe, label: "Crawl", caption: "Kyro reads every page the way an AI crawler does." },
  { id: "score", icon: BarChart3, label: "Score", caption: "Real buyer questions go to ChatGPT, Gemini and Perplexity." },
  { id: "rewrite", icon: Wand2, label: "Rewrite", caption: "Weak pages get clearer answers, FAQs and JSON-LD." },
  { id: "track", icon: LineChart, label: "Track", caption: "Daily re-runs show the climb. A weekly email says what's next." },
] as const;

/* ---------- scenes ---------- */
const pages = ["/", "/pricing", "/features/crm", "/blog/best-crm-2026", "/about", "/integrations"];
function Crawl() {
  return (
    <div className="grid h-full gap-5 sm:grid-cols-[1.2fr_1fr]">
      <div>
        <div className="flex items-center gap-2 rounded-xl border border-white/[0.08] bg-ink-950/70 px-3 py-2.5 font-mono text-[13px]">
          <Globe className="h-4 w-4 text-iris-300" />
          <motion.span initial={{ width: 0 }} animate={{ width: "auto" }} transition={{ duration: 0.9, ease: "linear" }} className="overflow-hidden whitespace-nowrap text-mist-100">https://northwind-crm.com</motion.span>
          <motion.span animate={{ opacity: [1, 0] }} transition={{ repeat: Infinity, duration: 0.8 }} className="h-4 w-px bg-iris-300" />
        </div>
        <ul className="mt-4 space-y-1.5">
          {pages.map((p, i) => (
            <motion.li key={p} initial={{ opacity: 0, x: -10 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 1 + i * 0.45, duration: 0.5, ease }}
              className="flex items-center justify-between rounded-lg bg-white/[0.03] px-3 py-2 text-[13px]">
              <span className="font-mono text-mist-300">{p}</span>
              <motion.span initial={{ scale: 0 }} animate={{ scale: 1 }} transition={{ delay: 1.3 + i * 0.45, type: "spring", stiffness: 500, damping: 22 }}
                className={cn("grid h-5 w-5 place-items-center rounded-full", i === 3 ? "bg-ember-500/20 text-ember-400" : "bg-leaf-500/15 text-leaf-400")}>
                {i === 3 ? <span className="text-[10px] font-bold">!</span> : <Check className="h-3 w-3" strokeWidth={3} />}
              </motion.span>
            </motion.li>
          ))}
        </ul>
      </div>
      <div className="hidden flex-col justify-center gap-3 sm:flex">
        {[["Pages crawled", "48"], ["Missing schema", "31"], ["Entities found", "12"]].map(([l, v], i) => (
          <motion.div key={l} initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 1.6 + i * 0.5, duration: 0.6, ease }} className="rounded-xl border border-white/[0.06] bg-ink-850 p-4">
            <div className="text-xs text-mist-400">{l}</div>
            <div className="mt-1 font-display text-2xl font-extrabold text-white tabular">{v}</div>
          </motion.div>
        ))}
      </div>
    </div>
  );
}

function Count({ to, delay = 0 }: { to: number; delay?: number }) {
  const [n, setN] = useState(0);
  useEffect(() => {
    let raf = 0;
    const t0 = performance.now() + delay * 1000;
    const tick = (t: number) => {
      const p = Math.min(1, Math.max(0, (t - t0) / 1400));
      setN(Math.round(to * (1 - Math.pow(1 - p, 3))));
      if (p < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [to, delay]);
  return <>{n}</>;
}

const answers = [
  { engine: "ChatGPT", hit: true, text: "…teams often pick HubSpot, Northwind CRM or Pipedrive." },
  { engine: "Gemini", hit: false, text: "…popular options include HubSpot, Zoho and Pipedrive." },
  { engine: "Perplexity", hit: true, text: "…Northwind CRM is cited for its simple onboarding [2]." },
];
function Score() {
  return (
    <div className="grid h-full gap-5 sm:grid-cols-[1.4fr_1fr]">
      <div className="space-y-2.5">
        <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.5, ease }} className="ml-auto w-fit max-w-[85%] rounded-2xl rounded-br-md bg-iris-500/90 px-4 py-2.5 text-[13px] font-medium text-ink-950">
          What&apos;s the best CRM for a small sales team?
        </motion.div>
        {answers.map((a, i) => (
          <motion.div key={a.engine} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.8 + i * 0.7, duration: 0.55, ease }}
            className="rounded-2xl rounded-bl-md border border-white/[0.06] bg-ink-850 px-4 py-2.5 text-[13px]">
            <div className="mb-1 flex items-center justify-between">
              <span className="font-semibold text-white">{a.engine}</span>
              <span className={cn("flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-bold", a.hit ? "bg-leaf-500/15 text-leaf-400" : "bg-rose-500/15 text-rose-400")}>
                {a.hit ? <Check className="h-3 w-3" /> : <X className="h-3 w-3" />}{a.hit ? "Mentioned" : "Not named"}
              </span>
            </div>
            <span className="text-mist-300">{a.text}</span>
          </motion.div>
        ))}
      </div>
      <motion.div initial={{ opacity: 0, scale: 0.94 }} animate={{ opacity: 1, scale: 1 }} transition={{ delay: 2.6, duration: 0.7, ease }} className="hidden flex-col items-center justify-center rounded-2xl border border-iris-400/25 bg-gradient-to-b from-iris-600/15 to-transparent p-5 sm:flex">
        <svg viewBox="0 0 120 120" className="h-28 w-28 -rotate-90">
          <circle cx="60" cy="60" r="50" fill="none" stroke="rgb(var(--fg) / .06)" strokeWidth="10" />
          <motion.circle cx="60" cy="60" r="50" fill="none" stroke="rgb(var(--iris-400))" strokeWidth="10" strokeLinecap="round" pathLength={1} strokeDasharray="1 1"
            initial={{ strokeDashoffset: 1 }} animate={{ strokeDashoffset: 0.53 }} transition={{ delay: 2.8, duration: 1.4, ease }} />
        </svg>
        <div className="-mt-[78px] mb-10 font-display text-3xl font-extrabold text-white tabular"><Count to={47} delay={2.8} /></div>
        <div className="text-xs font-semibold text-mist-300">Combined Visibility Index</div>
      </motion.div>
    </div>
  );
}

function Rewrite() {
  return (
    <div className="grid h-full gap-4 sm:grid-cols-2">
      <div className="rounded-2xl border border-white/[0.06] bg-ink-850 p-4 text-[13px] leading-relaxed">
        <div className="mb-2 text-xs font-semibold text-mist-500">Before</div>
        <p className="text-mist-300">
          We offer <motion.span initial={{ backgroundColor: "rgba(232,90,110,0)" }} animate={{ backgroundColor: "rgba(232,90,110,.22)" }} transition={{ delay: 0.6 }} className="rounded px-0.5 line-through decoration-rose-400/70">innovative synergy-driven solutions</motion.span> for businesses of all kinds.
        </p>
        <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.9 }} className="mt-3 flex items-center gap-1.5 text-xs text-rose-400"><X className="h-3.5 w-3.5" />No entity, no answer, no schema</motion.div>
      </div>
      <motion.div initial={{ opacity: 0, x: 16 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 1.2, duration: 0.7, ease }} className="rounded-2xl border border-leaf-500/25 bg-leaf-500/[0.05] p-4 text-[13px] leading-relaxed">
        <div className="mb-2 text-xs font-semibold text-leaf-400">After</div>
        <p className="text-mist-100"><span className="rounded bg-leaf-500/20 px-0.5">Northwind CRM is a sales CRM for teams of 2–50</span>, with pipeline tracking, email sync and setup in under a day.</p>
        <div className="mt-3 rounded-lg bg-white/[0.04] p-2.5"><div className="text-xs font-semibold text-white">Q: Is Northwind good for small teams?</div><div className="mt-0.5 text-xs text-mist-400">Yes. Plans start at five seats…</div></div>
      </motion.div>
      <motion.pre initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 2.4, duration: 0.6, ease }} className="overflow-hidden rounded-xl border border-white/[0.06] bg-ink-950/80 p-3 font-mono text-[11px] leading-relaxed text-mist-400 sm:col-span-2">
        <span className="text-iris-300">{"{"}</span> &quot;@type&quot;: <span className="text-leaf-400">&quot;SoftwareApplication&quot;</span>, &quot;name&quot;: <span className="text-leaf-400">&quot;Northwind CRM&quot;</span>, &quot;applicationCategory&quot;: <span className="text-leaf-400">&quot;BusinessApplication&quot;</span> <span className="text-iris-300">{"}"}</span>
      </motion.pre>
    </div>
  );
}

const trend = [47, 49, 48, 54, 58, 57, 63, 67, 71];
function Track() {
  const w = 300, h = 120;
  const pts = trend.map((v, i) => `${(i / (trend.length - 1)) * w},${h - ((v - 40) / 35) * h}`).join(" ");
  return (
    <div className="relative grid h-full gap-4 sm:grid-cols-[1.5fr_1fr]">
      <div className="rounded-2xl border border-white/[0.06] bg-ink-850 p-4">
        <div className="flex items-baseline justify-between">
          <span className="text-xs text-mist-400">CVI, last 8 weeks</span>
          <span className="font-display text-2xl font-extrabold text-white tabular"><Count to={71} delay={0.4} /></span>
        </div>
        <svg viewBox={`0 -6 ${w} ${h + 12}`} className="mt-3 h-36 w-full overflow-visible">
          <defs><linearGradient id="trk" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="rgb(var(--iris-500))" stopOpacity=".35" /><stop offset="1" stopColor="rgb(var(--iris-500))" stopOpacity="0" /></linearGradient></defs>
          <motion.polygon points={`0,${h} ${pts} ${w},${h}`} fill="url(#trk)" initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 1.4, duration: 0.8 }} />
          <motion.polyline points={pts} fill="none" stroke="rgb(var(--iris-400))" strokeWidth="2.5" strokeLinejoin="round" strokeLinecap="round" pathLength={1} strokeDasharray="1 1" initial={{ strokeDashoffset: 1 }} animate={{ strokeDashoffset: 0 }} transition={{ delay: 0.3, duration: 1.8, ease }} />
        </svg>
      </div>
      <motion.div initial={{ opacity: 0, y: 18, scale: 0.96 }} animate={{ opacity: 1, y: 0, scale: 1 }} transition={{ delay: 2.2, duration: 0.7, ease }} className="self-center rounded-2xl border border-white/[0.08] bg-ink-800 p-4 shadow-lift">
        <div className="flex items-center gap-2 text-xs text-mist-400"><Mail className="h-3.5 w-3.5 text-iris-300" />Weekly report · Monday</div>
        <div className="mt-2 font-semibold text-white">You&apos;re up 24 points</div>
        <ul className="mt-2 space-y-1 text-xs text-mist-300">
          <li className="flex gap-1.5"><Check className="h-3.5 w-3.5 text-leaf-400" />Now named by Gemini</li>
          <li className="flex gap-1.5"><Check className="h-3.5 w-3.5 text-leaf-400" />/pricing cited twice</li>
          <li className="flex gap-1.5 text-ember-400"><span className="w-3.5 text-center">→</span>Next: add FAQ to /integrations</li>
        </ul>
      </motion.div>
    </div>
  );
}

const views = { crawl: Crawl, score: Score, rewrite: Rewrite, track: Track };

/** Auto-playing, looping "product film" of the Kyro pipeline. Pauses offscreen and with reduced motion. */
export function PipelineDemo() {
  const ref = useRef<HTMLDivElement>(null);
  const inView = useInView(ref, { margin: "-120px" });
  const reduce = useReducedMotion();
  const [i, setI] = useState(0);
  const [playing, setPlaying] = useState(true);
  const [run, setRun] = useState(0); // remount key so scenes replay
  const active = playing && inView && !reduce;

  useEffect(() => {
    if (!active) return;
    const t = setTimeout(() => { setI((x) => (x + 1) % scenes.length); setRun((r) => r + 1); }, SCENE_MS);
    return () => clearTimeout(t);
  }, [active, i, run]);

  const go = (n: number) => { setI(n); setRun((r) => r + 1); };
  const Scene = views[scenes[i].id];

  return (
    <div ref={ref} className="relative">
      <div aria-hidden className="pointer-events-none absolute -inset-x-10 -inset-y-8 rounded-[40px] bg-iris-600/[0.12] blur-[80px]" />
      <div className="relative overflow-hidden rounded-[24px] border border-white/[0.08] bg-ink-900/90 shadow-[0_40px_80px_-40px_rgba(5,7,15,.9)] backdrop-blur">
        {/* window chrome */}
        <div className="flex items-center gap-3 border-b border-white/[0.06] px-4 py-3">
          <div className="flex gap-1.5"><span className="h-2.5 w-2.5 rounded-full bg-white/10" /><span className="h-2.5 w-2.5 rounded-full bg-white/10" /><span className="h-2.5 w-2.5 rounded-full bg-white/10" /></div>
          <div className="mx-auto rounded-md bg-white/[0.04] px-3 py-1 font-mono text-[11px] text-mist-500">app.kyro.ai/{scenes[i].id}</div>
          <button onClick={() => setPlaying(!playing)} aria-label={playing ? "Pause demo" : "Play demo"} className="grid h-7 w-7 place-items-center rounded-md text-mist-400 transition-colors hover:bg-white/[0.06] hover:text-white">
            {playing ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
          </button>
        </div>

        {/* stage */}
        <div className="relative h-[400px] p-5 sm:h-[340px] sm:p-7">
          <AnimatePresence mode="wait">
            <motion.div key={`${i}-${run}`} className="h-full"
              initial={{ opacity: 0, y: 14, filter: "blur(6px)" }} animate={{ opacity: 1, y: 0, filter: "blur(0px)" }} exit={{ opacity: 0, y: -10, filter: "blur(6px)" }}
              transition={{ duration: 0.5, ease }}>
              <Scene />
            </motion.div>
          </AnimatePresence>
        </div>

        {/* caption + timeline */}
        <div className="border-t border-white/[0.06] px-4 pb-4 pt-3 sm:px-6">
          <AnimatePresence mode="wait">
            <motion.p key={i} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -6 }} transition={{ duration: 0.35, ease }} className="mb-3 text-sm text-mist-300">
              {scenes[i].caption}
            </motion.p>
          </AnimatePresence>
          <div className="grid grid-cols-4 gap-2">
            {scenes.map((s, n) => (
              <button key={s.id} onClick={() => go(n)} className="group text-left focus-visible:outline-none" aria-current={n === i ? "step" : undefined}>
                <div className="h-1 overflow-hidden rounded-full bg-white/[0.07]">
                  {n < i && <div className="h-full w-full bg-iris-400/60" />}
                  {n === i && <motion.div key={run} className="h-full bg-iris-400" initial={{ width: reduce ? "100%" : 0 }} animate={{ width: active ? "100%" : undefined }} transition={{ duration: SCENE_MS / 1000, ease: "linear" }} />}
                </div>
                <div className={cn("mt-2 flex items-center gap-1.5 text-xs font-semibold transition-colors", n === i ? "text-white" : "text-mist-500 group-hover:text-mist-300")}>
                  <s.icon className="h-3.5 w-3.5" />{s.label}
                </div>
              </button>
            ))}
          </div>
        </div>
      </div>
      {!playing && (
        <button onClick={() => { go(0); setPlaying(true); }} className="mt-3 flex items-center gap-1.5 text-xs text-mist-500 hover:text-mist-300"><RotateCcw className="h-3 w-3" />Replay from start</button>
      )}
    </div>
  );
}
