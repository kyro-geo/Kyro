"use client";
import { useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { AnimatePresence, motion } from "framer-motion";
import { useQuery } from "@tanstack/react-query";
import { AlertTriangle, KeyRound, LogOut, Pencil, Receipt, Trash2, UserRound } from "lucide-react";
import { request } from "@/lib/api/client";
import { getSupabase } from "@/lib/supabase";
import { checkPassword } from "@/lib/password";
import { useAccount, useCheckout, usePlans } from "@/hooks/api";
import { useAuth } from "@/hooks/useAuth";
import { Badge, Button, Card, ErrorState, PageHeader, cn } from "@/components/ui/primitives";
import { SkeletonCard } from "@/components/ui/Skeleton";
import { useToast } from "@/components/ui/Toast";
import { PasswordInput } from "@/components/auth/PasswordInput";
import { PasswordRules } from "@/components/auth/PasswordRules";
import { CurrencyToggle, PlanCard, type Currency } from "@/components/billing/Pricing";

const ease = [0.16, 1, 0.3, 1] as const;

function SectionTitle({ icon: Icon, title, body }: { icon: typeof UserRound; title: string; body: string }) {
  return (
    <div className="mb-5 flex items-start gap-3">
      <span className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-iris-400/10 text-iris-300"><Icon className="h-4 w-4" /></span>
      <div><h2 className="font-display text-base font-bold text-white">{title}</h2><p className="text-sm text-mist-400">{body}</p></div>
    </div>
  );
}

/* ---------- profile ---------- */
function Profile({ name, email, onSaved }: { name: string; email: string; onSaved: () => void }) {
  const toast = useToast();
  const [editing, setEditing] = useState(false);
  const [value, setValue] = useState(name);
  const [busy, setBusy] = useState(false);
  useEffect(() => setValue(name), [name]);
  const save = async () => {
    const v = value.trim();
    if (v.length < 2) return toast("Name must be at least 2 characters.");
    setBusy(true);
    const { error } = await getSupabase().auth.updateUser({ data: { full_name: v } });
    setBusy(false);
    if (error) return toast(error.message);
    toast("Name updated.");
    setEditing(false);
    onSaved();
  };
  return (
    <div className="flex items-center gap-4">
      <div className="grid h-14 w-14 shrink-0 place-items-center rounded-2xl bg-gradient-to-br from-iris-300 to-iris-600 font-display text-xl font-extrabold text-ink-950 shadow-glow">{(name[0] ?? "?").toUpperCase()}</div>
      <div className="min-w-0 flex-1">
        {editing ? (
          <form onSubmit={(e) => { e.preventDefault(); save(); }} className="flex gap-2">
            <input autoFocus aria-label="Full name" className="field h-9 flex-1" value={value} maxLength={60} onChange={(e) => setValue(e.target.value)} />
            <Button size="sm" type="submit" loading={busy}>Save</Button>
            <Button size="sm" variant="ghost" type="button" onClick={() => { setEditing(false); setValue(name); }}>Cancel</Button>
          </form>
        ) : (
          <div className="flex items-center gap-2">
            <span className="truncate font-semibold text-white">{name}</span>
            <button onClick={() => setEditing(true)} aria-label="Edit name" className="rounded-md p-1 text-mist-500 transition-colors hover:bg-white/[0.06] hover:text-white"><Pencil className="h-3.5 w-3.5" /></button>
          </div>
        )}
        <div className="truncate text-sm text-mist-400">{email}</div>
      </div>
    </div>
  );
}

/* ---------- change password ---------- */
function ChangePassword({ email }: { email: string }) {
  const toast = useToast();
  const auth = useAuth();
  const [f, setF] = useState({ current: "", password: "", confirm: "" });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const pw = checkPassword(f.password, email);
  const set = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement>) => setF({ ...f, [k]: e.target.value });
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    if (!f.current) return setError("Enter your current password.");
    if (pw.error) return setError(pw.error);
    if (f.password !== f.confirm) return setError("New passwords don't match.");
    if (f.password === f.current) return setError("Choose a password different from your current one.");
    setBusy(true);
    // Re-authenticate so a borrowed, already-open session can't change the password.
    const check = await auth.signIn(email, f.current);
    if (check.error) { setBusy(false); return setError("Current password is incorrect."); }
    const { error } = await auth.updatePassword(f.password);
    setBusy(false);
    if (error) return setError(error.message);
    setF({ current: "", password: "", confirm: "" });
    toast("Password changed.");
  };
  return (
    <Card>
      <SectionTitle icon={KeyRound} title="Password" body="Confirm your current password to set a new one." />
      <form onSubmit={submit} className="space-y-4" noValidate>
        <div><label className="label" htmlFor="cur">Current password</label><PasswordInput id="cur" value={f.current} onChange={set("current")} autoComplete="current-password" maxLength={72} /></div>
        <div className="grid gap-3 sm:grid-cols-2">
          <div><label className="label" htmlFor="npw">New password</label><PasswordInput id="npw" value={f.password} onChange={set("password")} autoComplete="new-password" maxLength={72} /></div>
          <div><label className="label" htmlFor="npw2">Confirm new</label><PasswordInput id="npw2" value={f.confirm} onChange={set("confirm")} autoComplete="new-password" maxLength={72} /></div>
        </div>
        {f.password && <PasswordRules password={f.password} confirm={f.confirm} pw={pw} />}
        {error && <p className="text-sm text-rose-400" role="alert">{error}</p>}
        <div className="flex justify-end"><Button type="submit" loading={busy}>Update password</Button></div>
      </form>
    </Card>
  );
}

/* ---------- billing history ---------- */
type PaymentRow = { id: string; provider: string; plan: string; amount: number; currency: string; status: "pending" | "paid" | "failed"; created_at: string };
const money = (r: PaymentRow) => r.currency.toLowerCase() === "usd" ? `$${(r.amount / 100).toFixed(2)}` : `Rs ${r.amount.toLocaleString("en-PK")}`;

function BillingHistory({ userId }: { userId?: string }) {
  const q = useQuery({
    queryKey: ["payments", userId],
    enabled: !!userId,
    queryFn: async () => {
      const { data, error } = await getSupabase().from("payments").select("id,provider,plan,amount,currency,status,created_at").order("created_at", { ascending: false }).limit(12);
      if (error) throw error;
      return data as PaymentRow[];
    },
  });
  return (
    <Card>
      <SectionTitle icon={Receipt} title="Billing history" body="Every payment attempt across Card and Safepay." />
      {q.isLoading ? <div className="space-y-2">{Array.from({ length: 3 }).map((_, i) => <div key={i} className="h-11 animate-pulse rounded-xl bg-white/[0.03]" />)}</div>
        : q.error ? <p className="text-sm text-rose-400">Couldn&apos;t load payments. <button className="underline" onClick={() => q.refetch()}>Retry</button></p>
        : !q.data?.length ? <p className="rounded-xl border border-dashed border-white/10 px-4 py-6 text-center text-sm text-mist-500">No payments yet. Upgrades you make will show up here.</p>
        : (
          <div className="-mx-2 overflow-x-auto">
            <table className="w-full min-w-[460px] text-sm">
              <thead><tr className="text-left text-xs text-mist-500"><th className="px-2 pb-2 font-medium">Date</th><th className="px-2 pb-2 font-medium">Plan</th><th className="px-2 pb-2 font-medium">Method</th><th className="px-2 pb-2 text-right font-medium">Amount</th><th className="px-2 pb-2 text-right font-medium">Status</th></tr></thead>
              <tbody className="divide-y divide-white/[0.05]">
                {q.data.map((r) => (
                  <tr key={r.id} className="text-mist-300">
                    <td className="px-2 py-3 tabular">{new Date(r.created_at).toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric" })}</td>
                    <td className="px-2 py-3 capitalize text-white">{r.plan}</td>
                    <td className="px-2 py-3 capitalize">{r.provider === "stripe" ? "Card" : r.provider}</td>
                    <td className="px-2 py-3 text-right tabular text-white">{money(r)}</td>
                    <td className="px-2 py-3 text-right"><Badge tone={r.status === "paid" ? "leaf" : r.status === "failed" ? "rose" : "mist"}>{r.status}</Badge></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
    </Card>
  );
}

/* ---------- danger zone ---------- */
function DeleteAccount() {
  const auth = useAuth();
  const router = useRouter();
  const toast = useToast();
  const [open, setOpen] = useState(false);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const confirmDelete = async () => {
    setBusy(true);
    try {
      await request("DELETE", "/api/account", undefined, undefined, "");
      await auth.signOut();
      router.replace("/?deleted=1");
    } catch (e) {
      setBusy(false);
      toast(e instanceof Error ? e.message : "Couldn't delete your account. Try again.");
    }
  };
  return (
    <Card className="border-rose-500/20">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-start gap-3">
          <span className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-rose-500/10 text-rose-400"><Trash2 className="h-4 w-4" /></span>
          <div><h2 className="font-display text-base font-bold text-white">Delete account</h2><p className="text-sm text-mist-400">Removes your account, plan and payment history for good. Active card subscriptions are cancelled.</p></div>
        </div>
        {!open && <Button variant="secondary" className="shrink-0 border-rose-500/30 text-rose-400 hover:bg-rose-500/10" onClick={() => setOpen(true)}>Delete account</Button>}
      </div>
      <AnimatePresence initial={false}>
        {open && (
          <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }} transition={{ duration: 0.4, ease }} className="overflow-hidden">
            <div className="mt-5 rounded-xl bg-rose-500/[0.06] p-4">
              <p className="flex gap-2 text-sm text-rose-300"><AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />This can&apos;t be undone. Type <b className="font-mono">DELETE</b> to confirm.</p>
              <div className="mt-3 flex flex-col gap-2 sm:flex-row">
                <input aria-label="Type DELETE to confirm" className="field h-10 flex-1 font-mono" value={text} onChange={(e) => setText(e.target.value)} placeholder="DELETE" autoComplete="off" />
                <Button variant="ghost" onClick={() => { setOpen(false); setText(""); }}>Cancel</Button>
                <Button className="bg-rose-500 text-white hover:bg-rose-400" disabled={text !== "DELETE"} loading={busy} onClick={confirmDelete}>Delete forever</Button>
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </Card>
  );
}

/* ---------- page ---------- */
export default function AccountPage() {
  const acc = useAccount();
  const plans = usePlans();
  const checkout = useCheckout();
  const auth = useAuth();
  const router = useRouter();
  const toast = useToast();
  const params = useSearchParams();
  const [currency, setCurrency] = useState<Currency>("usd");
  const provider = currency === "usd" ? "stripe" : "safepay";

  useEffect(() => {
    const r = params.get("payment");
    if (!r) return;
    toast(r === "success" ? "Payment received. Your plan updates as soon as the provider confirms it." : r === "cancelled" ? "Checkout cancelled. Your plan is unchanged." : "Payment failed. Your plan is unchanged.");
    if (r === "success") setTimeout(() => acc.refetch(), 3000);
    router.replace("/account#plans");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [params]);
  // Safepay may not redirect back, so on every visit ask the server to confirm pending Safepay payments.
  useEffect(() => {
    request<{ confirmed: number }>("POST", "/api/billing/safepay/sync", undefined, undefined, "")
      .then((r) => { if (r.confirmed) { toast("Safepay payment confirmed. Your plan is active."); acc.refetch(); } })
      .catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  const nearLimit = acc.data?.usage.some((u) => u.used / u.limit >= 0.9);
  const planIndex = (id?: string) => plans.data?.findIndex((x) => x.id === id) ?? -1;

  return (
    <>
      <PageHeader title="Account" description="Your profile, plan, security and billing." actions={<Button variant="ghost" icon={<LogOut className="h-4 w-4" />} onClick={async () => { await auth.signOut(); router.push("/"); }}>Sign out</Button>} />
      {acc.error ? <ErrorState error={acc.error} onRetry={acc.refetch} /> : (
        <div className="space-y-6">
          {/* overview */}
          {acc.isLoading || !acc.data ? <SkeletonCard lines={4} /> : (
            <Card>
              <div className="grid gap-6 lg:grid-cols-[1fr_1.4fr] lg:items-center">
                <Profile name={acc.data.name} email={acc.data.email} onSaved={() => acc.refetch()} />
                <div className="grid gap-4 sm:grid-cols-[auto_1fr] sm:items-center">
                  <div className="rounded-xl bg-ink-800/60 px-4 py-3">
                    <div className="text-xs text-mist-400">Current plan</div>
                    <div className="mt-0.5 flex items-center gap-2"><span className="font-display text-lg font-bold capitalize text-white">{acc.data.plan}</span><Badge tone="iris">{acc.data.billingCycle}</Badge></div>
                  </div>
                  <div className="space-y-3">
                    {acc.data.usage.map((u) => {
                      const pct = Math.min(100, (u.used / u.limit) * 100);
                      return (
                        <div key={u.label}>
                          <div className="mb-1 flex justify-between text-xs"><span className="text-mist-300">{u.label}</span><span className="tabular text-mist-100">{u.used} / {u.limit}</span></div>
                          <div className="h-1.5 overflow-hidden rounded-full bg-white/[0.06]"><motion.div className={cn("h-full rounded-full", pct >= 90 ? "bg-ember-400" : "bg-iris-400")} initial={{ width: 0 }} animate={{ width: `${pct}%` }} transition={{ duration: 1, ease }} /></div>
                        </div>
                      );
                    })}
                  </div>
                </div>
              </div>
              {nearLimit && <p className="mt-5 flex gap-2 rounded-xl bg-ember-500/10 p-3.5 text-sm text-ember-400"><AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />You&apos;re close to a limit. Upgrade to keep tracking without interruptions.</p>}
            </Card>
          )}

          {/* plans */}
          <section id="plans" className="scroll-mt-24">
            <div className="mb-5 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
              <div><h2 className="font-display text-xl font-bold text-white">Plans</h2><p className="text-sm text-mist-400">Pay by card in USD, or locally in PKR with Safepay.</p></div>
              <CurrencyToggle value={currency} onChange={setCurrency} />
            </div>
            <div className="grid gap-5 md:grid-cols-3">
              {plans.error ? <div className="col-span-full"><ErrorState error={plans.error} onRetry={plans.refetch} /></div> : plans.isLoading || !plans.data ? Array.from({ length: 3 }).map((_, i) => <SkeletonCard key={i} lines={4} />) : plans.data.map((p, i) => {
                const current = p.id === acc.data?.plan;
                const down = planIndex(acc.data?.plan) > i;
                return (
                  <PlanCard key={p.id} plan={p} currency={currency} index={i} current={current} action={
                    <Button className="w-full" variant={current || down ? "secondary" : "primary"} disabled={current} loading={checkout.isPending && checkout.variables?.plan === p.id}
                      onClick={() => checkout.mutate({ plan: p.id, provider }, {
                        onSuccess: (r) => { if (r.url) location.href = r.url; else { toast(r.detail ?? "Plan updated."); acc.refetch(); } },
                        onError: (e) => toast(e.message),
                      })}>
                      {current ? "Your plan" : down ? "Downgrade" : `Upgrade · ${currency === "usd" ? "Card" : "Safepay"}`}
                    </Button>
                  } />
                );
              })}
            </div>
          </section>

          <div className="grid gap-6 lg:grid-cols-2">
            {acc.data ? <ChangePassword email={acc.data.email} /> : <SkeletonCard lines={4} />}
            <BillingHistory userId={auth.user?.id} />
          </div>

          <DeleteAccount />
        </div>
      )}
    </>
  );
}
