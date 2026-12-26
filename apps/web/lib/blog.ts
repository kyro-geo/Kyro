/**
 * Blog Writer helpers for the editor and its side panel (FR-5.3, FR-5.5). The API decides every
 * check, verdict and number; these only show the owner's own text while they type.
 */

export const PLACEHOLDER = /\[ADD [A-Z ]+\]/g;

export type Inline = { text: string; mark: boolean };
export type Block =
  | { kind: "heading"; level: 1 | 2 | 3; text: Inline[] }
  | { kind: "paragraph" | "quote"; text: Inline[] }
  | { kind: "list"; ordered: boolean; items: Inline[][] }
  | { kind: "code"; text: string };

const LINK = /!?\[([^\]]*)\]\([^)]*\)/g;
const MARKS = /\*\*|__|`|(?<![\w*])\*(?!\s)|(?<!\s)\*(?![\w*])/g;
const ORDERED = /^\d+[.)]\s+/;

/** The words a reader sees, with placeholders marked so the owner replaces them. */
export function inline(raw: string): Inline[] {
  const text = raw.replace(LINK, "$1").replace(MARKS, "");
  const parts: Inline[] = [];
  let last = 0;
  for (const found of text.matchAll(PLACEHOLDER)) {
    const at = found.index ?? 0;
    if (at > last) parts.push({ text: text.slice(last, at), mark: false });
    parts.push({ text: found[0], mark: true });
    last = at + found[0].length;
  }
  if (last < text.length) parts.push({ text: text.slice(last), mark: false });
  return parts;
}

/**
 * The preview: a fixed subset of Markdown (headings, paragraphs, lists, quotes, code blocks). It
 * returns data, never HTML, so nothing the owner pastes can run in the page.
 */
export function blocks(body: string): Block[] {
  const lines = body.replace(/\r\n/g, "\n").split("\n");
  const at = (i: number) => (lines[i] ?? "").trim();
  const out: Block[] = [];
  for (let i = 0; i < lines.length; i++) {
    const line = at(i);
    if (!line) continue;
    if (line.startsWith("```")) {
      const code: string[] = [];
      for (i++; i < lines.length && !at(i).startsWith("```"); i++) code.push(lines[i] ?? "");
      out.push({ kind: "code", text: code.join("\n") });
    } else if (line.startsWith("#")) {
      const level = Math.min(line.length - line.replace(/^#+/, "").length, 3) as 1 | 2 | 3;
      out.push({ kind: "heading", level, text: inline(line.replace(/^#+/, "").trim()) });
    } else if (/^[-*+]\s/.test(line) || ORDERED.test(line)) {
      const ordered = ORDERED.test(line);
      const items: Inline[][] = [];
      for (; i < lines.length; i++) {
        const item = at(i);
        if (ordered ? !ORDERED.test(item) : !/^[-*+]\s/.test(item)) break;
        items.push(inline(ordered ? item.replace(ORDERED, "") : item.slice(2)));
      }
      i--;
      out.push({ kind: "list", ordered, items });
    } else if (line.startsWith(">")) {
      out.push({ kind: "quote", text: inline(line.replace(/^>+/, "").trim()) });
    } else {
      out.push({ kind: "paragraph", text: inline(line) });
    }
  }
  return out;
}

/** Words outside code blocks, for the counter. Works for Urdu script too (spaces separate). */
export function words(body: string): number {
  const text = body.replace(/```[\s\S]*?```/g, " ").replace(/[#>*_`[\]()-]/g, " ");
  return text.split(/\s+/).filter(Boolean).length;
}

export function placeholders(text: string): number {
  return [...text.matchAll(PLACEHOLDER)].length;
}

/** Toolbar marks: wraps the selection, or starts the line, in a textarea's value. */
export type Mark =
  "h1" | "h2" | "h3" | "bold" | "italic" | "code" | "ul" | "ol" | "quote" | "block";

export function apply(
  value: string,
  start: number,
  end: number,
  mark: Mark,
): { value: string; start: number; end: number } {
  const selected = value.slice(start, end);
  const wrap = (before: string, after = before) => ({
    value: value.slice(0, start) + before + selected + after + value.slice(end),
    start: start + before.length,
    end: end + before.length,
  });
  const lineStart = value.lastIndexOf("\n", start - 1) + 1;
  const prefix = (text: string) => ({
    value: value.slice(0, lineStart) + text + value.slice(lineStart),
    start: start + text.length,
    end: end + text.length,
  });
  switch (mark) {
    case "bold":
      return wrap("**");
    case "italic":
      return wrap("*");
    case "code":
      return wrap("`");
    case "block":
      return wrap("\n```\n", "\n```\n");
    case "h1":
      return prefix("# ");
    case "h2":
      return prefix("## ");
    case "h3":
      return prefix("### ");
    case "ul":
      return prefix("- ");
    case "ol":
      return prefix("1. ");
    case "quote":
      return prefix("> ");
  }
}

export const VERDICTS: Record<string, { label: string; tag: string }> = {
  accepted: { label: "Supported", tag: "tag success" },
  placeholder: { label: "Placeholder", tag: "tag warning" },
  flagged: { label: "Check this", tag: "tag warning" },
  rejected: { label: "Left out", tag: "tag error" },
};

export const OBSERVED: Record<string, string> = {
  not_live: "Not found on your site yet",
  waiting: "Waiting for snapshots",
  no_visible_change: "No visible change yet",
  higher_after: "Higher after you published",
  lower_after: "Lower after you published",
};

export const FORMATS: Record<string, string> = {
  how_to: "How-to",
  listicle: "List",
  comparison: "Comparison",
  guide: "Guide",
};

export const LANGUAGES: Record<string, string> = {
  en: "English",
  "ur-Latn": "Roman Urdu",
  ur: "Urdu",
};

const SMALL = new Set(["for", "the", "in", "of", "a", "an", "and", "to"]);

/** The focus keyword and length checks under the search fields. They run as the owner types. */
export function seoChecks(seo: Record<string, string>, body: string) {
  const title = seo.meta_title ?? "";
  const description = seo.meta_description ?? "";
  const first = blocks(body).find((block) => block.kind === "paragraph");
  const opening = first?.kind === "paragraph" ? first.text.map((part) => part.text).join("") : "";
  const wanted = (seo.focus_keyword ?? "")
    .toLowerCase()
    .split(/\s+/)
    .filter((word) => word && !SMALL.has(word));
  const has = (text: string) =>
    wanted.length > 0 && wanted.every((word) => text.toLowerCase().includes(word));
  return [
    { label: "Focus keyword in title", passed: has(title) },
    { label: "Focus keyword in slug", passed: has((seo.slug ?? "").replace(/-/g, " ")) },
    { label: "Focus keyword in meta description", passed: has(description) },
    { label: "Focus keyword in first paragraph", passed: has(opening) },
    { label: "Title within 60 characters", passed: title.length > 0 && title.length <= 60 },
    {
      label: "Description within 160 characters",
      passed: description.length > 0 && description.length <= 160,
    },
  ];
}
