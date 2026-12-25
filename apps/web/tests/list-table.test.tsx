import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";

import { ListTable } from "@/components/list-table";

afterEach(cleanup);

const row = (id: string, status: string, score: number) => ({
  id,
  text: `${id} sub`,
  status,
  sort: { title: id, score },
  row: (
    <tr key={id}>
      <td>{id}</td>
    </tr>
  ),
});
const ROWS = [row("Tax fees", "open", 2), row("Audit", "done", 10), row("Payroll", "open", 9)];
const show = (rows = ROWS) =>
  render(
    <ListTable
      noun="topics"
      rows={rows}
      sorts={[
        { key: "title", label: "A to Z" },
        { key: "score", label: "Score", descending: true },
      ]}
    >
      <thead>
        <tr>
          <th scope="col">Topic</th>
        </tr>
      </thead>
    </ListTable>,
  );
const cells = () => screen.queryAllByRole("cell").map((cell) => cell.textContent);

test("keeps the server's order until a sort is chosen; numbers sort as numbers", () => {
  show();
  expect(cells()).toEqual(["Tax fees", "Audit", "Payroll"]);
  fireEvent.change(screen.getByLabelText("Sort"), { target: { value: "score" } });
  expect(cells()).toEqual(["Audit", "Payroll", "Tax fees"]);
  fireEvent.change(screen.getByLabelText("Sort"), { target: { value: "title" } });
  expect(cells()).toEqual(["Audit", "Payroll", "Tax fees"]);
});

test("searches every word, filters by a status that exists, and says how many are left", () => {
  show();
  fireEvent.change(screen.getByLabelText("Search topics"), { target: { value: "FEES tax" } });
  expect(cells()).toEqual(["Tax fees"]);
  expect(screen.getByRole("status").textContent).toBe("1 of 3 topics");
  fireEvent.change(screen.getByLabelText("Status"), { target: { value: "done" } });
  expect(screen.getByText(/No topics match/)).toBeDefined();
  expect(screen.queryByRole("option", { name: "Verified" })).toBeNull();
});

test("one row needs no tools", () => {
  show(ROWS.slice(0, 1));
  expect(screen.queryByRole("searchbox")).toBeNull();
  expect(cells()).toEqual(["Tax fees"]);
});
