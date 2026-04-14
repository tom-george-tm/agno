export interface Agent {
  id: string
  name: string
  role?: string
  description: string
  instructions: string[]
  model: string
  tool_ids: string[]
  reasoning: boolean
  planning: boolean
  stream: boolean
  created_at: string
}

export interface Team {
  id: string
  name: string
  description: string
  instructions?: string[]
  model: string
  agent_ids: string[]
  reasoning: boolean
  planning: boolean
  stream: boolean
  created_at: string
}

export interface ToolConfigSchema {
  [key: string]: { type: string; default: unknown; label: string }
}

export interface ToolType {
  tool_type: string
  label: string
  description: string
  config_schema: ToolConfigSchema
}

export interface Tool {
  id: string
  name: string
  description: string
  tool_type: string
  config: Record<string, unknown>
  created_at: string
}

export interface Workflow {
  id: string
  name: string
  description: string
  instructions: string[]
  agent_ids: string[]
  mode: 'sequential' | 'parallel'
  model: string
  created_at: string
}

export interface WorkflowStep {
  agent_name: string
  input: string
  output: string
}

export interface WorkflowRunResult {
  workflow_id: string
  workflow_name: string
  mode: string
  message: string
  final_response: string
  steps: WorkflowStep[]
}

export interface Session {
  id: string
  session_id: string
  team_id: string
  created_at: string
  last_active: string
  message_count: number
  response?: string
}

export interface RunMetrics {
  input_tokens?: number
  output_tokens?: number
  total_tokens?: number
  duration?: number
  time_to_first_token?: number
  cache_read_tokens?: number
}

export interface MemberResponse {
  agent_name: string
  content: string
  metrics?: RunMetrics
  is_streaming?: boolean
}

export interface ChatRun {
  run_id?: string
  user_message: string
  response: string
  reasoning?: string
  member_responses: MemberResponse[]
  created_at?: number
  metrics?: RunMetrics
}

export interface SessionHistory {
  session_id: string
  runs: ChatRun[]
}

export interface ChatResponse {
  session_id: string
  team_id: string
  message: string
  response: string
  member_responses: MemberResponse[]
  responded_at: string
}

export interface AgentRunAnalytics {
  agent_name: string
  input_tokens: number
  output_tokens: number
  total_tokens: number
  duration?: number
  time_to_first_token?: number
}

export interface RunAnalytics {
  run_id?: string
  user_message_preview: string
  input_tokens: number
  output_tokens: number
  total_tokens: number
  cache_read_tokens: number
  duration?: number
  time_to_first_token?: number
  created_at?: number
  agent_runs: AgentRunAnalytics[]
}

export interface SessionAnalytics {
  session_id: string
  session_metrics: {
    input_tokens?: number
    output_tokens?: number
    total_tokens?: number
    cache_read_tokens?: number
  }
  runs: RunAnalytics[]
}
