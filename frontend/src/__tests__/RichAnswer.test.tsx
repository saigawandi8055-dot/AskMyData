import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { RichAnswer } from "@/components/RichAnswer";

describe("RichAnswer", () => {
  it("renders markdown headings, tables, code blocks, and clickable citation chips", () => {
    const onCitationClick = vi.fn();
    const md = [
      "## Summary",
      "",
      "Urban sensors cut waste [Slide 2] and improve grids [Page 4].",
      "",
      "| Metric | Value |",
      "| --- | --- |",
      "| Latency | 42 |",
      "",
      "```python",
      "print('hello')",
      "```",
    ].join("\n");

    render(<RichAnswer content={md} onCitationClick={onCitationClick} />);

    expect(screen.getByRole("heading", { name: "Summary" })).toBeInTheDocument();
    expect(screen.getByText("Latency")).toBeInTheDocument();
    expect(screen.getByText("42")).toHaveClass("text-right");
    expect(screen.getByText("print('hello')")).toBeInTheDocument();

    const slideChip = screen.getByRole("button", { name: "Slide 2" });
    fireEvent.click(slideChip);
    expect(onCitationClick).toHaveBeenCalledWith("Slide 2");
  });

  it("only turns verified existing sections into clickable chips when isValidCitation is supplied", () => {
    const onCitationClick = vi.fn();
    render(
      <RichAnswer
        content="Verified [Slide 1] and missing [Slide 99]."
        onCitationClick={onCitationClick}
        isValidCitation={(ref) => ref.toLowerCase() === "slide 1"}
      />
    );

    expect(screen.getByRole("button", { name: "Slide 1" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Slide 99" })).not.toBeInTheDocument();
    expect(screen.getByText("[Slide 99]")).toBeInTheDocument();
  });

  it("blocks unsafe javascript links and ignores raw HTML scripts", () => {
    const md = 'Click [bad](javascript:alert(1)) and <script>window.__xss=1</script> text.';
    const { container } = render(<RichAnswer content={md} />);

    expect(container.querySelector("script")).toBeNull();
    expect(screen.queryByRole("link")).not.toBeInTheDocument();
    expect(screen.getByText(/bad/)).toBeInTheDocument();
  });

  it("degrades gracefully when mermaid diagram syntax fails", async () => {
    const md = ["```mermaid", "not valid %%% mermaid syntax ???", "```"].join("\n");
    render(<RichAnswer content={md} />);

    expect(
      await screen.findByText(/Diagram preview unavailable/i)
    ).toBeInTheDocument();
    expect(screen.getByText(/not valid %%% mermaid syntax/)).toBeInTheDocument();
  });

  it("renders inline and display LaTeX math equations with KaTeX", () => {
    const md = "Using $V = IR$ we get:\n\n$$\nP = I^2 R\n$$";
    const { container } = render(<RichAnswer content={md} />);
    expect(container.querySelector(".katex")).not.toBeNull();
    expect(container.querySelector(".katex-display")).not.toBeNull();
  });
});
