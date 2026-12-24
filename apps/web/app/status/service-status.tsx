import type { Readiness } from "@/lib/api";

import styles from "./page.module.css";

export function ServiceStatus({ readiness }: { readiness: Readiness | null }) {
  const services = [
    { name: "API", ok: readiness !== null },
    { name: "Database", ok: readiness?.database === "ok" },
    { name: "Job queue", ok: readiness?.redis === "ok" },
  ];
  return (
    <ul className={styles.services} aria-label="Service status">
      {services.map(({ name, ok }) => (
        <li key={name}>
          <span>{name}</span>
          <span className={`tag ${ok ? "success" : "error"}`}>
            {ok ? "Connected" : "Not reachable"}
          </span>
        </li>
      ))}
    </ul>
  );
}
