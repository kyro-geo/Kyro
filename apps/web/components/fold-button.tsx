"use client";

import { Icon } from "./icon";

/** Folds the side menu to its icons, or opens it again. shell.module.css reads data-menu. */
export function FoldButton({ className }: { className?: string }) {
  function change() {
    const root = document.documentElement;
    const folded = root.dataset.menu !== "folded";
    if (folded) root.dataset.menu = "folded";
    else delete root.dataset.menu;
    try {
      localStorage.setItem("menu", folded ? "folded" : "open");
    } catch {
      // Storage can be switched off. The choice then lasts until the page is closed.
    }
  }
  return (
    <button
      type="button"
      className={className}
      onClick={change}
      aria-label="Fold or open the side menu"
      title="Fold or open the side menu"
    >
      <Icon name="fold" />
    </button>
  );
}
