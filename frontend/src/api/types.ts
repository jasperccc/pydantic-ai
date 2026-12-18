export interface User {
  id: string
  email: string | null
  display_name: string
  role: string
  created_at: string
}

export interface UsageSummary {
  runs: number
  input_tokens: number
  output_tokens: number
  cost_usd: number
}

export interface Conversation {
  id: string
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
