import api from "./api.js";

export async function uploadResume(file, onUploadProgress) {
  const formData = new FormData();
  formData.append("file", file);
  const { data } = await api.post("/resumes", formData, { onUploadProgress });
  return data;
}

export async function listResumes() {
  const { data } = await api.get("/resumes");
  return data;
}

export async function getResume(resumeId) {
  const { data } = await api.get(`/resumes/${resumeId}`);
  return data;
}

export async function deleteResume(resumeId) {
  await api.delete(`/resumes/${resumeId}`);
}

export async function activateResume(resumeId) {
  const { data } = await api.patch(`/resumes/${resumeId}/activate`);
  return data;
}
