import { readFileSync } from "node:fs";

import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";

import { FirstQuestions, TEMPLATES } from "@/app/(public)/first-questions";

afterEach(cleanup);

test("the questions are the ones that the API asks first", () => {
  const source = readFileSync("../api/kyro_api/measure/questions.py", "utf8");
  const block = source.slice(source.indexOf("_TEMPLATES = ("), source.indexOf("_SERVICE = ("));
  const asked = [...block.matchAll(/"([^"]*\{what\}[^"]*)"/g)].map((match) => match[1]);
  expect(asked.slice(0, TEMPLATES.length)).toEqual(TEMPLATES);
});

test("the questions follow the trade and the city", () => {
  render(<FirstQuestions>{null}</FirstQuestions>);
  expect(screen.getByText("What are the best dentists in Lahore?")).toBeDefined();
  fireEvent.click(screen.getByLabelText("accountants"));
  fireEvent.click(screen.getByLabelText("Karachi"));
  expect(screen.getByText("Can you recommend accountants in Karachi?")).toBeDefined();
  expect(screen.queryByText(/dentists in/)).toBeNull();
});
