import { expect, test, vi } from "vitest";

import { passwordStrength } from "@/app/(auth)/auth-form";

vi.mock("@/app/(auth)/actions", () => ({}));

test("the strength hint never calls a short password more than too short", () => {
  expect(passwordStrength("")).toBe(0);
  expect(passwordStrength("Aa1!Aa1!")).toBe(1);
  expect(passwordStrength("aaaaaaaaaa")).toBe(2);
  expect(passwordStrength("abcdefgh12")).toBe(3);
  expect(passwordStrength("Abcdefgh12!")).toBe(4);
});
