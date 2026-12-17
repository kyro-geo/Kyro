import { expect, test } from "vitest";

import { enabledFrom, isProvider } from "@/lib/providers";

test("shows only the sign-ins the service has switched on", () => {
  expect(enabledFrom({ external: { google: false, github: true, email: true } })).toEqual([
    "github",
  ]);
  expect(enabledFrom({ external: { google: true, github: true } })).toEqual(["google", "github"]);
});

test("an odd answer shows none", () => {
  for (const answer of [null, "x", {}, { external: null }, { external: { google: "true" } }])
    expect(enabledFrom(answer)).toEqual([]);
});

test("only Google and GitHub can be asked for", () => {
  expect(isProvider("github")).toBe(true);
  for (const value of ["GitHub", "azure", "", null, undefined, 1])
    expect(isProvider(value)).toBe(false);
});
