import {
  PolarAngleAxis,
  PolarGrid,
  Radar,
  RadarChart,
  ResponsiveContainer,
} from "recharts";
import EmptyState from "../common/EmptyState.jsx";

const dimensions = ["correctness", "relevance", "depth", "clarity"];

export default function SkillRadarChart({ skills, hasData }) {
  if (!hasData) {
    return (
      <EmptyState
        title="No skill scores yet"
        description="Evaluated answers will shape your skill profile."
        className="py-8"
      />
    );
  }

  const data = dimensions.map((dimension) => ({
    dimension: dimension[0].toUpperCase() + dimension.slice(1),
    score: skills[dimension],
  }));

  return (
    <div className="h-72 w-full" role="img" aria-label="Average rubric skill scores">
      <ResponsiveContainer>
        <RadarChart data={data}>
          <PolarGrid stroke="#e2e8f0" />
          <PolarAngleAxis dataKey="dimension" tick={{ fill: "#64748b", fontSize: 12 }} />
          <Radar
            name="Average score"
            dataKey="score"
            stroke="#6548e8"
            strokeWidth={2}
            fill="#9b8afb"
            fillOpacity={0.28}
          />
        </RadarChart>
      </ResponsiveContainer>
    </div>
  );
}
