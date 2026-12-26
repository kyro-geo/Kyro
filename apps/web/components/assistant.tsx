"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import type { AssistantReply } from "@/lib/api";

import { askAssistant } from "./assistant-actions";
import styles from "./assistant.module.css";
import { Icon } from "./icon";

type Line = { from: "you" | "kyro"; text: string; link?: AssistantReply["link"] };

const CHIPS = [
  "What should I fix first?",
  "Explain my score",
  "Did my changes work?",
  "How many credits are left?",
];
const EARLIER = 3; // As many earlier questions as the API takes.

/**
 * The assistant (FR-8.5, S-14). Everything it says comes from the API, which answers only from the
 * owner's measured data; the text is shown as plain text. Nothing is kept after the page closes.
 */
export function Assistant({
  brand,
  screen,
  left: leftAtStart,
}: {
  brand: string;
  screen: string;
  left: number | null;
}) {
  const [open, setOpen] = useState(false);
  const [lines, setLines] = useState<Line[]>([]);
  const [busy, setBusy] = useState(false);
  const [left, setLeft] = useState(leftAtStart);
  const [text, setText] = useState("");
  const input = useRef<HTMLInputElement>(null);
  const opener = useRef<HTMLButtonElement>(null);
  const list = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (open) input.current?.focus();
  }, [open]);
  useEffect(() => {
    if (list.current) list.current.scrollTop = list.current.scrollHeight;
  }, [lines, busy]);

  async function ask(question: string) {
    const message = question.trim();
    if (message.length < 2 || busy) return;
    const earlier = lines
      .filter((line) => line.from === "you")
      .slice(-EARLIER)
      .map((line) => line.text);
    setText("");
    input.current?.focus(); // A pressed button is switched off while Kyro reads.
    setBusy(true);
    setLines((now) => [...now, { from: "you", text: message }]);
    let said: Line;
    try {
      const reply = await askAssistant(brand, screen, message, earlier);
      if (reply.ok) setLeft(reply.left);
      said = reply.ok
        ? { from: "kyro", text: reply.answer, link: reply.link }
        : { from: "kyro", text: reply.message, link: { title: "Ask the team", href: "/help" } };
    } catch {
      said = { from: "kyro", text: "Kyro could not be reached. Try again in a moment." };
    }
    setLines((now) => [...now, said]);
    setBusy(false);
  }

  function close() {
    setOpen(false);
    opener.current?.focus();
  }

  return (
    <>
      <button
        ref={opener}
        type="button"
        className={styles.open}
        aria-label={open ? "Close Kyro assistant" : "Open Kyro assistant"}
        aria-expanded={open}
        onClick={() => (open ? close() : setOpen(true))}
      >
        <Icon name={open ? "close" : "queries"} size={24} />
      </button>
      {open && (
        <div
          className={styles.panel}
          role="dialog"
          aria-label="Kyro assistant"
          onKeyDown={(event) => event.key === "Escape" && close()}
        >
          <div className={styles.head}>
            <strong>Kyro assistant</strong>
            <small>Answers from your measured data</small>
          </div>
          <div ref={list} className={styles.lines} role="log" aria-label="Messages" tabIndex={0}>
            <p className={styles.kyro}>
              Hi, I’m the Kyro assistant. Ask me about your score, fixes and usage.
            </p>
            {lines.map((line, n) => (
              <div key={n} className={line.from === "you" ? styles.you : styles.kyro}>
                <span className="hidden-text">{line.from === "you" ? "You: " : "Kyro: "}</span>
                {line.text}
                {line.link && (
                  <a href={line.link.href}>
                    {line.link.title} <span aria-hidden="true">→</span>
                  </a>
                )}
              </div>
            ))}
            {busy && <p className={styles.kyro}>Reading your data…</p>}
          </div>
          <div className={styles.chips}>
            {CHIPS.map((chip) => (
              <button key={chip} type="button" disabled={busy} onClick={() => ask(chip)}>
                {chip}
              </button>
            ))}
            <Link href="/help">Talk to a person</Link>
          </div>
          <form
            className={styles.form}
            onSubmit={(event) => {
              event.preventDefault();
              void ask(text);
            }}
          >
            <input
              ref={input}
              value={text}
              onChange={(event) => setText(event.target.value)}
              maxLength={1000}
              autoComplete="off"
              placeholder="Ask about your score, fixes, usage…"
              aria-label="Ask the Kyro assistant"
            />
            <button type="submit" disabled={busy || text.trim().length < 2}>
              Send
            </button>
          </form>
          <p className={styles.foot}>
            Uses your measured data only. Never publishes anything for you.
            {left !== null && ` ${left} ${left === 1 ? "message" : "messages"} left today.`}
          </p>
        </div>
      )}
    </>
  );
}
