import "server-only";
import nodemailer from "nodemailer";

/** Gmail SMTP (app password). Same account Supabase uses for signup confirmations. */
const transport = () =>
  nodemailer.createTransport({
    host: process.env.SMTP_HOST || "smtp.gmail.com",
    port: Number(process.env.SMTP_PORT || 465),
    secure: Number(process.env.SMTP_PORT || 465) === 465,
    auth: { user: process.env.SMTP_USER, pass: process.env.SMTP_PASS },
  });

/** Send a transactional email. Never throws: email must not break a webhook. */
export async function sendEmail(to: string, subject: string, html: string) {
  if (!process.env.SMTP_USER || !process.env.SMTP_PASS || !to) return false;
  try {
    await transport().sendMail({ from: process.env.EMAIL_FROM || `Kyro <${process.env.SMTP_USER}>`, to, subject, html });
    return true;
  } catch (e) {
    console.error("SMTP send failed", e);
    return false;
  }
}

const esc = (s: string) => s.replace(/[&<>"]/g, (c) => `&#${c.charCodeAt(0)};`);

export function paymentReceiptHtml(o: { plan: string; amount: string; provider: string; ref: string; appUrl: string }) {
  const row = (k: string, v: string) =>
    `<tr><td style="padding:6px 0;color:#8a8aa3">${k}</td><td style="padding:6px 0;text-align:right;color:#fff">${esc(v)}</td></tr>`;
  return `<div style="background:#0b0b12;padding:32px;font-family:Arial,sans-serif">
  <div style="max-width:480px;margin:auto;background:#13131d;border:1px solid #23233a;border-radius:14px;padding:28px;color:#c9c9dc">
    <div style="font-size:20px;font-weight:700;color:#fff">Kyro</div>
    <h1 style="font-size:22px;color:#fff;margin:20px 0 6px">Payment confirmed</h1>
    <p style="margin:0 0 18px">Your <b style="color:#fff;text-transform:capitalize">${esc(o.plan)}</b> plan is now active.</p>
    <table style="width:100%;border-collapse:collapse;font-size:14px">
      ${row("Plan", o.plan)}${row("Amount", o.amount)}${row("Paid with", o.provider)}${row("Reference", o.ref)}
    </table>
    <a href="${esc(o.appUrl)}/account" style="display:inline-block;margin-top:22px;background:#a5a3ff;color:#0b0b12;padding:11px 18px;border-radius:10px;text-decoration:none;font-weight:700">View your account</a>
  </div></div>`;
}
