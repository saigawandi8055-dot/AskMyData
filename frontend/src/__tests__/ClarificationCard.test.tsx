import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ClarificationCard } from "@/components/ClarificationCard";

describe("ClarificationCard", () => {
  it("renders tappable options and submits selection with glossary note", () => {
    const onSubmit = vi.fn();
    render(
      <ClarificationCard
        question="Who is my best customer?"
        terms={[
          {
            term: "best customer",
            reason: "Can be measured several ways.",
            options: [
              { id: "revenue", label: "Highest revenue", definition: "SUM(orders.total_amount)" },
              { id: "orders", label: "Most orders", definition: "COUNT(orders.order_id)" },
            ],
          },
        ]}
        onSubmit={onSubmit}
      />
    );

    expect(screen.getByText(/Saved to your glossary/i)).toBeInTheDocument();
    expect(screen.getByText("Highest revenue")).toBeInTheDocument();
    expect(screen.getByText("Most orders")).toBeInTheDocument();

    fireEvent.click(screen.getByText("Highest revenue"));
    expect(onSubmit).toHaveBeenCalledTimes(1);
    expect(onSubmit).toHaveBeenCalledWith([
      {
        term: "best customer",
        option_id: "revenue",
        label: "Highest revenue",
        definition: "SUM(orders.total_amount)",
      },
    ]);
  });
});
