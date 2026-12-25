// `pnpm local`: builds the web app once and serves it, as on the hosted site. Pages open at once.
// `pnpm dev` compiles each page on its first visit, so use it only to change code.
import { spawnSync } from "node:child_process";

const env = { ...process.env };
// Says that this is a development computer; without it, sign-up is closed (lib/turnstile.ts).
env.SITE_URL ||= "http://localhost:3000";
for (const step of ["build", "start"]) {
  const { status } = spawnSync(`pnpm --filter @kyro/web ${step}`, {
    env,
    shell: true,
    stdio: "inherit",
  });
  if (status) process.exit(status);
}
