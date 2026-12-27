# Checklist: set up the main database and get the provider keys

For the team. Follow the steps in order and tick each one. It covers what `docs/TEAM_ACTIONS.md` items 1 and 2 need (Q-006, Q-021, Q-024).

Provider steps were checked against each provider's official documentation on 23 December 2026. Providers change their consoles often: if a screen differs, follow the linked page and correct this file.

**Rules for every step**

- Never paste a key, password, token or connection string into chat, an issue, a pull request, a commit or this repository. Write down only the variable's name and where you stored it.
- Each key goes into a secret store: the hosting secrets (the VPS's environment file, readable by root only, and Vercel), and GitHub Actions secrets where the nightly test needs it. Your own `.env` holds local values only. Since D-105, the API and worker refuse to start with a hosted `DATABASE_URL` or `REDIS_URL` while `ENVIRONMENT` is `local`.
- No step here spends money unless it says so. Steps that sign up, add a card or buy credits need the team's approval (CLAUDE.md Section 3.4).

## Part A. Set up the main database

### A1. Decide and record

1. Decide that the hosted Supabase project created on 19 December 2026 is the **main database** (production; there is no separate staging, D-108). Record it in `docs/QUESTIONS.md` under Q-006.
2. Choose the daily spend caps for the main database: `SPEND_CAP_TOTAL_USD` (all accounts together) and `SPEND_CAP_USER_USD` (one account). The defaults are 1 and 0.5 US dollars. Record the numbers in Q-006.

### A2. Back up before changing anything

**Done on 23 December 2026:** a dump (schema, data, roles) was taken outside the repository, the 15 missing migrations (`20261222100000_faq_edits.sql` to `20261226100000_page_builder.sql`) were applied with `migrate.py`, and `check_access.py` reported 40 of 40 migrations and `access check: no problems`. **Checked on 25 December 2026:** the next four (`20261227100000_sign_up.sql` to `20261227130000_assistant_flag.sql`) are applied too: 44 of 44, `access check: no problems`. Steps A2 to A4 below are kept for future migrations.

1. Check the project's plan in the Supabase dashboard. Daily backups exist only on Pro, Team and Enterprise (7, 14 and up to 30 days kept). On the Free plan there are no automatic backups. <https://supabase.com/docs/guides/platform/backups>
2. If the project is on the Free plan, take a manual dump before step A3: `supabase db dump` with the Supabase CLI (the backups page above recommends it). Store the file outside this repository.
3. Decide about point-in-time recovery (PITR). It is a paid add-on for Pro, Team and Enterprise, priced by how many days it keeps. Once it is on, it replaces the daily backups and can restore to within about two minutes. Turning it on costs money, so the team decides. <https://supabase.com/docs/guides/platform/backups>
4. Plan one restore test: restore a backup **into a new project**, never over the main database, because a restore replaces the database and takes the project offline while it runs. Record the date and result in `docs/LAUNCH_CHECKLIST.md` ("Backups tested").

### A3. Apply the remaining migrations safely

Use the **direct connection** string for migrations. Supabase recommends it for migrations and `pg_dump`. It is IPv6 by default. If your network has no IPv6, use the session pooler (port 5432) instead, and **not** the transaction pooler (port 6543). <https://supabase.com/docs/guides/database/connecting-to-postgres>

Run these in PowerShell from the repository root. The main database address is set for this window only and is never written to `.env`.

1. Make sure your `.env` holds only local values. Do not edit it for these steps.
2. Set the main database address for this window only:
   ```powershell
   $env:DATABASE_URL = Read-Host "Main DATABASE_URL (direct connection)"
   ```
   Then name its host, exactly as it appears in the address, so the D-104 guard lets this one host through:
   ```powershell
   $env:ALLOW_REMOTE_DATABASE_HOST = "<the main database host>"
   ```
3. List what would be applied, without changing anything:
   ```powershell
   uv run python scripts/migrate.py --dry-run
   ```
   Expect only the files added since the last run, or `nothing to apply` when the database is up to date. If the script reports "versions without a file" or "older than", **stop** and ask in Q-006. Do not apply anything.
4. Confirm the backup from A2 exists. Then apply the files:
   ```powershell
   uv run python scripts/migrate.py
   ```
   Each file runs in its own transaction and is recorded in `supabase_migrations.schema_migrations`. This is the same table the Supabase CLI uses (`supabase migration list` shows it). If a file fails, it is rolled back. Copy the error message (it holds no password) into Q-006 and stop.
5. Run the read-only access check (step A4) in the same window.
6. Close the window, or clear both variables:
   ```powershell
   Remove-Item Env:DATABASE_URL, Env:ALLOW_REMOTE_DATABASE_HOST
   ```

Do not change the main schema by hand in the dashboard. Supabase warns that direct remote changes put the migration history out of step. <https://supabase.com/docs/guides/deployment/database-migrations>

### A4. Check Row Level Security and rights

1. In the same PowerShell window as A3, with the same two variables set, run the read-only check:
   ```powershell
   uv run python scripts/check_access.py
   ```
   It opens a read-only session, changes nothing, and lists every table without Row Level Security or a known policy, and every table, view or function that the wrong role can reach. It also says how many migrations are applied. Expect `access check: no problems` and the same number twice, for example `44 of 44 migrations applied`.
2. If it lists problems, do not let anyone sign up. Copy the list into Q-006. Hosted projects can grant `anon` and `authenticated` more than the local image does. Supabase notes that policies do not remove grants, so grants must be revoked in a new migration. <https://supabase.com/docs/guides/database/postgres/row-level-security>
3. Also open **Advisors > Security Advisor** in the Supabase dashboard, and fix or explain every ERROR (for example `rls_disabled_in_public`). <https://supabase.com/docs/guides/database/database-advisors>

### A5. Supabase keys

1. In the dashboard, open **Project Settings > API Keys**. The publishable key (`sb_publishable_...`, or the legacy `anon` key) goes in `SUPABASE_ANON_KEY`. The secret key (`sb_secret_...`, or the legacy `service_role` key) goes in `SUPABASE_SERVICE_KEY`. Supabase says the legacy keys are being deprecated in early 2027, so prefer the new ones. <https://supabase.com/docs/guides/api/api-keys>
2. The secret key bypasses Row Level Security. Store it only in the VPS secret file (step A7), never in Vercel or the browser.
3. Leave `SUPABASE_JWT_SECRET` empty on the main database. The settings refuse it outside local, because a hosted project signs its own tokens.
4. Store the project URL as `SUPABASE_URL`. Store the connection string the API and worker use as `DATABASE_URL` (direct connection, or the session pooler on an IPv4-only server).

### A6. Redis

Use Redis on the VPS, inside Docker, reachable only from the API and worker containers.

1. Do not publish the Redis port to the internet. Bind it to a private interface or keep it on the Docker network only. Redis is designed for trusted clients only. <https://redis.io/docs/latest/operate/oss_and_stack/management/security/>
2. Set a password, or an ACL user, and put it in the address: `REDIS_URL=redis://default:<password>@redis:6379/0`. Keep `--appendonly yes --maxmemory-policy noeviction`, as in `infra/docker-compose.yml`, so queued jobs survive a restart and are never dropped.
3. `REDIS_URL` must name one host. Since D-105, an address that lists several (`;` or `,`) is refused.

### A7. The VPS for the API, worker and beat (Hetzner)

**Not done; the FYP does not use a VPS.** The API and worker run on a team computer (D-140, `docs/runbooks/run-the-backend.md`). Do this step before customers depend on the site.

The VPS is paid, so the team approves it first. Today the repository has only the local `infra/docker-compose.yml`, not a production deploy file. Writing one is a follow-up.

1. Create the server in the Hetzner Cloud console. **Choose a location in Germany (Nuremberg or Falkenstein), never the USA or Singapore:** the database is in London, and every page makes several trips to it (D-124). Add an SSH key **while creating it**: the console cannot add one later. Choose a public IPv4 and IPv6 address if you will use the direct database connection. <https://docs.hetzner.com/cloud/servers/getting-started/creating-a-server>
2. Create a firewall and attach it. Inbound: SSH (22) from the team's addresses only, and 443 (HTTPS) for the API. Hetzner drops all inbound traffic that no rule allows. Leave outbound open: the crawler and the engine APIs need it. <https://docs.hetzner.com/cloud/firewalls/getting-started/creating-a-firewall>
3. Install Docker. Build the image from `infra/Dockerfile`. Run `api`, `worker` and exactly **one** `beat`, as in `infra/docker-compose.yml`, behind an HTTPS reverse proxy.
4. Write the environment file on the server, readable by root only, with these names (values from the steps above and Part B):
   - `ENVIRONMENT=production`, `LOG_LEVEL`, `API_URL`, `SITE_URL`
   - `DATABASE_URL`, `REDIS_URL`
   - `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_KEY`
   - `OPENAI_API_KEY`, `GEMINI_API_KEY`, `PERPLEXITY_API_KEY`, `ANTHROPIC_API_KEY`, and the model names if they differ from the defaults: `CHATGPT_MODEL`, `PARSER_MODEL`, `GEMINI_MODEL`, `PERPLEXITY_MODEL`, `CLAUDE_MODEL`, `WRITER_MODEL`
   - `SPEND_CAP_TOTAL_USD`, `SPEND_CAP_USER_USD`
   - `GOOGLE_DATA_CLIENT_ID`, `GOOGLE_DATA_CLIENT_SECRET`, `GOOGLE_TOKEN_KEYS` (from `uv run python scripts/new_token_key.py`)
   - `GITHUB_APP_ID`, `GITHUB_APP_SLUG`, `GITHUB_APP_PRIVATE_KEY`, `GITHUB_APP_CLIENT_ID`, `GITHUB_APP_CLIENT_SECRET`
   - `RESEND_API_KEY`, `EMAIL_FROM`, `EMAIL_TOKEN_KEY`, `RESEND_WEBHOOK_SECRET` (`docs/runbooks/email-domain.md`)
   - `STRIPE_SECRET_KEY` (a **test** key), `STRIPE_WEBHOOK_SECRET`, `STRIPE_PRICE_IDS` (`docs/runbooks/billing-setup.md`), and `SAFEPAY_ENABLED=true` with the Safepay sandbox keys
   - `SENTRY_DSN`, `TURNSTILE_SECRET_KEY`
   - Leave unset: `BILLING_LIVE_MODE`, `RETENTION_DELETE_ENABLED`, `DATAFORSEO_ENABLED`, `SERPER_ENABLED`, `SUPABASE_JWT_SECRET`, `KYRO_IN_COMPOSE`, `ALLOW_REMOTE_DATABASE_HOST`, `ALLOW_REMOTE_REDIS_HOST`.
5. Check `https://<api host>/api/ready`. It must answer, and the logs must show no settings error.

### A8. The web app on Vercel

1. In the Vercel project, open **Settings > Environment Variables**. Add these for the environment that serves the app (Production): `API_URL`, `SITE_URL`, `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `PUBLIC_INDEXING=false`, `TURNSTILE_SITE_KEY`, `TURNSTILE_SECRET_KEY` (with `HUMAN_CHECK_ENABLED=true`; the check is off for now, D-133). Mark secrets as sensitive. <https://vercel.com/docs/environment-variables>
2. Never add `SUPABASE_SERVICE_KEY`, `DATABASE_URL` or an engine key to Vercel.
3. Redeploy after every change: existing deployments keep the old values.

### A9. Finish

1. Run the live smoke test once by hand, after Part B, with a budget of cents. Put the four engine keys in this PowerShell window only, as in A3, then:
   ```powershell
   uv run python scripts/live_smoke.py
   ```
2. Give the team their admin roles: `$env:ALLOW_REMOTE_DATABASE_HOST = "<host>"`, then `uv run python scripts/grant_admin.py <email> owner`.
3. Tick "Main database" in `docs/TEAM_ACTIONS.md` and write the date in Q-006.

## Part B. Provider keys

For each engine: create a separate project or workspace called "Kyro", set a **monthly** limit **before** creating the key, then create the key. Each key goes in three places:

- **Your `.env`:** only if you test locally with real calls. Then remove it.
- **Hosting secrets:** the VPS environment file (A7).
- **GitHub Actions secrets:** for the nightly smoke test (B7). Engine keys only.

### B1. OpenAI (ChatGPT, and the parser if `PARSER_MODEL` is an OpenAI model): `OPENAI_API_KEY`

1. Sign in at <https://platform.openai.com>. Create a project "Kyro". <https://help.openai.com/en/articles/9186755-managing-your-work-in-the-api-platform-with-projects>
2. Set the limit. In the project's **Limits** settings, set a **Monthly spend limit** and turn on **Enforce a hard limit**. Without that switch, the limit only sends alerts. OpenAI notes that enforcement is not instant, so keep the daily caps (A1) as the real guard. <https://help.openai.com/en/articles/9186755-managing-your-work-in-the-api-platform-with-projects>
3. In the project, open **API Keys > Create new secret key**. Choose **Restricted** permissions if the screen offers them. A key can also have its own monthly limit; if it goes over, requests fail with `api_key_spend_limit_exceeded`. The key is shown once.
4. Check that `CHATGPT_MODEL` and `PARSER_MODEL` exist for the project before use (CLAUDE.md Section 3.5). The quickstart is at <https://developers.openai.com/api/docs/quickstart>.

### B2. Google Gemini (Gemini engine): `GEMINI_API_KEY`

1. Sign in at <https://aistudio.google.com/apikey>. Each key belongs to a Google Cloud project. Create or import a project "Kyro". <https://aistudio.google.com/docs/api-key>
2. Set up billing. In AI Studio, **Set up billing** links a Cloud billing account. **Prepay** (credits) is the safest choice: when the balance reaches zero, every key of the account stops, with HTTP 402. If you use auto-reload, set its **Monthly Limit**. <https://aistudio.google.com/docs/billing>
3. Set the limit. On the AI Studio **Spend** page, use **Edit spend cap** for a monthly cap on the project. Google marks it as experimental and says it can overshoot by about 10 minutes of usage. A Cloud Billing **budget** only sends alerts; it does not stop spending. <https://docs.cloud.google.com/billing/docs/how-to/budgets>
4. Grounding with Google Search is billed per search query on Gemini 3 and newer: 5,000 a month free, then $14 per 1,000, with a default of 1,500 a day per project. Count this in the budget. <https://aistudio.google.com/docs/google-search>
5. Create the key. Check that `GEMINI_MODEL` exists and supports Search grounding.

### B3. Perplexity: `PERPLEXITY_API_KEY`

1. Sign in at <https://console.perplexity.ai>. Open **API Keys > Generate API Key**. The full key is shown once. <https://docs.perplexity.ai/getting-started/quickstart>
2. Billing uses prepaid credits. API credits are separate from a Pro or Max subscription. The Agent API, which Kyro uses (D-042), needs purchased credits. <https://docs.perplexity.ai/docs/getting-started/pricing.md>
3. Set the limit. The documentation shows **no monthly spend cap**. Use the credit balance as the cap: buy only the month's budget and leave **Auto reload** off. When the credits run out, the keys are blocked until someone tops up. Recheck the console for a spend limit, and update this step if one exists.
4. Check that `PERPLEXITY_MODEL` is available on the Agent API.

### B4. Anthropic (Claude engine, writer and checks): `ANTHROPIC_API_KEY`

1. Sign in at <https://platform.claude.com>. Create a workspace "Kyro". <https://platform.claude.com/docs/en/build-with-claude/workspaces>
2. Set the limit. Open <https://platform.claude.com/spending/spend-limits>. Under **Workspace limits**, choose the workspace and set **Monthly spend limit**. A workspace limit cannot exceed the organization's limit. Over the limit, requests are refused until the month resets. <https://platform.claude.com/docs/en/api/rate-limits>
3. Create the key at <https://platform.claude.com/keys/api-keys> (**Create key**). Scope it to the "Kyro" workspace, and give it an expiry date. The expiry cannot be changed later. <https://platform.claude.com/docs/en/get-api-key>
4. Check that `CLAUDE_MODEL` and `WRITER_MODEL` are available to the workspace.

### B5. GitHub App (pull requests for fixes): `GITHUB_APP_ID`, `GITHUB_APP_SLUG`, `GITHUB_APP_PRIVATE_KEY`, `GITHUB_APP_CLIENT_ID`, `GITHUB_APP_CLIENT_SECRET`

**Done on 24 December 2026 for local use** (redirect to `localhost:3000`). A hosted Kyro needs its own callback address added.

No money is involved, but creating the app is a GitHub settings change: the team does it (CLAUDE.md Section 3.4). It is a **GitHub App** (`github.com/settings/apps/new`), not an OAuth app (`github.com/settings/applications/new`): an OAuth app has no App ID or private key.

1. On the organization that owns Kyro, open **Settings > Developer settings > GitHub Apps > New GitHub App**. <https://docs.github.com/en/apps/creating-github-apps/registering-a-github-app/registering-a-github-app>
2. Name it (34 characters at most), for example "Kyro". Set the homepage to `SITE_URL`.
3. Tick **Request user authorization (OAuth) during installation**. GitHub then disables the Setup URL field and sends users to the **Callback URL**, so set the Callback URL to `SITE_URL/settings/github/callback`. New apps get only expiring user tokens from 5 January 2027.
4. Repository permissions: **Contents: Read & write**, **Pull requests: Read & write**. Metadata (read) is added automatically. Everything else: **No access** (CLAUDE.md Section 2.9). Subscribe to no webhook events unless a decision adds one.
5. Where can it be installed: **Any account**, so customers can install it on their own repositories.
6. After creating it, note the **App ID** and **Client ID** shown on the app's page, and the slug in its address (`github.com/apps/<slug>`). Generate a **client secret**.
7. Under **Private keys > Generate a private key**, download the PEM file. Put its contents in `GITHUB_APP_PRIVATE_KEY` in the VPS secret file, then delete the downloaded file. GitHub keeps only the public half. <https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/managing-private-keys-for-github-apps>
8. These go in the hosting secrets only, not in GitHub Actions.
9. In an environment file, put the whole key between double quotes, with its `BEGIN` and `END` lines. Without them only the first line is read.
10. When you install the App, choose **Only select repositories** and pick the one repository Kyro should change.

### B6. Google OAuth client (read-only GA4 and Search Console): `GOOGLE_DATA_CLIENT_ID`, `GOOGLE_DATA_CLIENT_SECRET`

**Done on 24 December 2026 for local use,** in testing mode with one test user.

1. In the Google Cloud console, choose or create the project "Kyro". Enable three APIs: **Google Analytics Data API**, **Google Analytics Admin API** and **Google Search Console API**. <https://developers.google.com/analytics/devguides/reporting/data/v1/quickstart>, <https://developers.google.com/webmaster-tools/v1/how-tos/authorizing>
2. Open **Google Auth Platform**. Set the branding (app name, support email, the Privacy Policy and Terms links) and the audience. Choose **External**. While the app is in **Testing**, add the pilot owners as test users (100 at most). Test users' authorizations expire after 7 days, so the pilot needs the app moved to **In production** and, if Google asks, verified. <https://support.google.com/cloud/answer/15549945>
3. Add exactly two scopes, both read-only: `https://www.googleapis.com/auth/analytics.readonly` and `https://www.googleapis.com/auth/webmasters.readonly` (CLAUDE.md Section 2.9). Check the console's classification of each scope before applying for verification.
4. Open **Clients > Create client**, type **Web application**. Add the authorized redirect URI `SITE_URL/settings/google/callback`, exactly. It must use HTTPS except on localhost, and it cannot contain wildcards. <https://support.google.com/cloud/answer/15549257>
5. Copy the client secret at once: afterwards only its last four characters are shown.
6. Create `GOOGLE_TOKEN_KEYS` with `uv run python scripts/new_token_key.py`. These three go in the hosting secrets only.
7. Google and GitHub **sign-in** (`GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET`) are separate clients, configured in Supabase Auth. Keep `GOOGLE_SIGN_IN_ENABLED` and `GITHUB_SIGN_IN_ENABLED` false until they exist.

### B7. GitHub Actions secrets for the nightly smoke test

1. Add `OPENAI_API_KEY`, `GEMINI_API_KEY`, `PERPLEXITY_API_KEY` and `ANTHROPIC_API_KEY` as repository secrets: **Settings > Secrets and variables > Actions > New repository secret**, or `gh secret set OPENAI_API_KEY` (it prompts for the value). <https://docs.github.com/en/actions/security-for-github-actions/security-guides/using-secrets-in-github-actions>
2. Use separate keys with their own small monthly limits if the providers allow it, so a leak or a loop in CI cannot spend the main budget.
3. Set the repository **variable** (not a secret) `LIVE_SMOKE_ENABLED=true`. The workflow `.github/workflows/nightly.yml` runs only when it is set, and skips an engine that has no key.
4. Workflows from forks and Dependabot get no secrets, so a pull request from outside cannot read them.
5. Run the workflow once by hand (**Actions > Nightly live smoke test > Run workflow**) and check that it passes.

## When done

- Tick items 1 and 2 in `docs/TEAM_ACTIONS.md`. Answer Q-006 and Q-021 by variable name, with the date and the monthly limit you set for each provider.
- The pilot can then start: `docs/runbooks/pilot.md`, section 2.
