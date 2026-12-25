/** Priority and status as the prototype colours them. The word always says it, not only the colour. */
const PRIORITY: Record<string, string> = { high: "tag error", medium: "tag warning", low: "tag" };
/** High before medium before low, for a sort by priority. */
export const PRIORITY_ORDER: Record<string, number> = { high: 0, medium: 1, low: 2 };
const STATUS: Record<string, string> = {
  open: "tag warning",
  in_progress: "tag",
  done: "tag success",
  verified: "tag success",
};

const sentence = (word: string) => {
  const text = word.replaceAll("_", " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
};

export function PriorityTag({ priority }: { priority: string }) {
  return <span className={PRIORITY[priority] ?? "tag"}>{sentence(priority)}</span>;
}

export function StatusTag({ status }: { status: string }) {
  return <span className={STATUS[status] ?? "tag"}>{sentence(status)}</span>;
}
