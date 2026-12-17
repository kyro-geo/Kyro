import { expect, test } from "vitest";

import { lockFor, type PlanFeatures } from "@/lib/locks";

const plans: PlanFeatures[] = [
  { id: "free", name: "Free", rank: 0, features: { google_data: false, ai_queries: "snapshot" } },
  { id: "starter", name: "Starter", rank: 1, features: { google_data: true, page_builder: false } },
  { id: "pro", name: "Pro", rank: 2, features: { google_data: true, page_builder: true } },
];

test("an included feature has no lock", () => {
  expect(lockFor(plans, { google_data: true }, "google_data")).toBeNull();
});

test("a locked feature names the cheapest plan that has it", () => {
  expect(lockFor(plans, { google_data: false }, "google_data")).toEqual({
    id: "starter",
    name: "Starter",
  });
  expect(lockFor(plans, { page_builder: false }, "page_builder")?.name).toBe("Pro");
});

test("a partial feature counts as included", () => {
  expect(lockFor(plans, { ai_queries: "snapshot" }, "ai_queries")).toBeNull();
});

test("a feature no plan has is locked without naming a plan", () => {
  expect(lockFor(plans, {}, "white_label")).toEqual({ id: null, name: null });
});
