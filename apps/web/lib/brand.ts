import "server-only";

import { cookies } from "next/headers";

import type { Brand } from "@/lib/api";

/** The cookie that remembers which brand the switcher chose (FR-10.13). It holds only an id: the
 * API decides what the account may see, so a forged id shows nothing. */
export const BRAND_COOKIE = "kyro_brand";

/** The chosen brand when it is still one of the account's, else the first. */
export async function chooseBrand<T extends Pick<Brand, "id">>(
  brands: T[],
): Promise<T | undefined> {
  const chosen = (await cookies()).get(BRAND_COOKIE)?.value;
  return brands.find((brand) => brand.id === chosen) ?? brands[0];
}
