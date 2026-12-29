import type {
  AccountDataSummary,
  DataQualitySummary,
  DatasetSummary,
  DeleteDataResponse,
  GlossaryEntry,
  HealthInfo,
  HistoryItem,
  MetricsSnapshot,
  PdfPreviewResponse,
  ProvidersStatusResponse,
  QueryResponse,
  QuotaInfo,
  Relationship,
  StudyChatMessage,
  StudyChatResponse,
  StudyDocumentSummary,
  StudyGlossaryEntry,
  StudyTabResult,
  TablePreview,
  UserProfile,
  WrongFeedbackItem,
} from "./types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  if (!(init.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const resp = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers,
    credentials: "include",
    cache: "no-store",
  });
  if (!resp.ok) {
    let msg = `Request failed (${resp.status})`;
    try {
      const data = await resp.json();
      if (typeof data?.detail === "string") msg = data.detail;
      else if (typeof data?.detail?.message === "string") msg = data.detail.message;
      else if (typeof data?.message === "string") msg = data.message;
    } catch {
      // ignore json parse error
    }
    throw new ApiError(msg, resp.status);
  }
  return (await resp.json()) as T;
}

export const api = {
  baseUrl: API_BASE,
  health: () => request<HealthInfo>("/health"),
  providersStatus: (signal?: AbortSignal) => request<ProvidersStatusResponse>("/providers/status", { signal }),
  reconnectAI: (signal?: AbortSignal) => request<ProvidersStatusResponse & { message: string }>("/providers/reconnect", { method: "POST", signal }),
  metrics: () => request<MetricsSnapshot>("/metrics"),
  quota: () => request<QuotaInfo>("/quota"),
  wrongFeedback: (datasetId?: string) =>
    request<WrongFeedbackItem[]>(
      datasetId ? `/feedback/wrong?dataset_id=${encodeURIComponent(datasetId)}` : "/feedback/wrong"
    ),

  // Auth
  me: () => request<UserProfile>("/auth/me"),
  register: (email: string, password: string, name: string) =>
    request<{ user: UserProfile; token: string; message: string }>("/auth/register", {
      method: "POST",
      body: JSON.stringify({ email, password, name }),
    }),
  login: (email: string, password: string) =>
    request<{ user: UserProfile; token: string; message: string }>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  logout: () => request<{ message: string }>("/auth/logout", { method: "POST" }),
  dataSummary: () => request<AccountDataSummary>("/auth/data-summary"),
  deleteMyData: () => request<DeleteDataResponse>("/auth/data", { method: "DELETE" }),
  deleteMyAccount: () => request<DeleteDataResponse>("/auth/me", { method: "DELETE" }),

  // Datasets
  listDatasets: () => request<DatasetSummary[]>("/datasets"),
  loadSample: () => request<DatasetSummary>("/datasets/sample", { method: "POST" }),
  uploadDataset: (files: File[], name?: string) => {
    const fd = new FormData();
    files.forEach((f) => fd.append("files", f));
    if (name) fd.append("name", name);
    return request<DatasetSummary>("/datasets/upload", { method: "POST", body: fd });
  },
  previewPdf: (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return request<PdfPreviewResponse>("/datasets/pdf/preview", { method: "POST", body: fd });
  },
  confirmPdf: (
    name: string,
    tables: { table_name: string; include: boolean; first_row_is_header: boolean; rows: string[][] }[]
  ) =>
    request<DatasetSummary>("/datasets/pdf/confirm", {
      method: "POST",
      body: JSON.stringify({ name, tables }),
    }),
  getSchema: (id: string) => request<DatasetSummary>(`/datasets/${id}/schema`),
  updateRelationships: (id: string, relationships: Relationship[]) =>
    request<Relationship[]>(`/datasets/${id}/relationships`, {
      method: "PUT",
      body: JSON.stringify({ relationships }),
    }),
  previewTable: (id: string, table: string, signal?: AbortSignal) => request<TablePreview>(`/datasets/${id}/preview?table=${encodeURIComponent(table)}`, { signal }),
  getQuality: (id: string) => request<DataQualitySummary>(`/datasets/${id}/quality`),
  deleteDataset: (id: string) =>
    request<{ message: string }>(`/datasets/${id}`, { method: "DELETE" }),

  // Query pipeline
  ask: (id: string, question: string, previousHistoryId?: string, signal?: AbortSignal) =>
    request<QueryResponse>(`/datasets/${id}/ask`, {
      method: "POST",
      body: JSON.stringify({ question, previous_history_id: previousHistoryId }),
      signal,
    }),
  clarify: (
    id: string,
    pendingId: string,
    selections: { term: string; option_id?: string; label?: string; definition: string }[]
  ) =>
    request<QueryResponse>(`/datasets/${id}/clarify`, {
      method: "POST",
      body: JSON.stringify({ pending_id: pendingId, selections }),
    }),
  conversation: (id: string) => request<QueryResponse[]>(`/datasets/${id}/conversation`),
  history: (id: string) => request<HistoryItem[]>(`/datasets/${id}/history`),
  feedback: (id: string, historyId: string, verdict: "correct" | "wrong", note = "") =>
    request<{ id: string; verified_saved: boolean }>(`/datasets/${id}/feedback`, {
      method: "POST",
      body: JSON.stringify({ history_id: historyId, verdict, note }),
    }),

  // Glossary
  listGlossary: (id: string) => request<GlossaryEntry[]>(`/datasets/${id}/glossary`),
  addGlossary: (id: string, term: string, definition: string) =>
    request<GlossaryEntry>(`/datasets/${id}/glossary`, {
      method: "POST",
      body: JSON.stringify({ term, definition }),
    }),
  updateGlossary: (id: string, entryId: string, term: string, definition: string) =>
    request<GlossaryEntry>(`/datasets/${id}/glossary/${entryId}`, {
      method: "PUT",
      body: JSON.stringify({ term, definition }),
    }),
  deleteGlossary: (id: string, entryId: string) =>
    request<{ message: string }>(`/datasets/${id}/glossary/${entryId}`, {
      method: "DELETE",
    }),

  exportUrl: (datasetId: string, historyId: string, fmt: "csv" | "html" | "pdf") =>
    `${API_BASE}/datasets/${datasetId}/export/${historyId}?fmt=${fmt}`,

  // Study Corner
  listStudyDocs: () => request<StudyDocumentSummary[]>("/study"),
  uploadStudyDoc: (file: File | null, pastedText?: string, title?: string) => {
    const fd = new FormData();
    if (file) fd.append("file", file);
    if (pastedText) fd.append("pasted_text", pastedText);
    if (title) fd.append("title", title);
    return request<StudyDocumentSummary>("/study/upload", { method: "POST", body: fd });
  },
  getStudyDoc: (docId: string) => request<StudyDocumentSummary>(`/study/${docId}`),
  generateStudyTab: (
    docId: string,
    mode: "study" | "work",
    tab: string,
    focusOn = "",
    regenerate = false
  ) =>
    request<StudyTabResult>(`/study/${docId}/generate`, {
      method: "POST",
      body: JSON.stringify({ mode, tab, focus_on: focusOn, regenerate }),
    }),
  listStudyGlossary: (docId: string) => request<StudyGlossaryEntry[]>(`/study/${docId}/glossary`),
  upsertStudyGlossary: (docId: string, term: string, definition: string, sourcePages: string[] = []) =>
    request<StudyGlossaryEntry>(`/study/${docId}/glossary`, {
      method: "POST",
      body: JSON.stringify({ term, definition, source_pages: sourcePages }),
    }),
  deleteStudyGlossary: (docId: string, entryId: string) =>
    request<{ message: string }>(`/study/${docId}/glossary/${entryId}`, { method: "DELETE" }),
  deleteStudyDoc: (docId: string) =>
    request<{ message: string }>(`/study/${docId}`, { method: "DELETE" }),
  studyExportUrl: (docId: string, mode: "study" | "work") =>
    `${API_BASE}/study/${docId}/export?mode=${mode}`,
  listStudyChat: (docId: string) => request<StudyChatMessage[]>(`/study/${docId}/chat`),
  clearStudyChat: (docId: string) =>
    request<{ message: string }>(`/study/${docId}/chat`, { method: "DELETE" }),
  chatStudyDoc: (
    docId: string,
    payload: {
      message: string;
      focusOn?: string;
      history?: { role: string; content: string }[];
      image?: File | null;
      regenerate?: boolean;
      signal?: AbortSignal;
    }
  ) => {
    if (payload.image) {
      const fd = new FormData();
      fd.append("message", payload.message);
      fd.append("focus_on", payload.focusOn || "");
      fd.append("history_json", JSON.stringify(payload.history || []));
      if (payload.regenerate) fd.append("regenerate", "true");
      fd.append("image", payload.image);
      return request<StudyChatResponse>(`/study/${docId}/chat`, { method: "POST", body: fd, signal: payload.signal });
    }
    return request<StudyChatResponse>(`/study/${docId}/chat`, {
      method: "POST",
      signal: payload.signal,
      body: JSON.stringify({
        message: payload.message,
        focus_on: payload.focusOn || "",
        history: payload.history || [],
        regenerate: Boolean(payload.regenerate),
      }),
    });
  },
  chatStudyStandalone: (payload: {
    message: string;
    focusOn?: string;
    history?: { role: string; content: string }[];
    image?: File | null;
    regenerate?: boolean;
      signal?: AbortSignal;
  }) => {
    if (payload.image) {
      const fd = new FormData();
      fd.append("message", payload.message);
      fd.append("focus_on", payload.focusOn || "");
      fd.append("history_json", JSON.stringify(payload.history || []));
      if (payload.regenerate) fd.append("regenerate", "true");
      fd.append("image", payload.image);
      return request<StudyChatResponse>("/study/chat", { method: "POST", body: fd, signal: payload.signal });
    }
    return request<StudyChatResponse>("/study/chat", {
      method: "POST",
      signal: payload.signal,
      body: JSON.stringify({
        message: payload.message,
        focus_on: payload.focusOn || "",
        history: payload.history || [],
        regenerate: Boolean(payload.regenerate),
      }),
    });
  },
};
