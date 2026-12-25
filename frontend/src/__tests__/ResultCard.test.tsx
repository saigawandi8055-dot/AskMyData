import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ResultCard } from "@/components/ResultCard";
import type { QueryResponse } from "@/lib/types";

const sampleResult: QueryResponse = {
  status: "answer",
  history_id: "his_123",
  question: "Revenue by city",
  pending_id: null,
  terms: [],
  applied_glossary: [{ term: "best customer", definition: "Highest revenue" }],
  sql: "SELECT city, SUM(total_amount) AS rev FROM orders GROUP BY city",
  explanation: "Total revenue grouped by city.",
  assumptions: ["Includes all order statuses."],
  confidence: 0.92,
  confidence_label: "High",
  columns: ["city", "rev"],
  rows: [
    { city: "New York", rev: 1200 },
    { city: "Boston", rev: 800 },
  ],
  row_count: 2,
  truncated: false,
  execution_time_ms: 4.2,
  chart: { type: "table", x_key: null, y_keys: [], reason: "Test table view" },
  warnings: [],
  repair_attempts: 0,
  llm_calls: 2,
  cached: false,
  message: null,
  error_code: null,
  remaining_quota: 98,
  daily_quota_cap: 100,
};

describe("ResultCard", () => {
  it("shows explanation, table, collapsible SQL, confidence badge, and feedback action", async () => {
    const onFeedback = vi.fn().mockResolvedValue(undefined);
    render(<ResultCard datasetId="ds_1" result={sampleResult} onFeedback={onFeedback} />);

    expect(screen.getByText("Total revenue grouped by city.")).toBeInTheDocument();
    expect(screen.getByText("High confidence")).toBeInTheDocument();
    expect(screen.getByText("New York")).toBeInTheDocument();
    expect(screen.getByText("1,200")).toBeInTheDocument();
    expect(screen.getByText("best customer")).toBeInTheDocument();
    expect(screen.getByText("Copy")).toBeInTheDocument();
    expect(screen.getByText("Download CSV")).toBeInTheDocument();

    // SQL collapsed initially
    expect(screen.queryByText(/SELECT city/)).not.toBeInTheDocument();
    fireEvent.click(screen.getByText("View SQL"));
    expect(screen.getByText(/SELECT city/)).toBeInTheDocument();

    // Correct feedback triggers callback
    fireEvent.click(screen.getByText("Correct"));
    expect(onFeedback).toHaveBeenCalledWith("his_123", "correct", "");
    expect(await screen.findByText(/Marked correct/i)).toBeInTheDocument();
  });

  it("renders blocked safety message cleanly", () => {
    render(
      <ResultCard
        datasetId="ds_1"
        result={{
          ...sampleResult,
          status: "blocked",
          message: "Query blocked by the safety gate.",
        }}
      />
    );
    expect(screen.getByText("Blocked by safety gate")).toBeInTheDocument();
    expect(screen.getByText("Query blocked by the safety gate.")).toBeInTheDocument();
  });
});
