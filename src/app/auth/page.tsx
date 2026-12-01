"use client";
import { Suspense, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { motion, AnimatePresence } from "framer-motion";
import { Logo } from "@/components/Logo";
import { ThemeToggle } from "@/components/ThemeToggle";
import { Button, cn } from "@/components/ui/primitives";
import { useAuth } from "@/hooks/useAuth";
import { checkPassword } from "@/lib/password";
import { PasswordInput } from "@/components/auth/PasswordInput";
import { PasswordRules } from "@/components/auth/PasswordRules";

function AuthForm() {
  const params = useSearchParams();
  const router = useRouter();
  const auth = useAuth();
  const initial = params.get("mode");
  const [mode, setMode] = useState<"signup" | "signin" | "reset">(initial === "reset" ? "reset" : initial === "signin" ? "signin" : "signup");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const next = params.get("next")?.startsWith("/") ? params.get("next")! : "/dashboard";

  useEffect(() => {
    if (!auth.loading && auth.session && mode !== "reset") router.replace(next);
  }, [auth.loading, auth.session, next, router, mode]);
  const [f, setF] = useState({ name: "", email: "", website: params.get("url") ?? "", password: "", confirm: "" });
  const pw = checkPassword(f.password, f.email);
  const set = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement>) => setF({ ...f, [k]: e.target.value });

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setNotice("");
    if (mode === "reset") {
      if (pw.error) return setError(pw.error);
      if (f.password !== f.confirm) return setError("Passwords don't match.");
      if (!auth.session) return setError("This reset link has expired. Request a new one from Sign in.");
      setBusy(true);
      const { error } = await auth.updatePassword(f.password);
      setBusy(false);
      if (error) return setError(error.message);
      return router.replace("/dashboard");
    }
    if (mode === "signup") {
      if (pw.error) return setError(pw.error);
      if (f.password !== f.confirm) return setError("Passwords don't match.");
    }
    setBusy(true);
    const res = mode === "signup" ? await auth.signUp(f.email, f.password, { full_name: f.name, website: f.website }) : await auth.signIn(f.email, f.password);
    setBusy(false);
    if (res.error) return setError(res.error.message);
    if (mode === "signup" && !res.data.session) {
      setMode("signin");
      return setNotice("Check your inbox to confirm your email, then sign in.");
    }
    router.replace(next);
  };

  const forgot = async () => {
    setError("");
    setNotice("");
    if (!f.email) return setError("Enter your email address first.");
    const { error } = await auth.resetPassword(f.email);
    if (error) return setError(error.message);
    setNotice("Password reset link sent. Check your inbox.");
  };

  return (
    <div className="w-full max-w-[460px]">
      <div className="mb-8 flex flex-col items-center text-center lg:hidden">
        <Logo size="lg" />
        <p className="mt-3 text-[11px] font-semibold tracking-[0.2em] text-mist-500">ARCHITECTURAL INTELLIGENCE FOR AI SEARCH</p>
      </div>

      <motion.div initial={{ opacity: 0, y: 20, rotateX: 12 }} animate={{ opacity: 1, y: 0, rotateX: 0 }} transition={{ duration: 0.9, ease: [0.16, 1, 0.3, 1] }} style={{ transformPerspective: 1000 }} className="panel p-7 shadow-lift sm:p-9">
        {mode === "reset" ? (
          <div className="mb-7"><h1 className="font-display text-xl font-bold text-white">Set a new password</h1><p className="mt-1.5 text-sm text-mist-400">Choose a strong password you don&apos;t use anywhere else.</p></div>
        ) : (
        <div className="relative mb-7 grid grid-cols-2 border-b border-white/[0.06]" role="tablist">
          {(["signup", "signin"] as const).map((m) => (
            <button key={m} role="tab" aria-selected={mode === m} onClick={() => { setMode(m); setError(""); }} className={cn("relative pb-3 text-sm font-semibold transition-colors", mode === m ? "text-white" : "text-mist-500 hover:text-mist-300")}>
              {m === "signup" ? "Create account" : "Sign in"}
              {mode === m && <motion.span layoutId="tab-line" className="absolute inset-x-6 -bottom-px h-0.5 rounded-full bg-iris-400" />}
            </button>
          ))}
        </div>
        )}

        <form onSubmit={submit} className="space-y-4">
          <AnimatePresence initial={false}>
            {mode === "signup" && (
              <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }} transition={{ duration: 0.35, ease: [0.16, 1, 0.3, 1] }} className="space-y-4 overflow-hidden">
                <div><label className="label" htmlFor="name">Full name</label><input id="name" required className="field" value={f.name} onChange={set("name")} autoComplete="name" /></div>
              </motion.div>
            )}
          </AnimatePresence>
          {mode !== "reset" && <div><label className="label" htmlFor="email">Email address</label><input id="email" type="email" required className="field" value={f.email} onChange={set("email")} autoComplete="email" /></div>}
          {mode === "signup" && <div><label className="label" htmlFor="site">Website URL</label><input id="site" required className="field" placeholder="yourbrand.com" value={f.website} onChange={set("website")} /></div>}
          <div className={cn("grid gap-3", mode !== "signin" && "sm:grid-cols-2")}>
            <div><label className="label" htmlFor="pw">Password</label><PasswordInput id="pw" required maxLength={72} value={f.password} onChange={set("password")} autoComplete={mode === "signin" ? "current-password" : "new-password"} /></div>
            {mode !== "signin" && <div><label className="label" htmlFor="pw2">Confirm</label><PasswordInput id="pw2" required maxLength={72} value={f.confirm} onChange={set("confirm")} autoComplete="new-password" /></div>}
          </div>
          {mode !== "signin" && <PasswordRules password={f.password} confirm={f.confirm} pw={pw} />}
          {mode === "signin" && <button type="button" onClick={forgot} className="-mt-1 text-xs font-semibold text-iris-300 hover:underline">Forgot password?</button>}
          {notice && <p className="text-sm text-emerald-400" role="status">{notice}</p>}
          {error && <p className="text-sm text-rose-400" role="alert">{error}</p>}
          <Button type="submit" size="lg" className="w-full" loading={busy}>{mode === "signup" ? "Create my account" : mode === "reset" ? "Save new password" : "Sign in"}</Button>
          {mode === "signup" && <p className="text-center text-xs text-mist-500">By creating an account you agree to the Terms and Privacy Policy.</p>}
        </form>
      </motion.div>

      {mode !== "reset" && <p className="mt-6 text-center text-sm text-mist-500">
        {mode === "signup" ? "Already have an account? " : "New to Kyro? "}
        <button onClick={() => setMode(mode === "signup" ? "signin" : "signup")} className="font-semibold text-iris-300 hover:text-iris-300 hover:underline">{mode === "signup" ? "Sign in" : "Create an account"}</button>
      </p>}
    </div>
  );
}

const proof = [
  "See how ChatGPT, Gemini and Perplexity describe you",
  "One Combined Visibility Index, five fixable sub-scores",
  "Rewrites with FAQs and JSON-LD, ready to paste",
];

export default function AuthPage() {
  return (
    <main className="relative grid min-h-screen overflow-hidden bg-ink-950 lg:grid-cols-[1.05fr_1fr]">
      {/* brand panel */}
      <aside className="relative hidden overflow-hidden border-r border-white/[0.05] bg-ink-900 p-12 lg:flex lg:flex-col">
        <div aria-hidden className="pointer-events-none absolute -left-40 top-[-20%] h-[640px] w-[640px] rounded-full bg-[radial-gradient(closest-side,rgb(var(--iris-600)/0.25),transparent)]" />
        <div aria-hidden className="dotgrid pointer-events-none absolute inset-0 opacity-60 [mask-image:radial-gradient(ellipse_at_30%_40%,black,transparent_70%)]" />
        <div className="relative"><Logo size="lg" /></div>
        <div className="relative my-auto max-w-md">
          <motion.h2 initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 1, ease: [0.16, 1, 0.3, 1] }}
            className="text-balance font-display text-[44px] font-extrabold leading-[1.04] tracking-[-0.035em] text-white">
            Be the brand <span className="text-iris-300">AI recommends.</span>
          </motion.h2>
          <ul className="mt-10 space-y-4">
            {proof.map((t, i) => (
              <motion.li key={t} initial={{ opacity: 0, x: -12 }} animate={{ opacity: 1, x: 0 }} transition={{ duration: 0.7, delay: 0.25 + i * 0.1, ease: [0.16, 1, 0.3, 1] }} className="flex items-start gap-3 text-mist-300">
                <span className="mt-0.5 grid h-5 w-5 shrink-0 place-items-center rounded-full bg-iris-400/15 text-iris-300"><svg viewBox="0 0 12 12" className="h-3 w-3" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round"><path d="m2.5 6.2 2.3 2.3 4.7-5" /></svg></span>
                {t}
              </motion.li>
            ))}
          </ul>
        </div>
        <p className="relative text-sm text-mist-500">&copy; 2026 Kyro &middot; Architectural intelligence for AI search</p>
      </aside>

      {/* form */}
      <section className="relative grid place-items-center px-4 py-12">
        <ThemeToggle className="absolute right-4 top-4" />
        <div aria-hidden className="pointer-events-none absolute left-1/2 top-[-20%] h-[500px] w-[700px] -translate-x-1/2 rounded-full bg-[radial-gradient(closest-side,rgb(var(--iris-600)/0.12),transparent)] lg:hidden" />
        <Suspense><AuthForm /></Suspense>
      </section>
    </main>
  );
}
