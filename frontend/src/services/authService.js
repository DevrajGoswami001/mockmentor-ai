// Auth API calls
import api, { TOKEN_KEY } from "./api.js";

export async function signup({ email, password, full_name }) {
  const { data } = await api.post("/auth/signup", { email, password, full_name });
  return data;
}

export async function login({ email, password }) {
  const { data } = await api.post("/auth/login", { email, password });
  localStorage.setItem(TOKEN_KEY, data.access_token);
  return data;
}

export async function fetchMe() {
  const { data } = await api.get("/auth/me");
  return data;
}

export function logout() {
  localStorage.removeItem(TOKEN_KEY);
}
