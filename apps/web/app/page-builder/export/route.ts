import { type NextRequest } from "next/server";

import { download } from "@/lib/api";

const UUID = /^[0-9a-f-]{36}$/;

/** GET /page-builder/export?brand=&batch=: the batch as one ZIP. Kyro never publishes it. */
export async function GET(request: NextRequest) {
  const query = request.nextUrl.searchParams;
  const brand = query.get("brand") ?? "";
  const batch = query.get("batch") ?? "";
  if (!UUID.test(brand) || !UUID.test(batch)) return new Response("Not found.", { status: 404 });
  return download(`/brands/${brand}/page-builder/batches/${batch}/export`);
}
