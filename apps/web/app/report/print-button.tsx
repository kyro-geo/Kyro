"use client";

/** The browser saves the print page as a PDF (FR-8.3, D-097). */
export function PrintButton() {
  return (
    <button type="button" onClick={() => window.print()}>
      Save as PDF
    </button>
  );
}
