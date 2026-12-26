import Link from "next/link";
import { switchBrand } from "@/app/brands/actions";
import type { Brand, BrandOverview } from "@/lib/api";
import { place } from "@/lib/words";

import styles from "./shell.module.css";
import { Icon } from "./icon";

/** The header's brand menu (S-17, FR-10.13): brands, "+ Add brand" while slots remain, otherwise
 * locked with the plan that has more, and "Manage brands". Everything comes from the server. */
export function BrandSwitcher({
  brand,
  overview,
  planName,
}: {
  brand: Brand;
  overview: BrandOverview;
  planName: string;
}) {
  const live = overview.brands.filter((b) => b.status !== "archived");
  const { used, limit } = overview.brand_slots;
  const left = limit === null ? null : limit - used;
  return (
    <details className={styles.switcher} data-menu>
      <summary>
        <strong>{brand.name ?? brand.domain}</strong> <span aria-hidden="true">▾</span>
        <small>{place(brand.city, brand.country) || brand.domain}</small>
      </summary>
      <div className={styles.menu}>
        <p className="muted">
          Brands · {used}
          {limit !== null && ` of ${limit}`}
        </p>
        {live.map((b) => (
          <form key={b.id} action={switchBrand}>
            <input type="hidden" name="brand" value={b.id} />
            <button type="submit" aria-current={b.id === brand.id ? "true" : undefined}>
              <b>{b.name ?? b.domain}</b>
              <small>
                {b.measured
                  ? b.domain
                  : b.status === "setup"
                    ? "Setting up"
                    : "First measurement in progress"}
              </small>
            </button>
          </form>
        ))}
        <hr />
        {left === null || left > 0 ? (
          <Link href="/setup?step=website&add=1">
            <b>+ Add brand</b>
            {left !== null && (
              <small>
                {left} left on {planName}
              </small>
            )}
          </Link>
        ) : (
          <Link href="/settings?tab=billing">
            <b>
              <Icon name="lock" size={15} /> Add brand
            </b>
            <small>
              {limit === 1
                ? "More client brands on a bigger plan"
                : `All ${limit} brands are in use. Delete one to add another.`}
            </small>
          </Link>
        )}
        <Link href="/settings?tab=brands">
          <b>Manage brands</b>
        </Link>
      </div>
    </details>
  );
}
