import { readFileSync } from "node:fs";
import { join } from "node:path";

import { expect, test } from "vitest";

const css = readFileSync(join(import.meta.dirname, "../app/tokens.css"), "utf8");

function tokens(selector: string): Record<string, string> {
  const start = css.indexOf(selector);
  expect(start, `${selector} exists`).toBeGreaterThanOrEqual(0);
  const block = css.slice(css.indexOf("{", start), css.indexOf("}", start));
  return Object.fromEntries(
    [...block.matchAll(/(--[\w-]+):\s*(#\w+);/g)].map((match) => [match[1], match[2]]),
  );
}

function luminance(hex: string): number {
  const channels = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255);
  const [r = 0, g = 0, b = 0] = channels.map((c) =>
    c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4,
  );
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrast(a = "", b = ""): number {
  const [light = 0, dark = 0] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (light + 0.05) / (dark + 0.05);
}

const light = tokens(":root {");
const dark = tokens(':root[data-theme="dark"]');

test("both dark blocks and the light block define the same tokens", () => {
  expect(tokens(':root:not([data-theme="light"])')).toEqual(dark);
  expect(Object.keys(dark)).toEqual(Object.keys(light));
});

test.each([
  ["light", light],
  ["dark", dark],
])("text is readable in the %s theme (WCAG AA)", (_, theme) => {
  for (const [text, surface] of [
    ["text", "background"],
    ["muted", "background"],
    ["muted", "surface"],
    ["accent", "surface"],
    ["button-text", "button"],
    ["success", "success-soft"],
    ["warning", "warning-soft"],
    ["error", "error-soft"],
    ["generate-text", "generate"],
    ["accent", "background"],
    ["accent", "accent-soft"],
    ["text", "subtle"],
    ["muted", "subtle"],
  ]) {
    const ratio = contrast(theme[`--color-${text}`], theme[`--color-${surface}`]);
    expect(ratio, `${text} on ${surface}`).toBeGreaterThanOrEqual(4.5);
  }
});
