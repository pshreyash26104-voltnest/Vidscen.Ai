/**
 * Centralized API client for the VidscenAi FastAPI backend.
 * Base URL is configured via VITE_API_BASE_URL.
 * Defaults to the deployed VidscenAi backend; set VITE_API_BASE_URL for local development.
 */

const RAW_BASE_URL = import.meta.env.VITE_API_BASE_URL || "https://vidscenai-backend.onrender.com";
const API_BASE_URL = RAW_BASE_URL.replace(/\/+$/, "");

export class ApiError extends Error {
  constructor(message, { status = 0, detail = "" } = {}) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

export function getApiBaseUrl() {
  return API_BASE_URL;
}

function extractErrorMessage(payload, fallback) {
  if (!payload || typeof payload !== "object") return fallback;
  const { detail } = payload;
  if (typeof detail === "string" && detail.trim()) {
    return detail;
  }
  if (Array.isArray(detail) && detail.length > 0) {
    const first = detail[0];
    if (first && typeof first.msg === "string") {
      return first.msg;
    }
  }
  return fallback;
}

async function request(path, options = {}) {
  const url = `${API_BASE_URL}${path}`;
  const isFormData = options.body instanceof FormData;
  const headers = new Headers(options.headers || {});
  if (!isFormData && options.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  let response;
  try {
    response = await fetch(url, { ...options, headers });
  } catch (err) {
    throw new ApiError(
      `Unable to reach the VidscenAi backend at ${API_BASE_URL}. Check your internet connection and backend service status. If the service is waking up, wait a moment and try again.`,
      { status: 0, detail: err instanceof Error ? err.message : String(err) }
    );
  }

  const contentType = response.headers.get("content-type") || "";
  const isJson = contentType.includes("application/json");
  const payload = isJson ? await response.json().catch(() => null) : await response.text().catch(() => "");

  if (!response.ok) {
    const fallback = `Request failed with status ${response.status}.`;
    const message = isJson
      ? extractErrorMessage(payload, fallback)
      : (typeof payload === "string" && payload.trim()) || fallback;
    throw new ApiError(message, { status: response.status, detail: message });
  }

  return payload;
}

export function checkHealth() {
  return request("/health", { method: "GET" });
}

export function listSessions() {
  return request("/api/v1/sessions", { method: "GET" });
}

export function getSession(sessionId) {
  return request(`/api/v1/sessions/${encodeURIComponent(sessionId)}`, { method: "GET" });
}

export function uploadSession(file) {
  const formData = new FormData();
  formData.append("file", file);
  return request("/api/v1/sessions/upload", {
    method: "POST",
    body: formData,
  });
}

export function ingestYoutubeSession(url, { authorized = true } = {}) {
  return request("/api/v1/sessions/youtube", {
    method: "POST",
    body: JSON.stringify({ url, authorized }),
  });
}

export function transcribeSession(sessionId) {
  return request(`/api/v1/sessions/${encodeURIComponent(sessionId)}/transcribe`, {
    method: "POST",
  });
}

export function summarizeSession(sessionId) {
  return request(`/api/v1/sessions/${encodeURIComponent(sessionId)}/summarize`, {
    method: "POST",
  });
}

export function analyzeSession(sessionId) {
  return request(`/api/v1/sessions/${encodeURIComponent(sessionId)}/analyze`, {
    method: "POST",
  });
}

export function generateSessionSummary(sessionId) {
  return request(`/api/v1/sessions/${encodeURIComponent(sessionId)}/summary`, {
    method: "POST",
  });
}

export function extractSessionDecisions(sessionId) {
  return request(`/api/v1/sessions/${encodeURIComponent(sessionId)}/decisions`, {
    method: "POST",
  });
}

export function extractSessionActionItems(sessionId) {
  return request(`/api/v1/sessions/${encodeURIComponent(sessionId)}/action-items`, {
    method: "POST",
  });
}

export function extractSessionOpenQuestions(sessionId) {
  return request(`/api/v1/sessions/${encodeURIComponent(sessionId)}/open-questions`, {
    method: "POST",
  });
}

export function getSessionQaHistory(sessionId) {
  return request(`/api/v1/sessions/${encodeURIComponent(sessionId)}/qa`, {
    method: "GET",
  });
}

export function askSessionQuestion(sessionId, { question, history = null, top_k = null }) {
  const body = { question };
  if (history !== null) body.history = history;
  if (top_k !== null) body.top_k = top_k;
  return request(`/api/v1/sessions/${encodeURIComponent(sessionId)}/qa`, {
    method: "POST",
    body: JSON.stringify(body),
  });
}
