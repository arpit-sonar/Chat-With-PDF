const API_BASE = import.meta.env.VITE_API_BASE ?? "http://127.0.0.1:8000";

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.name = "ApiError";
    this.status = status; // 0 means the server could not be reached
  }
}

function extractMessage(body, fallback) {
  // FastAPI returns `detail` as a string for HTTPException,
  // but as a list of objects for request validation errors (422).
  if (typeof body?.detail === "string") return body.detail;
  if (Array.isArray(body?.detail)) return body.detail.map((d) => d.msg).join("; ");
  return fallback;
}

async function request(path, options = {}) {
  let response;
  try {
    response = await fetch(`${API_BASE}${path}`, options);
  } catch {
    throw new ApiError("Cannot reach the backend. Is the API server running?", 0);
  }

  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new ApiError(
      extractMessage(body, `Request failed with status ${response.status}`),
      response.status
    );
  }
  return body;
}

export const api = {
  health: () => request("/health"),

  listDocuments: () => request("/documents"),

  uploadDocument(file) {
    const formData = new FormData();
    formData.append("file", file);
    return request("/upload", { method: "POST", body: formData });
  },

  ask(question, documentId) {
    return request("/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question, document_id: documentId }),
    });
  },
};