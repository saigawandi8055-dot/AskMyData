export type ColumnType = "numeric" | "date" | "text" | "boolean";
export type ChartType = "bar" | "line" | "pie" | "table";
export type ConfidenceLabel = "High" | "Medium" | "Low";

export interface ColumnProfile {
  name: string;
  original_name: string;
  type: ColumnType;
  sql_type: string;
  null_count: number;
  null_pct: number;
  distinct_count: number;
  sample_values: string[];
  is_primary_key_candidate: boolean;
}

export interface TableProfile {
  name: string;
  original_name: string;
  row_count: number;
  columns: ColumnProfile[];
}

export interface Relationship {
  id: string;
  from_table: string;
  from_column: string;
  to_table: string;
  to_column: string;
  confidence: number;
  overlap_ratio: number;
  confirmed: boolean;
  source: "auto" | "user";
}

export interface DatasetSummary {
  id: string;
  name: string;
  source_type: "upload" | "sample";
  is_sample: boolean;
  table_count: number;
  total_rows: number;
  created_at: string;
  expires_at: string | null;
  tables: TableProfile[];
  relationships: Relationship[];
  example_questions: string[];
}

export interface DataQualityColumnIssue {
  table: string;
  column: string;
  null_pct: number;
  distinct_count: number;
  issue: string;
}

export interface DataQualitySummary {
  dataset_id: string;
  total_tables: number;
  total_rows: number;
  total_columns: number;
  overall_null_pct: number;
  duplicate_row_tables: string[];
  issues: DataQualityColumnIssue[];
}

export interface AmbiguityOption {
  id: string;
  label: string;
  definition: string;
}

export interface AmbiguousTerm {
  term: string;
  reason: string;
  options: AmbiguityOption[];
}

export interface ChartConfig {
  type: ChartType;
  x_key: string | null;
  y_keys: string[];
  reason: string;
}

export interface QueryResponse {
  status: "answer" | "clarification" | "unanswerable" | "blocked" | "error";
  history_id: string | null;
  question: string;
  pending_id: string | null;
  terms: AmbiguousTerm[];
  applied_glossary: { term: string; definition: string; source?: string }[];
  sql: string | null;
  explanation: string | null;
  assumptions: string[];
  confidence: number | null;
  confidence_label: ConfidenceLabel | null;
  columns: string[];
  rows: Record<string, unknown>[];
  row_count: number;
  truncated: boolean;
  execution_time_ms: number;
  chart: ChartConfig | null;
  warnings: string[];
  repair_attempts: number;
  llm_calls: number;
  cached: boolean;
  answered_without_ai?: boolean;
  demo_answer?: boolean;
  queue_wait_seconds?: number;
  history_feedback?: "correct" | "wrong" | null;
  client_elapsed_ms?: number;
  message: string | null;
  error_code: string | null;
  remaining_quota: number | null;
  daily_quota_cap: number | null;
}

export interface GlossaryEntry {
  id: string;
  dataset_id: string;
  term: string;
  definition: string;
  source: "user_choice" | "user_edit" | "manual";
  created_at: string;
  updated_at: string;
}

export interface HistoryItem {
  id: string;
  dataset_id: string;
  question: string;
  status: string;
  sql: string | null;
  explanation: string | null;
  assumptions: string[];
  confidence_label: string | null;
  row_count: number;
  execution_time_ms: number;
  chart_type: string | null;
  warnings: string[];
  repair_attempts: number;
  cached: boolean;
  feedback: string | null;
  feedback_note: string | null;
  created_at: string;
}

export interface QuotaInfo {
  used_today: number;
  cap: number;
  remaining: number;
  reset_date: string;
}

export interface MetricsSnapshot {
  questions_total: number;
  answers_total: number;
  clarifications_total: number;
  blocked_total: number;
  unanswerable_total: number;
  repairs_total: number;
  errors_total: number;
  cache_hits_total: number;
  avg_latency_ms: number;
  llm_calls_total: number;
  verified_queries_total: number;
  wrong_feedback_total: number;
  provider_usage?: Record<string, number>;
}

export interface AccountDataSummary {
  dataset_count: number;
  glossary_count: number;
  history_count: number;
  study_document_count: number;
}

export interface ProviderModelStatus {
  role: string;
  model: string;
  state: "healthy" | "cooling_down" | "failing" | "unconfigured";
  status_label?: string;
  verified?: boolean;
  checking?: boolean;
  last_reason: string | null;
  message?: string | null;
  cooldown_seconds_remaining: number;
  daily_remaining: number;
  daily_cap: number;
}

export interface ProvidersStatusResponse {
  provider: string;
  configured: boolean;
  models: ProviderModelStatus[];
  estimated_queue_wait_seconds: number;
}

export interface DeleteDataResponse {
  deleted_datasets: number;
  deleted_study_documents: number;
  account_deleted: boolean;
  message: string;
}

export interface PdfDetectedTable {
  id: string;
  table_name: string;
  page_number: number;
  page_end: number;
  merged: boolean;
  first_row_is_header: boolean;
  columns: string[];
  rows: string[][];
  row_count: number;
}

export interface PdfPreviewResponse {
  filename: string;
  page_count: number;
  warning: string;
  merge_notes: string[];
  tables: PdfDetectedTable[];
}

export interface StudyChunk {
  ref: string;
  page_number: number;
  title: string;
  text: string;
}

export interface StudyDocumentSummary {
  id: string;
  filename: string;
  file_type: string;
  page_count: number;
  truncated: boolean;
  truncation_note: string | null;
  chunks: StudyChunk[];
  cached_study_tabs: string[];
  cached_work_tabs: string[];
  created_at: string;
  expires_at: string | null;
}

export interface StudySourceCitation {
  ref: string;
  snippet: string;
  verified?: boolean;
}

export interface StudyTabResult {
  notice?: string;
  mode: "study" | "work";
  tab: string;
  focus_on: string;
  basic_mode?: boolean;
  data: {
    overview?: string;
    diagram_mermaid?: string;
    sections?: { title: string; summary: string; sources: StudySourceCitation[] }[];
    items?: {
      section_ref?: string;
      title?: string;
      point?: string;
      term?: string;
      topic?: string;
      definition?: string;
      why_it_matters?: string;
      marks?: string;
      question?: string;
      model_answer?: string;
      action?: string;
      owner?: string;
      deadline?: string;
      sources: StudySourceCitation[];
    }[];
  };
  verified_citations: number;
  flagged_citations: number;
  llm_calls: number;
  cached?: boolean;
  progress_log: string[];
  remaining_quota?: number;
  daily_quota_cap?: number;
}

export interface StudyChatMessage {
  id: string;
  document_id?: string;
  role: "user" | "assistant";
  content: string;
  citations: StudySourceCitation[];
  has_image?: boolean;
  image_name?: string | null;
  basic_mode?: boolean;
  image_requires_gemini?: boolean;
  created_at: string;
}

export interface StudyChatResponse {
  id?: string;
  user_message_id?: string;
  answer: string;
  citations: StudySourceCitation[];
  basic_mode: boolean;
  image_requires_gemini?: boolean;
  llm_calls: number;
  focus_on?: string;
  image_name?: string | null;
  remaining_quota?: number;
  daily_quota_cap?: number;
}

export interface StudyGlossaryEntry {
  id: string;
  document_id: string;
  term: string;
  definition: string;
  source_pages: string[];
  source: string;
  created_at: string;
  updated_at: string;
}

export interface UserProfile {
  id: string;
  email: string;
  name: string;
  auth_provider: string;
  is_guest: boolean;
}

export interface HealthInfo {
  status: string;
  app: string;
  env: string;
  llm_provider: string;
  llm_configured: boolean;
  auth_enabled: boolean;
  google_auth_enabled: boolean;
}

export interface WrongFeedbackItem {
  id: string;
  dataset_id: string;
  history_id: string;
  question: string;
  sql: string | null;
  verdict: string;
  note: string;
  created_at: string;
}

export interface TablePreview { columns: string[]; rows: Record<string, unknown>[]; total_rows: number; }
