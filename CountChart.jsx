// One-series bar chart with a table view for screen readers and exact values.
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Card } from "./ui.jsx";

export default function CountChart({ title, data, category, unit }) {
  return (
    <Card>
      <h2 className="mb-3 text-lg font-semibold">{title}</h2>
      <div style={{ height: Math.max(180, data.length * 38 + 40) }} aria-hidden="true">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} layout="vertical" margin={{ left: 8, right: 16 }}>
            <CartesianGrid horizontal={false} stroke="#e3e0d8" />
            <XAxis type="number" allowDecimals={false} tick={{ fontSize: 12, fill: "#5b6474" }} />
            <YAxis type="category" dataKey={category} width={120} tick={{ fontSize: 12, fill: "#5b6474" }} />
            <Tooltip cursor={{ fill: "#f7f6f2" }} />
            <Bar dataKey="count" name={unit} fill="#2a78d6" radius={[0, 4, 4, 0]} barSize={18} isAnimationActive={false} />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <details className="mt-2 text-sm">
        <summary className="cursor-pointer text-xs font-semibold text-accent">Show as table</summary>
        <table className="mt-2 w-full text-left text-xs">
          <thead>
            <tr>
              <th className="py-1">{title}</th>
              <th className="py-1 text-right">{unit}</th>
            </tr>
          </thead>
          <tbody>
            {data.map((row) => (
              <tr key={row[category]} className="border-t border-line">
                <td className="py-1">{row[category]}</td>
                <td className="py-1 text-right">{row.count}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </Card>
  );
}
