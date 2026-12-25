const CURRENCY_HINT = /(revenue|amount|price|cost|sales|spend|profit|total_usd|budget|payment|salary|fee|balance|value|ltv|aov)/i;

export function humanizeColumn(col: string): string {
  return col
    .replace(/_/g, " ")
    .replace(/\b\w/g, (ch) => ch.toUpperCase())
    .replace(/\bId\b/g, "ID")
    .replace(/\bSql\b/g, "SQL")
    .replace(/\bPct\b/g, "%");
}

export function isNumericColumn(col: string, rows: Record<string, unknown>[]): boolean {
  let seen = 0;
  for (const row of rows.slice(0, 20)) {
    const v = row[col];
    if (v === null || v === undefined || v === "") continue;
    seen++;
    if (typeof v !== "number") return false;
  }
  return seen > 0;
}

export function isCurrencyColumn(col: string): boolean {
  if (/(count|qty|quantity|orders|items|num_|age|year|month|day|id|rank|pct|percent|ratio)/i.test(col)) {
    return false;
  }
  return CURRENCY_HINT.test(col);
}

export function formatCellValue(col: string, value: unknown): string {
  if (value === null || value === undefined) return "—";
  if (typeof value === "number") {
    if (isCurrencyColumn(col)) {
      return new Intl.NumberFormat("en-US", {
        style: "currency",
        currency: "USD",
        minimumFractionDigits: Number.isInteger(value) ? 0 : 2,
        maximumFractionDigits: 2,
      }).format(value);
    }
    return new Intl.NumberFormat("en-US", {
      maximumFractionDigits: Number.isInteger(value) ? 0 : 2,
    }).format(value);
  }
  return String(value);
}

export function rowsToTsv(columns: string[], rows: Record<string, unknown>[]): string {
  const header = columns.map(humanizeColumn).join("\t");
  const body = rows.map((r) =>
    columns
      .map((c) => {
        const v = r[c];
        return v === null || v === undefined ? "" : String(v).replace(/\t|\n/g, " ");
      })
      .join("\t")
  );
  return [header, ...body].join("\n");
}
