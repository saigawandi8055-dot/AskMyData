"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { ChartConfig } from "@/lib/types";

const COLORS = ["#168C83", "#172554", "#40577F", "#6479A6", "#2CA59B", "#8FA4CC"];

interface ChartViewProps {
  chart: ChartConfig;
  rows: Record<string, unknown>[];
}

export function ChartView({ chart, rows }: ChartViewProps) {
  if (!chart || chart.type === "table" || !chart.x_key || chart.y_keys.length === 0 || rows.length === 0) {
    return null;
  }

  const data = rows.slice(0, 40).map((r) => {
    const out: Record<string, unknown> = { [chart.x_key!]: String(r[chart.x_key!] ?? "N/A") };
    for (const y of chart.y_keys) {
      const val = r[y];
      out[y] = typeof val === "number" ? val : Number(val) || 0;
    }
    return out;
  });

  if (chart.type === "line") {
    return (
      <div className="h-64 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data} margin={{ top: 8, right: 16, left: 4, bottom: 8 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#E9EEF6" />
            <XAxis dataKey={chart.x_key} tick={{ fontSize: 11, fill: "#6479A6" }} />
            <YAxis tick={{ fontSize: 11, fill: "#6479A6" }} />
            <Tooltip
              contentStyle={{
                borderRadius: 8,
                border: "1px solid #E9EEF6",
                fontSize: 12,
                color: "#172554",
              }}
            />
            {chart.y_keys.length > 1 && <Legend />}
            {chart.y_keys.map((key, idx) => (
              <Line
                key={key}
                type="monotone"
                dataKey={key}
                stroke={COLORS[idx % COLORS.length]}
                strokeWidth={2.5}
                dot={{ r: 3 }}
                activeDot={{ r: 5 }}
              />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </div>
    );
  }

  if (chart.type === "pie") {
    const yKey = chart.y_keys[0];
    return (
      <div className="h-64 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie
              data={data}
              dataKey={yKey}
              nameKey={chart.x_key}
              cx="50%"
              cy="50%"
              outerRadius={88}
              label={(entry) => `${entry[chart.x_key!]}`}
            >
              {data.map((_, idx) => (
                <Cell key={`cell-${idx}`} fill={COLORS[idx % COLORS.length]} />
              ))}
            </Pie>
            <Tooltip />
            <Legend />
          </PieChart>
        </ResponsiveContainer>
      </div>
    );
  }

  return (
    <div className="h-64 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 8, right: 16, left: 4, bottom: 8 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#E9EEF6" />
          <XAxis
            dataKey={chart.x_key}
            tick={{ fontSize: 11, fill: "#6479A6" }}
            interval={0}
            angle={data.length > 6 ? -20 : 0}
            textAnchor={data.length > 6 ? "end" : "middle"}
            height={data.length > 6 ? 50 : 30}
          />
          <YAxis tick={{ fontSize: 11, fill: "#6479A6" }} />
          <Tooltip
            contentStyle={{
              borderRadius: 8,
              border: "1px solid #E9EEF6",
              fontSize: 12,
              color: "#172554",
            }}
          />
          {chart.y_keys.length > 1 && <Legend />}
          {chart.y_keys.map((key, idx) => (
            <Bar key={key} dataKey={key} fill={COLORS[idx % COLORS.length]} radius={[4, 4, 0, 0]} />
          ))}
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
