// Analytics and report API calls.
import api from "./api.js";

export async function getAnalyticsOverview() {
  const { data } = await api.get("/analytics/overview");
  return data;
}

export async function getScoreTrend() {
  const { data } = await api.get("/analytics/trend");
  return data;
}

export async function getWeakTopics(options = {}) {
  const { data } = await api.get("/analytics/weak-topics", { params: options });
  return data;
}

export async function getSkillBreakdown() {
  const { data } = await api.get("/analytics/skills");
  return data;
}

export async function getReport(sessionId) {
  const { data } = await api.get(`/reports/${sessionId}`);
  return data;
}

export async function regenerateReport(sessionId) {
  const { data } = await api.post(`/reports/${sessionId}/regenerate`);
  return data;
}
