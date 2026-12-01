// Interview and role API calls
import api from "./api.js";

export async function listRoles() {
  const { data } = await api.get("/roles");
  return data;
}

export async function createSession(options) {
  const { data } = await api.post("/interviews", options);
  return data;
}

export async function startSession(sessionId) {
  const { data } = await api.post(
    `/interviews/${sessionId}/start`,
    null,
    { timeout: 180_000 }
  );
  return data;
}

export async function getNextQuestion(sessionId) {
  const { data } = await api.get(`/interviews/${sessionId}/next-question`);
  return data;
}

export async function getInterview(sessionId) {
  const { data } = await api.get(`/interviews/${sessionId}`);
  return data;
}

export async function getQuestionProgress(sessionId) {
  const { data } = await api.get(`/interviews/${sessionId}/progress`);
  return data;
}

export async function submitAnswer(sessionId, questionId, answer) {
  const { data } = await api.post(
    `/interviews/${sessionId}/questions/${questionId}/answer`,
    answer
  );
  return data;
}

export async function retryAnswerEvaluation(answerId) {
  const { data } = await api.post(`/answers/${answerId}/evaluate`);
  return data;
}

export async function skipQuestion(sessionId, questionId) {
  const { data } = await api.post(
    `/interviews/${sessionId}/questions/${questionId}/skip`
  );
  return data;
}

export async function transcribeAnswer(sessionId, questionId, audioBlob) {
  const formData = new FormData();
  const mediaType = audioBlob.type.split(";")[0];
  const extension = mediaType.includes("mp4")
    ? "m4a"
    : mediaType.includes("ogg")
      ? "ogg"
      : mediaType.includes("wav")
        ? "wav"
        : mediaType.includes("mpeg")
          ? "mp3"
          : "webm";
  formData.append("session_id", String(sessionId));
  formData.append("question_id", String(questionId));
  formData.append("audio", audioBlob, `answer.${extension}`);
  const { data } = await api.post("/transcribe", formData, { timeout: 180_000 });
  return data;
}

export async function endSession(sessionId) {
  const { data } = await api.post(`/interviews/${sessionId}/end`);
  return data;
}

export async function listSessions() {
  const { data } = await api.get("/interviews");
  return data;
}

export async function deleteSession(sessionId) {
  await api.delete(`/interviews/${sessionId}`);
}
