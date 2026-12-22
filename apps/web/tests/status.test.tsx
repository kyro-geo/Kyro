import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import { ServiceStatus } from "@/app/status/service-status";
import { getReadiness } from "@/lib/api";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const rows = () => screen.getAllByRole("listitem").map((row) => row.textContent);

test("shows which service is down", () => {
  render(
    <ServiceStatus readiness={{ status: "unavailable", database: "unavailable", redis: "ok" }} />,
  );
  expect(rows()).toEqual(["APIConnected", "DatabaseNot reachable", "Job queueConnected"]);
});

test("shows nothing as connected when the API does not answer", () => {
  render(<ServiceStatus readiness={null} />);
  expect(rows().every((row) => row?.endsWith("Not reachable"))).toBe(true);
});

test("reads the body of a 503, which names the failing service", async () => {
  const body = { status: "unavailable", database: "unavailable", redis: "ok" };
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json(body, { status: 503 })));
  expect(await getReadiness()).toEqual(body);
});

test("treats errors as not reachable", async () => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("fetch failed")));
  expect(await getReadiness()).toBeNull();
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("oops", { status: 500 })));
  expect(await getReadiness()).toBeNull();
});
