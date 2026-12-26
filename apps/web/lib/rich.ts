/**
 * The article editor shows formatted text and stores Markdown (FR-5.5). These two functions turn
 * one into the other. Nodes are made one by one from text, never from HTML, so nothing the owner
 * writes or pastes can run in the page (SEC-6).
 */

const SPAN =
  /!\[([^\]]*)\]\(([^)\s]+)\)|\[([^\]]+)\]\(([^)\s]+)\)|\*\*(.+?)\*\*|`([^`]+)`|\*(.+?)\*/g;
const ORDERED = /^\d+[.)]\s+/;
const BULLET = /^[-*+]\s+/;
const BLOCK = /^(H[1-6]|P|DIV|UL|OL|BLOCKQUOTE|PRE)$/;

/** Web addresses, email links and paths on the owner's own site. Anything else is left out. */
export const safeLink = (raw: string): string | null => {
  const url = raw.trim();
  return /^(https?:\/\/|mailto:|\/(?!\/))[^\s()]+$/i.test(url) ? url : null;
};

function make(tag: string, text?: string): HTMLElement {
  const node = document.createElement(tag);
  if (text) spans(node, text);
  return node;
}

function spans(parent: HTMLElement, text: string): void {
  let last = 0;
  for (const found of text.matchAll(SPAN)) {
    parent.append(text.slice(last, found.index));
    last = found.index + found[0].length;
    const [whole, alt, src, label, href, bold, code, italic] = found;
    const url = safeLink(src ?? href ?? "");
    if ((src || href) && !url) parent.append(whole);
    else if (src) {
      const image = document.createElement("img");
      image.alt = alt ?? "";
      image.src = url!;
      parent.append(image);
    } else if (href) {
      const link = make("a", label);
      link.setAttribute("href", url!);
      parent.append(link);
    } else if (bold) parent.append(make("strong", bold));
    else if (code) {
      const node = document.createElement("code");
      node.textContent = code;
      parent.append(node);
    } else parent.append(make("em", italic));
  }
  parent.append(text.slice(last));
}

/** Markdown to nodes: headings, paragraphs, lists, quotes and code blocks. */
export function toNodes(markdown: string): HTMLElement[] {
  const lines = markdown.replace(/\r\n/g, "\n").split("\n");
  const out: HTMLElement[] = [];
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i]!.trim();
    if (!line) continue;
    if (line.startsWith("```")) {
      const code: string[] = [];
      for (i++; i < lines.length && !lines[i]!.trim().startsWith("```"); i++) code.push(lines[i]!);
      const pre = document.createElement("pre");
      pre.textContent = code.join("\n");
      out.push(pre);
    } else if (/^#{1,6}\s/.test(line)) {
      const level = Math.min(line.indexOf(" "), 3);
      out.push(make(`h${level}`, line.replace(/^#+\s+/, "")));
    } else if (BULLET.test(line) || ORDERED.test(line)) {
      const kind = ORDERED.test(line) ? ORDERED : BULLET;
      const list = document.createElement(kind === ORDERED ? "ol" : "ul");
      for (; i < lines.length && kind.test(lines[i]!.trim()); i++)
        list.append(make("li", lines[i]!.trim().replace(kind, "")));
      i--;
      out.push(list);
    } else if (line.startsWith(">")) out.push(make("blockquote", line.replace(/^>+\s*/, "")));
    else out.push(make("p", line));
  }
  if (!out.length) {
    const empty = document.createElement("p");
    empty.append(document.createElement("br"));
    out.push(empty);
  }
  return out;
}

function inline(node: Node): string {
  if (node.nodeType === Node.TEXT_NODE) return (node.textContent ?? "").replace(/\u00a0/g, " ");
  if (!(node instanceof HTMLElement)) return "";
  const inner = [...node.childNodes].map(inline).join("");
  const wrap = (mark: string) => (inner.trim() ? `${mark}${inner.trim()}${mark}` : inner);
  switch (node.tagName) {
    case "BR":
      return "\n";
    case "B":
    case "STRONG":
      return wrap("**");
    case "I":
    case "EM":
      return wrap("*");
    case "CODE":
      return wrap("`");
    case "A": {
      const url = safeLink(node.getAttribute("href") ?? "");
      return url && inner.trim() ? `[${inner.trim()}](${url})` : inner;
    }
    case "IMG": {
      const url = safeLink(node.getAttribute("src") ?? "");
      return url ? `![${node.getAttribute("alt") ?? ""}](${url})` : "";
    }
    default:
      return inner;
  }
}

/** What the editor holds, as Markdown. */
export function toMarkdown(root: HTMLElement): string {
  const out: string[] = [];
  const add = (text: string, before = "") => {
    const clean = text.trim();
    if (clean) out.push(before + clean);
  };
  let loose = "";
  const flush = () => {
    add(loose);
    loose = "";
  };
  for (const node of root.childNodes) {
    const tag = node instanceof HTMLElement ? node.tagName : "";
    if (!BLOCK.test(tag)) {
      loose += inline(node);
      continue;
    }
    flush();
    const block = node as HTMLElement;
    if (/^H\d$/.test(tag))
      add((block.textContent ?? "").replace(/\s+/g, " "), `${"#".repeat(Math.min(+tag[1]!, 3))} `);
    else if (tag === "UL" || tag === "OL") {
      const items = [...block.children]
        .map((item) =>
          inline(item)
            .replace(/\s*\n\s*/g, " ")
            .trim(),
        )
        .filter(Boolean);
      add(items.map((item, i) => `${tag === "UL" ? "-" : `${i + 1}.`} ${item}`).join("\n"));
    } else if (tag === "PRE") {
      const code = [...block.childNodes].map((n) => (n.nodeName === "BR" ? "\n" : n.textContent));
      if (code.join("").trim()) out.push(`\`\`\`\n${code.join("").replace(/\n$/, "")}\n\`\`\``);
    } else if ([...block.children].some((child) => BLOCK.test(child.tagName)))
      add(toMarkdown(block));
    else if (tag === "BLOCKQUOTE") add(inline(block).replace(/\s*\n\s*/g, " "), "> ");
    else add(inline(block));
  }
  flush();
  return out.join("\n\n");
}
