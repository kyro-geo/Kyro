# Kyro — FYP (BSSE) project notes

Generative engine optimization platform. Spec: `KYRO-SRS_SDS-BSSE-Fyp-II_v1_14.docx` (modules M1–M10). The design in commit bd825b1 is the base look — integrate data into it, don't restyle. Colours now live in theme CSS variables (see Themes).

## Stack
- **Frontend**: Next.js 14 App Router + Tailwind + React Query (repo root), deployed on Vercel. Every data call goes through `src/lib/api/{client,endpoints,types}.ts` → FastAPI at `NEXT_PUBLIC_API_URL`.
- **Auth**: Supabase Auth only (`src/lib/supabase.ts`, `src/hooks/useAuth.ts`). The JWT is sent as `Authorization: Bearer`.
- **Backend**: FastAPI in `backend/main.py`. It checks the JWT by calling Supabase `/auth/v1/user` and reads tables over Supabase REST with the service role key.
- **Payments**: Next.js route handlers in `src/app/api/billing/*` (not FastAPI): Stripe (USD) and Safepay (PKR).
- **Email**: Gmail SMTP via nodemailer (`src/lib/email.ts`).

## Run locally
- Env: `.env.local` (frontend) and `backend/.env` (API). See the matching `.env.example` files. Both are gitignored, so never commit them.
- Two terminals:
  - Frontend: `npm run dev` → http://localhost:3000. If it says "Port 3000 is in use", another dev server is running; two servers sharing `.next` cause 404s. Fix: stop one, `Remove-Item -Recurse -Force .next`.
  - API: `cd backend; .venv\Scripts\python -m uvicorn main:app --env-file .env --port 8000 --reload`. If the Account page shows "Failed to fetch", the API isn't running.
- First-time API setup: `cd backend; python -m venv .venv; .venv\Scripts\pip install -r requirements.txt`.
- Check the API: http://localhost:8000/health → `{"ok": true}`; `/api/v1/billing/plans` lists plans. "Address already in use" on 8000 = an old API is still running (`Stop-Process -Id <pid>`, find it with `netstat -ano | findstr :8000`).
- **Prices not loading on the landing/Account page** is almost always two frontend dev servers (3000 + 3001) sharing `.next`, not the backend. Stop both, `Remove-Item -Recurse -Force .next`, run one `npm run dev`. CORS allows any `localhost`/`127.0.0.1` port (regex in `backend/main.py`) plus `ALLOWED_ORIGINS`.
- If prices show "didn't load", check the API is actually up (`curl localhost:8000/health`); it can die silently.
- `.claude/launch.json` has `kyro` (3000) and `kyro-api` (8000). Don't start them while the user's own servers are running.

## Commit history
| Commit | What |
|---|---|
| bd825b1 | First iteration of the frontend (final design) |
| e48b2d2 | Supabase login module; mock data removed |
| 05dd56e | Payment module: Stripe checkout + webhook, PayFast with dev stub, billing tables |
| 479c651 | FastAPI backend for plans/account/credits |
| 83af639 | Login email confirmation (Gmail SMTP) |
| 0779327 | Safepay PKR payments + post-payment redirect fixes |
| 2b20f21 | Final landing + registration look: pipeline demo, footer, logo, PKR pricing, account settings/delete |
| (next) | Dark/light themes (CSS variables), theme toggle, Citation logo |

## Status (as of 2026-11-30)

### Done
**M10 Registration & Subscription**
- Supabase login: email/password and password reset (Google login removed on 2026-11-30; also disable the Google provider in the Supabase dashboard). Signup confirmation emails go out through **Supabase custom SMTP = Gmail** (kyro.geo.official@gmail.com, app password, port 465), set up in the Supabase dashboard.
- **Billing tables** (`supabase/billing.sql` + `supabase/safepay.sql`, both already run): `subscriptions` (one row per user, current plan) and `payments` (ledger: pending → paid/failed). RLS is read-own, and writes use the service role only. Explicit GRANTs are required on this project.
- **Checkout**: `POST /api/billing/checkout {plan, provider}` → `{url}`. Prices are server-side in `src/lib/billing/plans.ts` (Starter $19 / PKR 5000, Pro $49 / PKR 13500; these are placeholders because the SRS gives no prices). `plan:"free"` cancels at period end.
- **Stripe** (test mode, works locally and on Vercel): Checkout subscription. `/api/billing/stripe/webhook` changes the plan only after a verified signature; a bad signature gets 400 (FR-10.5). Idempotent. The dashboard webhook points at the Vercel URL. Local testing needs `stripe listen --forward-to localhost:3000/api/billing/stripe/webhook`.
- **Safepay** (sandbox; replaces PayFast, which gave no sandbox). Code: `src/lib/billing/safepay.ts` and `src/app/api/billing/safepay/{return,sync,webhook}`.
  - Flow: `POST /order/v1/init` (API key) → tracker → `/checkout/pay?beacon=…&tbt=<passport token from secret key>` (the old `/components` URL redirects away) → `/api/billing/safepay/return`.
  - Return route: paid if `sig` = HMAC-SHA256(tracker, SAFEPAY_SECRET_KEY) (confirmed against a real sandbox payment). With no sig, it asks Safepay `GET /order/v1/{tracker}` (paid = `TRACKER_ENDED`, unpaid = `TRACKER_STARTED`; amount and client are checked too).
  - The sandbox checkout did **not** redirect back to localhost after paying, so `POST /api/billing/safepay/sync` (called by the Account page on every visit) confirms pending Safepay payments directly with Safepay.
  - The webhook payload format is not verified (no webhook secret set; optional).
- **PayFast**: code kept as the SRS "documented stub" (`/api/billing/payfast/stub`, dev only or `PAYFAST_STUB=true`). It's no longer offered in the UI.
- **After-payment redirects**: every provider lands on `/account?payment=<success|failed|cancelled>#plans` via `accountUrl(req, …)` in `src/lib/billing/server.ts`. The base URL is `APP_URL`, otherwise the request's own host, so Vercel never redirects users to localhost.
- **Receipt email**: `markPaid` emails the user via Gmail SMTP (best effort, never blocks a payment).
- **Account page** (`src/app/(app)/account/page.tsx`): plan cards, a "Card (USD) / Safepay (PKR)" toggle, payment-result messages and Safepay sync.

**Landing + registration final look (2026-11-30)**: free-audit form removed; centred pill navbar with mobile drawer; new SVG logo (`LogoMark`, `src/app/icon.svg` favicon); shared `src/components/billing/Pricing.tsx` (USD/PKR toggle, rolling price animation) used by landing and Account. `/api/v1/billing/plans` now returns `pricePkr`. Auth page is a split brand panel; reset links land on `/auth?mode=reset` (set new password). Account page: edit name, change password (re-auths with current password), billing history (reads `payments` via RLS), delete account → `DELETE /api/account` (Next route: cancels Stripe sub, then Supabase admin `deleteUser`). Add `/auth?mode=reset` to Supabase Auth redirect URLs.
  - Landing also has `src/components/landing/PipelineDemo.tsx` (auto-playing 4-scene "video" of Crawl → Score → Rewrite → Track; pauses offscreen / with reduced motion) and `SiteFooter.tsx` (columns follow SRS modules M1–M10).
  - Logo: concept 3 "Citation" (bracket + chevron K on a tile, wordmark "kyro."), coloured by theme: iris on dark, orange on light (`src/components/Logo.tsx`; `src/app/icon.svg` follows the OS colour scheme). Concepts: `design/logo-concepts/`.
  - **Themes (dark + light)**: every colour is an RGB-channel CSS variable in `src/app/globals.css` (`.dark` = navy + iris, `.light` = bone `#efece6` + black + orange `#d9480f`, palette 5 in `design/palettes/`). `tailwind.config.ts` maps `ink/mist/iris` and `white` (= main text colour) to those vars, so `text-white` turns dark in light mode. Use `rgb(var(--iris-400))`-style values in SVG/charts, never raw hex. `ThemeToggle.tsx` (sun/moon) is in the landing nav, auth page and app top bar; choice saved in `localStorage["kyro-theme"]`, applied pre-paint by `themeScript` in `layout.tsx`; dark is the default. Not converted yet: `PasswordRules.tsx` animated colours, PipelineDemo's red highlight, the Reports email preview (stays light on purpose).
  - Render API must be redeployed to serve `pricePkr` (otherwise live PKR toggle shows Rs 0).

**FastAPI backend** (`backend/`): `GET /health`, `GET /api/v1/billing/plans` (public; used by landing + Account), `GET /api/v1/account`, `GET /api/v1/billing/credits`. Plan comes from `subscriptions` (expired or canceled → free). CORS comes from `ALLOWED_ORIGINS`.

### Not done / open
- Confirm the live Account page loads plans after the Vercel redeploy with `NEXT_PUBLIC_API_URL`.
- Vercel frontend env still needs checking: `SAFEPAY_*`, `SMTP_*`, `EMAIL_FROM` (Stripe + Supabase keys are already set).
- Not yet tested on the live site: a real Stripe payment through Vercel, and whether Safepay redirects back from the https domain.
- Resend was dropped. Emailing arbitrary users needs a verified domain, and the team won't buy one. A free domain via the GitHub Student Pack is possible later.
- Usage ledger (FR-10.3 / FR-10.7 atomic credit reservation) is not built: `used` is always 0. Per-plan limits other than pages per crawl are placeholders.
- Safepay/PayFast payments are one-off 30-day periods (no recurring billing or renewal job).
- All M1–M9 FastAPI routes in `src/lib/api/endpoints.ts` (crawl, dashboard, queries, competitors, optimizer, articles, programmatic, offpage, reports) don't exist yet.
- **Hosting plan for later**: when M1 crawler/workers land, run API + Celery + Redis + Playwright with Docker Compose on a VPS (DigitalOcean student credit or Oracle Free); Upstash for Redis is an option.
- Secrets were pasted in chat during setup (Safepay secret, Gmail app password). Rotate them before the final demo.

## Deployment
- **Frontend (Vercel)**: https://kyro-gilt.vercel.app, auto-deploys from `main`. Env includes Stripe + Supabase keys and `NEXT_PUBLIC_API_URL=https://kyro-api-zx9r.onrender.com`. `NEXT_PUBLIC_*` changes need a redeploy.
- **API (Render, free web service)**: https://kyro-api-zx9r.onrender.com (`/health` → `{"ok": true}`). Root Dir `backend`, Python 3, build `pip install -r requirements.txt`, start `uvicorn main:app --host 0.0.0.0 --port $PORT`. Env: `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `ALLOWED_ORIGINS=https://kyro-gilt.vercel.app,http://localhost:3000`, `PYTHON_VERSION=3.11.9`. The free plan sleeps after ~15 min idle (first request is 30–60 s), so hit `/health` before a demo.

## Conventions
- Never add Claude attribution (Co-Authored-By) to commits or PRs.
- Errors from FastAPI: `{"detail": "...", "code": "optional"}`; 402 = plan limit, 429 = daily limit.
- Never trust prices or plan changes from the client. Only verified signatures (Stripe webhook, Safepay HMAC) or a server-to-server provider check change plans.
- Payment test scripts must clean up their `payments` rows and restore the user's `subscriptions` row.
