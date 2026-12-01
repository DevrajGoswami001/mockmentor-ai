import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import EmptyState from "../common/EmptyState.jsx";
import { formatDate } from "../../utils/date.js";
import { formatScore } from "../../utils/formatScore.js";

export default function ScoreTrendChart({ data }) {
  if (!data.length) {
    return (
      <EmptyState
        title="No score trend yet"
        description="Complete an interview to see your progress here."
        className="py-8"
      />
    );
  }

  const chartData = data.map((item) => ({
    ...item,
    date: formatDate(item.date, { month: "short", day: "numeric" }),
  }));

  return (
    <div className="h-72 w-full" role="img" aria-label="Interview score trend chart">
      <ResponsiveContainer>
        <LineChart data={chartData} margin={{ top: 8, right: 12, bottom: 4, left: -18 }}>
          <CartesianGrid stroke="#e2e8f0" strokeDasharray="4 5" vertical={false} />
          <XAxis dataKey="date" axisLine={false} tickLine={false} tick={{ fill: "#64748b", fontSize: 12 }} />
          <YAxis domain={[0, 10]} tickFormatter={formatScore} axisLine={false} tickLine={false} tick={{ fill: "#64748b", fontSize: 12 }} />
          <Tooltip
            contentStyle={{ border: "1px solid #e2e8f0", borderRadius: 12, boxShadow: "0 8px 24px rgba(15, 23, 42, .08)" }}
            labelStyle={{ color: "#0f172a", fontWeight: 600 }}
            formatter={(value) => [`${formatScore(value)} / 10`, "Score"]}
          />
          <Line
            type="monotone"
            dataKey="score"
            name="Score"
            stroke="#6548e8"
            strokeWidth={3}
            dot={{ r: 4, fill: "#fff", strokeWidth: 2 }}
            activeDot={{ r: 6, fill: "#6548e8", stroke: "#fff", strokeWidth: 2 }}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
