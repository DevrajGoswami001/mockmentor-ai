import { Activity, Award, BarChart3, Target } from "lucide-react";
import { useEffect, useState } from "react";
import ScoreTrendChart from "../components/analytics/ScoreTrendChart.jsx";
import SkillRadarChart from "../components/analytics/SkillRadarChart.jsx";
import WeakTopicsList from "../components/analytics/WeakTopicsList.jsx";
import Card from "../components/common/Card.jsx";
import Loader from "../components/common/Loader.jsx";
import PageHeader from "../components/common/PageHeader.jsx";
import StatCard from "../components/common/StatCard.jsx";
import Toast from "../components/common/Toast.jsx";
import {
  getScoreTrend,
  getSkillBreakdown,
  getWeakTopics,
} from "../services/analyticsService.js";
import { formatScore } from "../utils/formatScore.js";

function getErrorMessage(error) {
  return error.response?.data?.error?.message
    || error.response?.data?.detail
    || error.message
    || "Could not load analytics.";
}

export default function Analytics() {
  const [data, setData] = useState({
    trend: [],
    skills: { correctness: 0, relevance: 0, depth: 0, clarity: 0 },
    weakTopics: [],
  });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    Promise.all([getScoreTrend(), getSkillBreakdown(), getWeakTopics()])
      .then(([trend, skills, weakTopics]) => {
        if (active) setData({ trend, skills, weakTopics });
      })
      .catch((requestError) => {
        if (active) setError(getErrorMessage(requestError));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  if (loading) return <Loader message="Gathering your progress..." fullScreen />;

  const latestScore = data.trend.at(-1)?.score;
  const skillValues = Object.values(data.skills);
  const topSkillScore = skillValues.length ? Math.max(...skillValues) : 0;

  return (
    <div>
      <PageHeader
        eyebrow="The bigger picture"
        title="Your progress, over time."
        description="Turn each practice session into a clearer view of your strengths and next steps."
      />
      {error && <div className="mb-6"><Toast message={error} /></div>}

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard label="Sessions tracked" value={data.trend.length} icon={Activity} detail="completed sessions" />
        <StatCard label="Latest session" value={latestScore == null ? "—" : `${formatScore(latestScore)} / 10`} icon={Award} accent="green" detail="aggregate score" />
        <StatCard label="Topics to revisit" value={data.weakTopics.length} icon={Target} accent="amber" detail="based on your history" />
        <StatCard label="Highest rubric score" value={`${formatScore(topSkillScore)} / 10`} icon={BarChart3} detail="across four skills" />
      </div>

      <div className="mt-6 grid gap-5 lg:grid-cols-2">
        <Card className="lg:col-span-2">
          <div className="mb-5">
            <h2 className="text-base font-semibold text-slate-950">Score trend</h2>
            <p className="mt-1 text-sm text-slate-500">See how your interview scores change over time.</p>
          </div>
          <div className="min-h-72">
            <ScoreTrendChart data={data.trend} />
          </div>
        </Card>
        <Card>
          <div className="mb-5">
            <h2 className="text-base font-semibold text-slate-950">Skill breakdown</h2>
            <p className="mt-1 text-sm text-slate-500">Your average score across the interview rubric.</p>
          </div>
          <div className="min-h-72">
            <SkillRadarChart skills={data.skills} hasData={data.trend.length > 0} />
          </div>
        </Card>
        <Card>
          <div className="mb-5">
            <h2 className="text-base font-semibold text-slate-950">Topics to practice</h2>
            <p className="mt-1 text-sm text-slate-500">A focused list based on your evaluated answers.</p>
          </div>
          <WeakTopicsList topics={data.weakTopics} />
        </Card>
      </div>
    </div>
  );
}
