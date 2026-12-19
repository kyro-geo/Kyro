import { type NextRequest } from "next/server";

import { download } from "@/lib/api";

const UUID = /^[0-9a-f-]{36}$/;
const FORMATS = new Set(["txt", "html", "docx"]);

/** GET /improve/export?brand=&change=&format=: a change set as a file. Kyro never publishes it. */
export async function GET(request: NextRequest) {
  const query = request.nextUrl.searchParams;
  const brand = query.get("brand") ?? "";
  const change = query.get("change") ?? "";
  const format = query.get("format") ?? "";
  if (!UUID.test(brand) || !UUID.test(change) || !FORMATS.has(format))
    return new Response("Not found.", { status: 404 });
  return download(`/brands/${brand}/change-sets/${change}/export?format=${format}`);
}
