import type { PageBatch } from "@/lib/api";

/** Page Builder rows: a table on screen, CSV for the API. */
export type Row = Record<string, string>;

const LABELS: Record<string, string> = {
  facts: "Unique facts",
  serves_place: "We serve this place",
};
export const labelOf = (column: string) =>
  LABELS[column] ?? `${column.charAt(0).toUpperCase()}${column.slice(1).replace(/_/g, " ")}`;

export const emptyRow = (columns: string[]): Row =>
  Object.fromEntries(columns.map((column) => [column, column === "serves_place" ? "yes" : ""]));

export const rowsOf = (batch: PageBatch, columns: string[]): Row[] =>
  batch.rows.map((row) => ({
    ...emptyRow(columns),
    ...row.values,
    facts: row.facts.join("; "),
    ...(columns.includes("serves_place") && { serves_place: row.serves_place ? "yes" : "no" }),
  }));

const cell = (value: string) => (/[",\n\r]/.test(value) ? `"${value.replace(/"/g, '""')}"` : value);
export const toCsv = (columns: string[], rows: Row[]) =>
  `${[columns, ...rows.map((row) => columns.map((column) => row[column] ?? ""))]
    .map((line) => line.map(cell).join(","))
    .join("\n")}\n`;

/** Null when the header row does not hold the template's columns. */
export function fromCsv(text: string, columns: string[]): Row[] | null {
  const lines: string[][] = [[""]];
  let quoted = false;
  const source = text.replace(/^\ufeff/, "").replace(/\r\n?/g, "\n");
  for (let i = 0; i < source.length; i++) {
    const char = source[i]!;
    const line = lines[lines.length - 1]!;
    if (quoted && char === '"' && source[i + 1] === '"') {
      line[line.length - 1] += '"';
      i++;
    } else if (char === '"') quoted = !quoted;
    else if (char === "," && !quoted) line.push("");
    else if (char === "\n" && !quoted) lines.push([""]);
    else line[line.length - 1] += char;
  }
  const [head = [], ...rest] = lines;
  const places = columns.map((column) =>
    head.findIndex((name) => name.trim().toLowerCase() === column),
  );
  if (places[0] === -1 || places[columns.indexOf("facts")] === -1) return null;
  return rest
    .filter((line) => line.some((value) => value.trim()))
    .map((line) =>
      Object.fromEntries(columns.map((column, i) => [column, (line[places[i]!] ?? "").trim()])),
    );
}
