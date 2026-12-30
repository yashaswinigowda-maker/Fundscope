import {
  Bar, BarChart, CartesianGrid, Cell, Line, LineChart, Pie, PieChart,
  ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import { EmptyState } from "./Panel";

const colors = ["#1e6bff", "#22d3ee", "#8b5cf6", "#22e39a", "#fbbf24", "#ff719a"];
const formatAxisAmount = (value) => value >= 10000000
  ? `${(value / 10000000).toFixed(1)}Cr`
  : value >= 100000
    ? `${(value / 100000).toFixed(0)}L`
    : value.toLocaleString("en-IN");

function MoneyTooltip({ active, payload, label }) {
  if (!active || !payload?.length) return null;
  return (
    <div className="chart-tooltip">
      <strong>{label}</strong>
      {payload.map((entry) => (
        <div key={entry.dataKey} style={{ color: entry.color }}>
          {entry.name}: {entry.value == null
            ? "Not available"
            : `₹${Number(entry.value).toLocaleString("en-IN")}`}
          {entry.value != null && entry.dataKey === "sanctioned" && entry.payload?.sanctionedPresent < entry.payload?.projects
            ? ` (${Number(entry.payload.sanctionedPresent).toLocaleString("en-IN")} of ${Number(entry.payload.projects).toLocaleString("en-IN")} projects)`
            : null}
          {entry.value != null && entry.dataKey === "Sanctioned" && entry.payload?.sanctionedCoverage
            ? ` (${Number(entry.payload.sanctionedCoverage.available).toLocaleString("en-IN")} of ${Number(entry.payload.sanctionedCoverage.projects).toLocaleString("en-IN")} projects)`
            : null}
        </div>
      ))}
    </div>
  );
}

export function TrendChart({ data }) {
  const rows = data.filter((row) => row.sanctioned != null);
  if (!rows.length) return <EmptyState />;
  return (
    <div className="chart-wrap chart-bars">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 8, right: 2, left: -18, bottom: 0 }} barGap={5}>
          <CartesianGrid stroke="#18306b" vertical={false} />
          <XAxis dataKey="series" tick={{ fill: "#91a5d3", fontSize: 10 }} axisLine={false} tickLine={false} />
          <YAxis tick={{ fill: "#91a5d3", fontSize: 10 }} axisLine={false} tickLine={false} tickFormatter={formatAxisAmount} />
          <Tooltip content={<MoneyTooltip />} cursor={{ fill: "rgba(60,121,255,.08)" }} />
          <Bar dataKey="sanctioned" name="Sanctioned" fill="#1e6bff" radius={[4, 4, 0, 0]} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function DistributionChart({ data, total }) {
  const valid = data.filter((item) => item.value > 0);
  if (!valid.length) return <EmptyState />;
  return (
    <div className="donut-layout">
      <div className="donut-visual">
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie data={valid} dataKey="value" nameKey="name" innerRadius="68%" outerRadius="92%" paddingAngle={3} stroke="none">
              {valid.map((_, index) => <Cell key={index} fill={colors[index % colors.length]} />)}
            </Pie>
            <Tooltip formatter={(value) => [`${Number(value).toLocaleString("en-IN")} projects`, "Count"]} />
          </PieChart>
        </ResponsiveContainer>
        <div className="donut-center"><strong>{total.toLocaleString("en-IN")}</strong><span>projects</span></div>
      </div>
      <div className="donut-legend">
        {valid.slice(0, 5).map((item, index) => (
          <div className="legend-row" key={item.name}>
            <i style={{ background: colors[index % colors.length] }} />
            <span title={item.name}>{item.name}</span>
            <b>{item.percent}%</b>
          </div>
        ))}
      </div>
    </div>
  );
}

export function SanctionedSeriesChart({ data }) {
  const hasData = data.some((item) => item.sanctioned != null);
  if (!hasData) return <EmptyState />;
  return (
    <div className="chart-wrap chart-line">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data} margin={{ top: 8, right: 8, left: -20, bottom: 0 }}>
          <CartesianGrid stroke="#18306b" vertical={false} />
          <XAxis dataKey="series" tick={{ fill: "#91a5d3", fontSize: 9 }} axisLine={false} tickLine={false} />
          <YAxis tick={{ fill: "#91a5d3", fontSize: 10 }} axisLine={false} tickLine={false} tickFormatter={formatAxisAmount} />
          <Tooltip content={<MoneyTooltip />} />
          <Line type="monotone" dataKey="sanctioned" name="Sanctioned" stroke="#1e6bff" strokeWidth={2.5} dot={{ r: 3, fill: "#1e6bff" }} connectNulls={false} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

export function QualityChart({ data }) {
  const values = [
    { name: "Sanctioned amount present", value: data.sanctionedPresent, color: "#22e39a" },
    { name: "Sanctioned amount missing", value: data.sanctionedMissing, color: "#1e6bff" },
    { name: "Duplicate refs flagged", value: data.duplicates, color: "#fbbf24" },
  ];
  return (
    <div className="quality-layout">
      <div className="quality-donut">
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie data={values} dataKey="value" innerRadius="72%" outerRadius="94%" stroke="none" startAngle={90} endAngle={-270}>
              {values.map((item) => <Cell key={item.name} fill={item.color} />)}
            </Pie>
            <Tooltip formatter={(value) => [Number(value).toLocaleString("en-IN"), "Records"]} />
          </PieChart>
        </ResponsiveContainer>
        <div className="donut-center"><strong>{Math.round(data.sanctionedPresent / (data.sanctionedPresent + data.sanctionedMissing) * 100)}%</strong><span>complete</span></div>
      </div>
      <div className="quality-legend">
        {values.map((item) => (
          <div className="quality-row" key={item.name}><i style={{ background: item.color }} /><span>{item.name}</span><b>{item.value.toLocaleString("en-IN")}</b></div>
        ))}
      </div>
    </div>
  );
}

export function AssistantChart({ chart, compact = false }) {
  const series = Array.isArray(chart?.series) && chart.series.length
    ? chart.series
    : Array.isArray(chart?.y) ? [{ name: "Funding", data: chart.y }] : [];
  const labels = Array.isArray(chart?.x) ? chart.x : [];
  if (!labels.length || !series.length) return <EmptyState label="Chart data is not available for this response." />;

  const rows = labels.map((label, index) => ({
    label,
    ...Object.fromEntries(series.map((item) => [
      item.name,
      item.data?.[index] == null ? null : Number(item.data[index]),
    ])),
    sanctionedCoverage: chart.sanctionedCoverage?.[labels[index]] || null,
  }));
  const chartHeight = compact ? 190 : 300;
  const moneyAxis = (value) => `₹${formatAxisAmount(value)}`;

  if (chart.type === "pie") {
    const values = rows.map((row) => ({ name: row.label, value: row[series[0].name] }))
      .filter((item) => item.value != null && item.value > 0);
    if (!values.length) return <EmptyState label="Chart data is not available for this response." />;
    return (
      <div className={`assistant-chart ${compact ? "compact-chart" : ""}`}>
        <h4>{chart.title}</h4>
        <ResponsiveContainer width="100%" height={chartHeight}>
          <PieChart>
            <Pie data={values} dataKey="value" nameKey="name" innerRadius="48%" outerRadius="76%" paddingAngle={2}>
              {values.map((item, index) => <Cell key={item.name} fill={colors[index % colors.length]} />)}
            </Pie>
            <Tooltip content={<MoneyTooltip />} />
          </PieChart>
        </ResponsiveContainer>
      </div>
    );
  }

  const commonProps = {
    data: rows,
    margin: { top: 8, right: 16, left: 8, bottom: 36 },
  };
  const axes = (
    <>
      <CartesianGrid stroke="#18306b" vertical={false} />
      <XAxis
        dataKey="label"
        interval={0}
        angle={labels.some((label) => String(label).length > 12) ? -28 : 0}
        textAnchor={labels.some((label) => String(label).length > 12) ? "end" : "middle"}
        height={labels.some((label) => String(label).length > 12) ? 76 : 32}
        tick={{ fill: "#91a5d3", fontSize: 10 }}
        axisLine={false}
        tickLine={false}
      />
      <YAxis
        tick={{ fill: "#91a5d3", fontSize: 10 }}
        axisLine={false}
        tickLine={false}
        tickFormatter={moneyAxis}
        width={compact ? 54 : 78}
      />
      <Tooltip content={<MoneyTooltip />} />
    </>
  );

  return (
    <div className={`assistant-chart ${compact ? "compact-chart" : ""}`}>
      <h4>{chart.title}</h4>
      <ResponsiveContainer width="100%" height={chartHeight}>
        {chart.type === "line" ? (
          <LineChart {...commonProps}>
            {axes}
            {series.map((item, index) => (
              <Line
                key={item.name}
                type="monotone"
                dataKey={item.name}
                name={item.name}
                stroke={colors[index % colors.length]}
                strokeWidth={2.5}
                dot={{ r: 3 }}
                connectNulls={false}
              />
            ))}
          </LineChart>
        ) : (
          <BarChart {...commonProps} barGap={5}>
            {axes}
            {series.map((item, index) => (
              <Bar
                key={item.name}
                dataKey={item.name}
                name={item.name}
                fill={colors[index % colors.length]}
                radius={[4, 4, 0, 0]}
              />
            ))}
          </BarChart>
        )}
      </ResponsiveContainer>
      {chart.y_label && <p className="assistant-chart-axis">{chart.y_label}</p>}
    </div>
  );
}

export { colors };
