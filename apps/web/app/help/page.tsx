import type { Metadata } from "next";

import { preloadShell, Shell } from "@/components/shell";
import { api, type Brand, type SupportTicket } from "@/lib/api";
import { chooseBrand } from "@/lib/brand";

import { HelpView } from "./view";

export const metadata: Metadata = { title: "Help · Kyro" };

export default async function HelpPage() {
  preloadShell();
  const [brands, tickets] = await Promise.all([
    api<Brand[]>("GET", "/brands"),
    api<SupportTicket[]>("GET", "/support/tickets"),
  ]);
  const brand = brands.ok ? await chooseBrand(brands.data) : undefined;
  return (
    <Shell brand={brand} current="help">
      <HelpView tickets={tickets.ok ? tickets.data : "error"} brand={brand?.id} />
    </Shell>
  );
}
