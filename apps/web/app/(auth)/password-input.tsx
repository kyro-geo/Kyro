"use client";

import { type ComponentProps, useState } from "react";

import { Icon } from "@/components/icon";

import styles from "./auth.module.css";

/** A password field with a button that shows what was typed. It starts hidden. */
export function PasswordInput(props: Omit<ComponentProps<"input">, "type">) {
  const [shown, setShown] = useState(false);
  return (
    <div className={styles.password}>
      <input
        {...props}
        type={shown ? "text" : "password"}
        autoCapitalize="none"
        autoCorrect="off"
        spellCheck={false}
      />
      <button type="button" onClick={() => setShown(!shown)}>
        <Icon name={shown ? "hide" : "show"} />
        <span className="hidden-text">{shown ? "Hide password" : "Show password"}</span>
      </button>
    </div>
  );
}
