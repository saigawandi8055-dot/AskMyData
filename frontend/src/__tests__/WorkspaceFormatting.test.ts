import { describe, expect, it } from "vitest";
import { chartNumber, prepareChartData } from "@/components/ChartView";
import { formatCellValue } from "@/lib/format";

describe("workspace result accuracy", () => {
  it("preserves missing values instead of inventing zero", () => {
    expect(chartNumber(null)).toBeNull();
    expect(chartNumber("")).toBeNull();
    expect(chartNumber("unknown")).toBeNull();
    expect(chartNumber(false)).toBeNull();
    expect(chartNumber(0)).toBe(0);
    expect(chartNumber("4.5")).toBe(4.5);
  });
  it("sorts ISO date series before applying the chart cap", () => {
    const config = { type: "line" as const, x_key: "date", y_keys: ["amount"], reason: "time series" };
    expect(prepareChartData(config, [{date:"2025-02", amount:null}, {date:"2025-01", amount:4}], true))
      .toEqual([{date:"2025-01", amount:4}, {date:"2025-02", amount:null}]);
  });
  it("does not assume uploaded monetary values use US dollars", () => {
    expect(formatCellValue("revenue", 500)).toBe("500");
    expect(formatCellValue("total_usd", 500)).toBe("$500");
  });
});
