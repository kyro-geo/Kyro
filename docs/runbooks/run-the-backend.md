# Run the backend of the live site

The web app runs on Vercel. Its API, worker and job queue run on one team computer with Windows (D-140). A push to `main` updates only the web app: start the backend by hand, and restart it after each pull.

While the backend is off, the public pages open, but dashboards, scans and payments do not work.

## Set up once

1. Install Docker Desktop, [uv](https://docs.astral.sh/uv/) and [ngrok](https://ngrok.com/download). In the repository, run `uv sync`.
2. Put the settings in `.env` (names in `.env.example`). `ENVIRONMENT=production` and `SITE_URL` is the address of the live site. Never commit this file.
3. Create Redis: `docker compose -f infra/docker-compose.yml up -d --wait redis`.
4. Sign ngrok in with the account that owns the address in `API_URL`: `ngrok config add-authtoken <token>`. Keep the token private.
5. On Vercel, `API_URL` is the ngrok address. After a change there, redeploy.

## Start

Open Docker Desktop and wait until it runs. Then, in PowerShell in the repository:

```powershell
docker start kyro-redis-1
```

Run each of these in its own window, and keep the three windows open:

```powershell
.\.venv\Scripts\python.exe -m uvicorn kyro_api.main:app --host 127.0.0.1 --port 8000 --env-file .env
```

```powershell
.\.venv\Scripts\python.exe -m celery -A kyro_worker.app worker --pool=solo
```

```powershell
ngrok http 8000
```

The computer that runs the backend today has a file `start-backend.bat`, next to the repository, that does all of this with a double-click.

## Check

1. The ngrok window shows the same address as `API_URL` on Vercel.
2. https://kyro-three-kohl.vercel.app/status shows the API, the database and the job queue as **Connected**.

## After a pull

1. Close the API and worker windows, and run `uv sync`.
2. If `supabase/migrations` has new files, apply them **before** you start the API (`docs/runbooks/main-db-and-keys.md`, A3).
3. Start the API and the worker again. Until then they run the old code.

## Stop

Press Ctrl+C in each window, or close it.

## Problems

| What you see | What to do |
|---|---|
| `ERR_NGROK_4018` | ngrok is not signed in: set up, step 4 |
| ngrok shows another address | The token is from another ngrok account |
| The status page says "Not reachable" | Check that the three windows are open and show no error |
| Port 8000 is in use | The API already runs in another window |
| A scan stays queued | The worker or Redis does not run |

## Limits

- The computer must be on, awake and online. Before a demonstration, plug it in and turn off sleep.
- `beat` does not run, so weekly measurement, the daily jobs and the weekly email do not start by themselves. Set the spend caps before you start it (`docs/TEAM_ACTIONS.md`).
- This setup is not for paying customers. The server that replaces it: `docs/runbooks/main-db-and-keys.md`, A7.
