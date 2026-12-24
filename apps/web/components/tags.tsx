/** Priority and status as the prototype colours them. The word always says it, not only the colour. */
const PRIORITY: Record<string, string> = { high: "tag error", medium: "tag warning", low: "tag" };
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
