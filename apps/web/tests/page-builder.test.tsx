import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { PageBuilderView } from "@/app/page-builder/view";
import type {
  Brand,
  PageBatch,
  PagePatterns,
  PagePreview,
  PageTemplate,
  PatternObservation,
} from "@/lib/api";
import { fromCsv, toCsv } from "@/lib/page-rows";

vi.mock("@/app/page-builder/actions", () => ({
  createTemplate: vi.fn(),
  saveTemplate: vi.fn(),
  createBatch: vi.fn(),
  generate: vi.fn(),
  confirmApplied: vi.fn(),
}));
afterEach(cleanup);

const B = "00000000-0000-0000-0000-00000000000b";
const T = "00000000-0000-0000-0000-00000000000a";
const brand = { id: B, name: "Example Plumbing", domain: "a.example" } as unknown as Brand;
const patterns: PagePatterns = {
  patterns: [
    {
      key: "pattern:plumber in {}",
      name: "plumber in {city}",
      variables: ["city"],
      location: true,
      prompts: ["plumber in Lahore", "plumber in Karachi", "plumber in Multan"],
      example: "plumber in Lahore",
      priority: "high",
      status: "open",
      why: ["3 questions follow this pattern."],
      existing_pages: 0,
      task_id: null,
      template_id: null,
    },
  ],
  can_build: true,
  single_location: false,
  data_as_of: "2026-12-20T10:00:00Z",
};
const template = {
  id: T,
  task_id: T,
  pattern: "plumber in {city}",
  variables: ["city"],
  location: true,
  body: {
    title: "Plumber in {{ city }}",
    facts_heading: "Working with clients in {{ city }}",
    sections: [{ heading: "How we work", text: "[DESCRIBE HOW YOU WORK WITH CLIENTS]" }],
    faq: true,
    faq_question: "Do you serve clients in {{ city }}?",
    meta_title: "Plumber in {{ city }} | {{ brand }}",
    hub_title: "All our city pages",
  },
  slug_pattern: "plumber-in-{city}",
  hub_path: "/",
  columns: ["city", "facts", "serves_place", "address", "phone"],
  status: "in_progress",
  detected_pages: 0,
  updated_at: "2026-12-20T10:00:00Z",
  latest_batch_id: null,
} as PageTemplate;
const batch = {
  id: "00000000-0000-0000-0000-0000000000c1",
  template_id: T,
  status: "checked",
  rows: [
    {
      position: 1,
      values: { city: "Lahore" },
      facts: ["Van based in Gulberg"],
      serves_place: true,
      validation: "ok",
      reason: null,
    },
    {
      position: 2,
      values: { city: "Sialkot" },
      facts: [],
      serves_place: true,
      validation: "rejected",
      reason: "No unique data: add at least one real fact for this page",
    },
  ],
  pages: [
    {
      id: "00000000-0000-0000-0000-0000000000d1",
      position: 1,
      slug: "plumber-in-lahore",
      title: "Plumber in Lahore",
      flagged: true,
      checks: {
        similarity: 0.9,
        most_similar: null,
        unique_share: 0.1,
        facts: 1,
        flags: ["similar", "few_facts"],
        slug_problem: null,
      },
      generated: false,
    },
  ],
  warning: "Many thin pages can harm your whole site.",
  thresholds: { similarity_max: 0.85, unique_share_min: 0.18, facts_min: 3 },
  estimate: {
    pages: 1,
    credits_per_page: 2,
    credits: 2,
    batch_limit: 20,
    within_limit: true,
    credits_left: 60,
  },
  created_at: "2026-12-20T10:00:00Z",
} as PageBatch;
const preview: PagePreview = {
  pages: [
    {
      slug: "plumber-in-lahore",
      url: "https://a.example/plumber-in-lahore/",
      title: "Plumber in Lahore",
      meta_title: "Plumber in Lahore | Example Plumbing with a title that runs far too long",
      meta_title_chars: 71,
      description: "Van based in Gulberg",
      description_chars: 20,
      opening: "Plumber in Lahore: Van based in Gulberg.",
      facts: ["Van based in Gulberg"],
      faq: [],
      schema_types: ["LocalBusiness"],
      flagged: false,
      placeholders: ["[DESCRIBE HOW YOU WORK WITH CLIENTS]"],
    },
  ],
  not_written: 0,
  meta_title_max: 60,
  description_max: 155,
  can_export: true,
  blocked: null,
};
const observed = {
  template_id: T,
  detected_at: "2026-12-10T10:00:00Z",
  live_pages: 1,
  questions: ["plumber in Lahore"],
  state: "waiting",
  weeks_after: 1,
  before: { answers: 10, mentioned: 1, rate: 0.1, low: 0.02, high: 0.4 },
  after: { answers: 10, mentioned: 2, rate: 0.2, low: 0.05, high: 0.5 },
  weekly: [],
  note: "Waiting for enough weekly snapshots.",
} as unknown as PatternObservation;

const view = (props: Partial<Parameters<typeof PageBuilderView>[0]> = {}) =>
  render(
    <PageBuilderView
      brand={brand}
      patterns={patterns}
      lock={null}
      exportLock={null}
      template={null}
      batch={null}
      job={null}
      preview={null}
      observed={null}
      {...props}
    />,
  );

describe("Page Builder", () => {
  it("warns about thin pages and lists the patterns with their source", () => {
    view();
    expect(screen.getByText(/near-identical pages can harm your whole site/)).toBeTruthy();
    expect(screen.getByText("plumber in {city}")).toBeTruthy();
    expect(screen.getByText(/Patterns need three or more similar prompts/)).toBeTruthy();
    expect(screen.getByRole("button", { name: "Create template" })).toBeTruthy();
  });

  it("locks the template on Starter and shows no steps", () => {
    view({ lock: { id: "pro", name: "Pro" }, template });
    expect(screen.getByRole("link", { name: /Create template\. Needs Pro\./ })).toBeTruthy();
    expect(screen.queryByText(/1 Template/)).toBeNull();
  });

  it("shows rejected rows, the estimate and the flagged checks before any credit", () => {
    view({ template, batch });
    expect(screen.getByText(/No unique data/)).toBeTruthy();
    expect(screen.getByText(/1 valid rows × 2 credits = 2/)).toBeTruthy();
    expect(screen.getByText(/batch limit: 20 pages/)).toBeTruthy();
    expect(screen.getByText("Too similar to another page, Too few unique facts")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Confirm and generate" })).toBeTruthy();
  });

  it("previews metadata with counters, placeholders and the download", () => {
    const { container } = view({ template, batch, preview, observed });
    expect(container.textContent).toContain("71/60");
    expect(screen.getAllByText("[DESCRIBE HOW YOU WORK WITH CLIENTS]").length).toBeGreaterThan(0);
    expect(screen.getByRole("link", { name: "Download ZIP" }).getAttribute("href")).toBe(
      `/page-builder/export?brand=${B}&batch=${batch.id}`,
    );
    expect(screen.getByText("Too early")).toBeTruthy();
    expect(screen.getByRole("button", { name: "I've published them" })).toBeTruthy();
    expect(container.textContent).not.toMatch(/\bcaused\b/);
  });

  it("refuses the download when two pages share an address", () => {
    view({
      template,
      batch,
      preview: { ...preview, can_export: false, blocked: "Two pages would take one address." },
    });
    expect(screen.getByText("Two pages would take one address.")).toBeTruthy();
    expect(screen.queryByRole("link", { name: "Download ZIP" })).toBeNull();
  });

  it("sends the table as CSV and reads an uploaded file back", () => {
    const columns = ["city", "facts"];
    const rows = [{ city: 'Lahore, "old" city', facts: "One; Two" }];
    expect(fromCsv(toCsv(columns, rows), columns)).toEqual(rows);
    expect(fromCsv("name,phone\na,b", columns)).toBeNull();
    const { container } = view({ template, batch });
    fireEvent.change(screen.getByLabelText("City, row 2"), { target: { value: "Multan" } });
    fireEvent.click(screen.getByRole("button", { name: "Add row" }));
    const csv = container.querySelector<HTMLInputElement>('input[name="csv"]')!.value;
    expect(csv.split("\n")).toEqual([
      "city,facts,serves_place,address,phone",
      "Lahore,Van based in Gulberg,yes,,",
      "Multan,,yes,,",
      "",
    ]);
  });
});
