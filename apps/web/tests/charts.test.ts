import { expect, test, vi } from "vitest";

import { axisSteps } from "@/app/dashboard/google";

vi.mock("@/components/locks", () => ({}));

test("the axis uses round steps and always covers the highest value", () => {
  expect(axisSteps(1)).toEqual([0, 1]);
  expect(axisSteps(5)).toEqual([0, 1, 2, 3, 4, 5]);
  expect(axisSteps(94)).toEqual([0, 20, 40, 60, 80, 100]);
  for (const top of [3, 7, 14, 360, 1234]) {
    const steps = axisSteps(top);
    expect(steps.at(-1)).toBeGreaterThanOrEqual(top);
    expect(steps.length).toBeLessThanOrEqual(6);
  }
});
