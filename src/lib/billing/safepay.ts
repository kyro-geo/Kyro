import "server-only";
import { createHmac, timingSafeEqual } from "crypto";

/**
 * Safepay (Pakistan) hosted checkout, replacing PayFast (no sandbox access).
 * 1. POST /order/v1/init with the API key -> tracker token
 * 2. Send the user to /checkout/pay?beacon=<tracker>&order_id=<paymentId>&tbt=<passport token>...
 * 3. Safepay POSTs back to redirect_url with tracker + sig, where sig = HMAC-SHA256(tracker, SECRET_KEY).
 * 4. Optional webhook: X-SFPY-SIGNATURE = HMAC-SHA256(JSON(body.data), WEBHOOK_SECRET).
 */
const env = () => (process.env.SAFEPAY_ENV === "production" ? "production" : "sandbox");
const base = () => (env() === "production" ? "https://api.getsafepay.com" : "https://sandbox.api.getsafepay.com");

export const safepayEnabled = () => !!process.env.SAFEPAY_API_KEY && !!process.env.SAFEPAY_SECRET_KEY;

export async function createTracker(amountPkr: number) {
  const res = await fetch(`${base()}/order/v1/init`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ client: process.env.SAFEPAY_API_KEY, amount: amountPkr, currency: "PKR", environment: env() }),
  });
  const data = await res.json().catch(() => ({}));
  const token = data?.data?.token;
  if (!res.ok || !token) throw new Error(`Safepay init failed: ${data?.status?.errors?.join(", ") || res.status}`);
  return token as string;
}

/** Short-lived "time-based token" the hosted checkout expects; created with the secret key. */
async function passportToken() {
  const res = await fetch(`${base()}/client/passport/v1/token`, {
    method: "POST",
    headers: { "X-SFPY-MERCHANT-SECRET": process.env.SAFEPAY_SECRET_KEY ?? "" },
  });
  const data = await res.json().catch(() => ({}));
  return (data?.data as string) || null;
}

export async function checkoutUrl(o: { tracker: string; orderId: string; appUrl: string }) {
  const q = new URLSearchParams({
    env: env(), beacon: o.tracker, source: "custom", order_id: o.orderId,
    redirect_url: `${o.appUrl}/api/billing/safepay/return`,
    cancel_url: `${o.appUrl}/account?payment=cancelled#plans`,
  });
  const tbt = await passportToken();
  if (tbt) q.set("tbt", tbt);
  return `${base()}/checkout/pay?${q}`; // old /components page now redirects away
}

/**
 * Ask Safepay directly whether a tracker was paid (server-to-server, so it can't be spoofed by the browser).
 * Verified in sandbox: unpaid = TRACKER_STARTED, paid = TRACKER_ENDED.
 */
export async function trackerPaid(tracker: string, expectedPkr: number) {
  const res = await fetch(`${base()}/order/v1/${encodeURIComponent(tracker)}`, { cache: "no-store" });
  const d = (await res.json().catch(() => ({})))?.data;
  return res.ok && d?.state === "TRACKER_ENDED" && Number(d?.amount) === expectedPkr && d?.client === process.env.SAFEPAY_API_KEY;
}

const hmacEq =(data: string, secret: string, sig: string) => {
  const a = Buffer.from(createHmac("sha256", secret).update(data).digest("hex"));
  const b = Buffer.from(sig.toLowerCase());
  return a.length === b.length && timingSafeEqual(a, b);
};

/** Signature Safepay sends back on the redirect. */
export const verifyReturn = (tracker: string, sig: string) =>
  !!tracker && !!sig && !!process.env.SAFEPAY_SECRET_KEY && hmacEq(tracker, process.env.SAFEPAY_SECRET_KEY, sig);

/** Signature on webhook deliveries. */
export const verifyWebhook = (data: unknown, sig: string) =>
  !!sig && !!process.env.SAFEPAY_WEBHOOK_SECRET && hmacEq(JSON.stringify(data), process.env.SAFEPAY_WEBHOOK_SECRET, sig);
