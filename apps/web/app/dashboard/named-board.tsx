"use client";

import { useState } from "react";

import { Icon } from "@/components/icon";
import type { Result } from "@/lib/api";
import { dateTime, questionError } from "@/lib/words";

import styles from "./dashboard.module.css";

export type Engine = { id: string; name: string };

/** One word per cell. The sign in the cell says the same (BR-42: a missing answer is not "no"). */
function outcome(result: Result | undefined): { word: string; tone: "yes" | "no" | "none" } {
  if (!result) return { word: "Not asked", tone: "none" };
  if (result.status === "failed") return { word: "No answer", tone: "none" };
  if (result.status !== "succeeded") return { word: "Waiting", tone: "none" };
  if (!result.read) return { word: result.error_code ? "Not read" : "Reading", tone: "none" };
  if (!result.mentioned) return { word: "Not named", tone: "no" };
  return { word: `Named, position ${result.rank}`, tone: "yes" };
}

/**
 * Every question by every engine. A raised tile is an answer that names the business; pressing a
 * tile shows that answer and its sources below the board.
 */
export function NamedBoard({ results, engines }: { results: Result[]; engines: Engine[] }) {
  const questions = [...new Map(results.map((r) => [r.prompt_id, r])).values()];
  const cell = (prompt: string, engine: string) =>
    results.find((r) => r.prompt_id === prompt && r.engine === engine);
  const [chosen, choose] = useState(() => {
    const first = results.find((r) => r.answer && r.mentioned) ?? results.find((r) => r.answer);
    return first ? { prompt: first.prompt_id, engine: first.engine } : null;
  });
  const open = chosen && cell(chosen.prompt, chosen.engine);
  const name = engines.find((e) => e.id === chosen?.engine)?.name ?? "The engine";
  return (
    <>
      <table className={styles.board}>
        <thead>
          <tr>
            <th scope="col">Question</th>
            {engines.map((e) => {
              const read = results.filter((r) => r.engine === e.id && r.read);
              return (
                <th scope="col" key={e.id}>
                  <span>{e.name}</span>
                  <small>
                    {read.length
                      ? `${read.filter((r) => r.mentioned).length} of ${read.length}`
                      : "Not measured"}
                  </small>
                </th>
              );
            })}
          </tr>
        </thead>
        <tbody>
          {questions.map((q) => (
            <tr key={q.prompt_id}>
              <th scope="row">
                {q.question} {q.is_branded && <span className="tag">Contains your name</span>}
              </th>
              {engines.map((e) => {
                const result = cell(q.prompt_id, e.id);
                const { word, tone } = outcome(result);
                const on = chosen?.prompt === q.prompt_id && chosen.engine === e.id;
                return (
                  <td key={e.id}>
                    <button
                      type="button"
                      className={`tile ${tone}`}
                      aria-label={`${e.name}: ${word}`}
                      aria-pressed={on}
                      title={word}
                      disabled={!result}
                      onClick={() => choose({ prompt: q.prompt_id, engine: e.id })}
                    >
                      {tone !== "none" && <Icon name={tone === "yes" ? "results" : "gap"} />}
                    </button>
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
      {open && (
        <div className={styles.said} aria-live="polite">
          <h3>{open.question}</h3>
          <p className="muted">
            {name}: {outcome(open).word}
            {open.answered_at && ` · ${dateTime(open.answered_at)}`}
            {open.answer && " · written by AI"}
          </p>
          {open.answer ? (
            <>
              {/* Plain text: nothing in an answer is drawn as HTML or run. */}
              <div
                className={styles.answer}
                dir="auto"
                tabIndex={0}
                role="group"
                aria-label="Answer"
              >
                {open.answer}
              </div>
              {open.sources.length ? (
                <details>
                  <summary>Sources ({open.sources.length})</summary>
                  <ol className={styles.sources}>
                    {open.sources.map((source) => (
                      <li key={source.url}>
                        <a href={source.url} target="_blank" rel="noopener noreferrer nofollow">
                          {source.title || source.domain}
                        </a>{" "}
                        <span className="muted">{source.domain}</span>{" "}
                        {source.is_own && <span className="tag success">Your website</span>}
                      </li>
                    ))}
                  </ol>
                </details>
              ) : (
                <p className="muted">{name} gave no sources for this answer.</p>
              )}
            </>
          ) : (
            <p className="muted">
              {open.status === "failed" ? questionError(open.error_code) : "Not answered yet."}
            </p>
          )}
        </div>
      )}
    </>
  );
}
