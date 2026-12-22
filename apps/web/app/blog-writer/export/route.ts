import { type NextRequest } from "next/server";

import { download } from "@/lib/api";

const UUID = /^[0-9a-f-]{36}$/;
const FORMATS = new Set(["md", "html", "txt", "docx"]);

/** GET /blog-writer/export?brand=&draft=&format=: the article as a file. Kyro never publishes it. */
export async function GET(request: NextRequest) {
  const query = request.nextUrl.searchParams;
  const brand = query.get("brand") ?? "";
  const draft = query.get("draft") ?? "";
  const format = query.get("format") ?? "";
  if (!UUID.test(brand) || !UUID.test(draft) || !FORMATS.has(format))
    return new Response("Not found.", { status: 404 });
  return download(`/brands/${brand}/blog/drafts/${draft}/export?format=${format}`);
}
