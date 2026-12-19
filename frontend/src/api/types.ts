export interface User {
  id: string
  email: string | null
  display_name: string
  role: string
  created_at: string
  is_admin?: boolean
}

export interface UsageSummary {
  runs: number
  input_tokens: number
  output_tokens: number
  cost_usd: number
}

export interface Conversation {
  id: string
  project_id?: string | null
  title: string
  model: string
  status: string
  created_at: string
  updated_at: string
  last_run_at: string | null
  usage?: UsageSummary
}

export interface FileItem {
  id: string
  conversation_id: string
  run_id: string | null
  kind: 'input' | 'output'
  path: string
  filename: string
  mime: string
  size_bytes: number
  created_at: string
  updated_at: string
}

export interface AppConfig {
  default_model: string
  models: string[]
  max_upload_mb: number
  max_files_per_conversation: number
  max_total_upload_mb: number
  allowed_extensions: string[]
  daily_budget_usd: number
}

export interface PendingApproval {
  tool_call_id: string
  tool_name: string
  subject: string
  reason: string
  status: string
  expires_at: string
  seconds_left: number
}

export interface QuestionOption {
  label: string
  description: string | null
}

export interface Question {
  header: string
  question: string
  multi_select: boolean
  options: QuestionOption[]
}

export interface PendingQuestion {
  request_id: string
  questions: Question[]
}

export interface AnswerItem {
  header: string
  selected: string[]
  custom_answer?: string | null
}

export interface AnswerPayload {
  request_id?: string | null
  answers: AnswerItem[]
  cancelled?: boolean
}

export interface Checkpoint {
  step_index: number
  timestamp: string | null
  state: string | null
  message_count: number
}

export interface RunRecord {
  id: string
  status: 'queued' | 'running' | 'succeeded' | 'failed' | 'cancelled'
  model: string
  steps: number
  input_tokens: number
  output_tokens: number
  cost_usd: number
  duration_ms: number | null
  error_code: string | null
  error_message: string | null
  created_at: string | null
  finished_at: string | null
  checkpoints: Checkpoint[]
}

export interface RunState {
  active: boolean
  run_id: string | null
  status: 'queued' | 'running' | 'succeeded' | 'failed' | 'cancelled' | null
  started_at: string | null
  last_activity_at: string | null
  tool_calls: number
  text_chars: number
  queue_position: number | null
  pending_user_text: string | null
  pending_question: PendingQuestion | null
  error_code: string | null
  error_message: string | null
}

export interface NotificationItem {
  id: string
  conversation_id: string | null
  kind: string
  title: string
  body: string | null
  read_at: string | null
  created_at: string
}

export interface NotificationList {
  items: NotificationItem[]
  unread: number
}

export interface Project {
  archived: boolean
  id: string
  name: string
  description: string | null
  conversation_count?: number
  created_at: string
  updated_at: string
}

export interface TaskTemplate {
  id: string
  title: string
  category: string
  description: string
  needs_upload: boolean
  sample_file: string | null
  prompt: string
}

export interface MemoryFile {
  path: string
  name: string
  content: string
  truncated: boolean
  version: number
}

export interface UsageTotals {
  runs: number
  succeeded: number
  input_tokens: number
  output_tokens: number
  cost_usd: number
  avg_duration_ms: number
}

export interface UsageBreakdown {
  model: string
  prompt_version: string
  runs: number
  succeeded: number
  input_tokens: number
  output_tokens: number
  cost_usd: number
  avg_duration_ms: number
  avg_cost_usd: number
}

export interface DailyUsage {
  day: string
  runs: number
  cost_usd: number
  tokens: number
}

export interface UsageMe {
  days: number
  totals: UsageTotals
  breakdown: UsageBreakdown[]
  daily: DailyUsage[]
  daily_budget_usd: number
}

export interface TopUser {
  user_id: string
  email: string | null
  display_name: string | null
  runs: number
  cost_usd: number
  avg_duration_ms: number
}

export interface AdminOverview {
  days: number
  totals: UsageTotals & { active_users: number; users: number }
  breakdown: UsageBreakdown[]
  top_users: TopUser[]
  alerts: string[]
}

export interface EvalRecord {
  id: string
  label: string
  model: string | null
  prompt_version: string | null
  cases: number
  passed: number
  score: number
  avg_cost_usd: number
  avg_duration_ms: number
  details: Record<string, unknown>
  created_at: string
}
