"use client";

import { useMemo, useState } from "react";
import { Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { ChartConfig } from "@/lib/types";
import { formatCellValue, humanizeColumn } from "@/lib/format";

const COLORS = ["#6553C6", "#2563EB", "#168C83", "#D97706", "#DB2777", "#7C3AED", "#0891B2", "#64748B"];
const MAX_CHART_ROWS = 40;
type Mode = "bar" | "horizontal" | "line" | "pie";

export function chartNumber(value: unknown): number | null {
  if (typeof value === "number") return Number.isFinite(value) ? value : null;
  if (typeof value === "string" && value.trim() !== "") {
    const parsed = Number(value);
    return Number.isFinite(parsed) ? parsed : null;
  }
  return null;
}

export function prepareChartData(chart: ChartConfig, rows: Record<string, unknown>[], line = false) {
  if (!chart.x_key) return [];
  const x = chart.x_key;
  const data = rows.map(row => Object.fromEntries([[x, String(row[x] ?? "(missing)")], ...chart.y_keys.map(y => [y, chartNumber(row[y])])]));
  // Only reorder genuinely ISO-like date categories for a chronological line chart.
  if (line && data.every(row => /^\d{4}-\d{2}(?:-\d{2})?(?:T.*)?$/.test(String(row[x])))) data.sort((a,b) => String(a[x]).localeCompare(String(b[x])));
  return data.slice(0, MAX_CHART_ROWS);
}

interface ChartViewProps { chart: ChartConfig; rows: Record<string, unknown>[]; }

export function ChartView({ chart, rows }: ChartViewProps) {
  const x = chart.x_key || "";
  const initial = chart.type === "line" ? "line" : chart.type === "pie" ? "pie" : rows.some(row => String(row[x] ?? "").length > 18) ? "horizontal" : "bar";
  const [selected, setSelected] = useState<Mode>(initial);
  const rankedMetric = chart.y_keys.find(key => rows.length > 1 && rows.every((row, i) => i === 0 || (chartNumber(rows[i - 1][key]) ?? -Infinity) >= (chartNumber(row[key]) ?? Infinity)));
  const [metric, setMetric] = useState(rankedMetric || chart.y_keys[0] || "");
  const y = chart.y_keys.includes(metric) ? metric : chart.y_keys[0] || "";
  const pieAllowed = rows.length <= 8 && rows.length > 0 && rows.every(row => { const n = chartNumber(row[y]); return n !== null && n >= 0; }) && rows.some(row => (chartNumber(row[y]) ?? 0) > 0);
  const mode = selected === "pie" && !pieAllowed ? "bar" : selected;
  const singleMetric = useMemo(() => ({ ...chart, y_keys: [y] }), [chart, y]);
  const data = useMemo(() => prepareChartData(singleMetric, rows, mode === "line"), [singleMetric, rows, mode]);
  if (!chart || chart.type === "table" || !x || !y || !rows.length) return null;
  const tick = { fontSize: 11, fill: "var(--color-text-muted)" };
  const compactTick = (value: number) => new Intl.NumberFormat("en-US", { notation: "compact", maximumFractionDigits: 1 }).format(value);
  const shortLabel = (value: unknown) => String(value).length > 18 ? String(value).slice(0, 17) + "…" : String(value);
  const tooltipStyle = { borderRadius: 12, border: "1px solid var(--color-border)", backgroundColor: "var(--color-surface)", color: "var(--color-ink)", fontSize: 12 };
  const formatter = (value: unknown, name: unknown) => [formatCellValue(y, value), humanizeColumn(String(name))] as [string, string];
  const height = mode === "horizontal" ? Math.max(230, data.length * 32 + 35) : 260;

  return <div className="space-y-3">
    <div className="flex flex-wrap items-start justify-between gap-2">
      <div><h3 className="text-sm font-bold text-ink">{humanizeColumn(y)} by {humanizeColumn(x)}</h3><p className="mt-1 text-xs text-textMuted">{rows.length > MAX_CHART_ROWS ? `Showing ${MAX_CHART_ROWS} of ${rows.length} returned rows` : `${rows.length} returned categories`}{data.some(row => row[y] === null) ? " · Missing values are shown as gaps" : ""}</p></div>
      <div className="flex flex-wrap gap-2">{chart.y_keys.length > 1 && <label className="flex items-center gap-1.5 text-xs text-textMuted">Metric<select value={y} onChange={e => setMetric(e.target.value)} className="max-w-[140px] rounded-lg border border-borderSoft bg-surface px-2 py-1.5 text-xs font-semibold text-ink">{chart.y_keys.map(key => <option key={key} value={key}>{humanizeColumn(key)}</option>)}</select></label>}
      <label className="flex items-center gap-1.5 text-xs text-textMuted">Chart <select value={mode} onChange={e => setSelected(e.target.value as Mode)} className="rounded-lg border border-borderSoft bg-surface px-2 py-1.5 text-xs font-semibold text-ink"><option value="bar">Column</option><option value="horizontal">Bar</option><option value="line">Line</option>{pieAllowed && <option value="pie">Donut</option>}</select></label></div>
    </div>
    <div style={{ height }} className="w-full min-w-0 overflow-hidden" role="img" aria-label={`${humanizeColumn(y)} by ${humanizeColumn(x)} chart. Exact values are in the results table.`}>
      <ResponsiveContainer width="100%" height="100%">
        {mode === "pie" ? <PieChart><Pie data={data} dataKey={y} nameKey={x} innerRadius={55} outerRadius={90} isAnimationActive={false} paddingAngle={2} stroke="var(--color-surface)">{data.map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}</Pie><Tooltip formatter={formatter} contentStyle={tooltipStyle}/><Legend wrapperStyle={{fontSize: 11}} /></PieChart>
          : mode === "line" ? <LineChart data={data} margin={{ top: 8, right: 18, left: 5, bottom: 12 }}><CartesianGrid strokeDasharray="3 4" stroke="var(--color-border)" vertical={false}/><XAxis dataKey={x} tick={tick} tickLine={false} minTickGap={22}/><YAxis tick={tick} tickLine={false} axisLine={false} width={54} tickFormatter={compactTick}/><Tooltip formatter={formatter} contentStyle={tooltipStyle}/>{singleMetric.y_keys.map((key,i) => <Line key={key} name={humanizeColumn(key)} type="linear" dataKey={key} stroke={COLORS[i % COLORS.length]} connectNulls={false} isAnimationActive={false} strokeWidth={2.5} dot={data.length <= 12 ? {r:3} : false}/>)}</LineChart>
          : mode === "horizontal" ? <BarChart layout="vertical" data={data} margin={{ top: 8, right: 16, left: 4, bottom: 8 }}><CartesianGrid strokeDasharray="3 4" stroke="var(--color-border)" horizontal={false}/><XAxis type="number" tickFormatter={compactTick} tick={tick} tickLine={false} axisLine={false}/><YAxis type="category" dataKey={x} tickFormatter={shortLabel} tick={tick} width={126} tickLine={false} axisLine={false}/><Tooltip formatter={formatter} contentStyle={tooltipStyle}/>{singleMetric.y_keys.map((key,i) => <Bar key={key} name={humanizeColumn(key)} dataKey={key} isAnimationActive={false} fill={COLORS[i % COLORS.length]} radius={[0,5,5,0]} maxBarSize={28}/>)}</BarChart>
          : <BarChart data={data} margin={{ top: 8, right: 12, left: 4, bottom: 12 }}><CartesianGrid strokeDasharray="3 4" stroke="var(--color-border)" vertical={false}/><XAxis dataKey={x} tick={tick} tickLine={false} minTickGap={12}/><YAxis tick={tick} axisLine={false} tickLine={false} width={54} tickFormatter={compactTick}/><Tooltip formatter={formatter} contentStyle={tooltipStyle} cursor={{fill:"var(--color-surface-muted)"}}/>{singleMetric.y_keys.map((key,i) => <Bar key={key} name={humanizeColumn(key)} dataKey={key} isAnimationActive={false} fill={COLORS[i % COLORS.length]} radius={[5,5,0,0]} maxBarSize={48}/>)}</BarChart>}
      </ResponsiveContainer>
    </div>
  </div>;
}
