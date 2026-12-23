"use server";

import { cookies } from "next/headers";
import { redirect } from "next/navigation";

import { api, type Brand } from "@/lib/api";
import { BRAND_COOKIE } from "@/lib/brand";

export type BrandState = { error?: string };

const YEAR = 60 * 60 * 24 * 365;

export async function rememberBrand(id: string): Promise<void> {
  (await cookies()).set(BRAND_COOKIE, id, {
    httpOnly: true,
    sameSite: "lax",
    secure: (process.env.SITE_URL ?? "").startsWith("https://"),
    path: "/",
    maxAge: YEAR,
  });
}

/** The switcher (S-17). Only an id the account owns is remembered. */
export async function switchBrand(form: FormData): Promise<void> {
  const id = String(form.get("brand") ?? "");
  const brands = await api<Brand[]>("GET", "/brands");
  const brand = brands.ok ? brands.data.find((b) => b.id === id) : undefined;
  if (brand) await rememberBrand(brand.id);
  redirect(brand?.status === "setup" ? "/setup" : "/dashboard");
}

/** Settings > Brands: delete after typing the domain (FR-10.13). The server checks it again. */
export async function deleteBrand(_: BrandState, form: FormData): Promise<BrandState> {
  const id = String(form.get("brand") ?? "");
  const reply = await api<null>("POST", `/brands/${encodeURIComponent(id)}/delete`, {
    domain: String(form.get("domain") ?? "").trim(),
  });
  if (!reply.ok) return { error: reply.problem.message };
  (await cookies()).delete(BRAND_COOKIE);
  redirect("/settings?tab=brands&notice=brand-deleted");
}
