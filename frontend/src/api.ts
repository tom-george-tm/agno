import type {
  Agent,
  Team,
  Tool,
  ToolType,
  Workflow,
  WorkflowRunResult,
  Session,
  SessionHistory,
  ChatResponse,
  SessionAnalytics,
} from './types'

async function req<T>(method: string, path: string, body?: unknown): Promise<T> {
  const res = await fetch(path, {
    method,
    headers: body !== undefined ? { 'Content-Type': 'application/json' } : {},
    body: body !== undefined ? JSON.stringify(body) : undefined,
  })
  if (!res.ok) {
    let detail = res.statusText
    try {
      const err = await res.json()
      detail = err.detail || detail
    } catch {}
    throw new Error(detail)
  }
  if (res.status === 204) return undefined as T
  return res.json()
}

export const api = {
  agents: {
    list: () => req<Agent[]>('GET', '/agents'),
    create: (d: Omit<Agent, 'id' | 'created_at'>) => req<Agent>('POST', '/agents', d),
    update: (id: string, d: Partial<Omit<Agent, 'id' | 'created_at'>>) =>
      req<Agent>('PATCH', `/agents/${id}`, d),
    delete: (id: string) => req<void>('DELETE', `/agents/${id}`),
  },

  teams: {
    list: () => req<Team[]>('GET', '/teams'),
    create: (d: Omit<Team, 'id' | 'agent_ids' | 'created_at'>) => req<Team>('POST', '/teams', d),
    update: (id: string, d: Partial<Omit<Team, 'id' | 'agent_ids' | 'created_at'>>) =>
      req<Team>('PATCH', `/teams/${id}`, d),
    delete: (id: string) => req<void>('DELETE', `/teams/${id}`),
    addAgent: (teamId: string, agentId: string) =>
      req<Team>('POST', `/teams/${teamId}/agents/${agentId}`),
    removeAgent: (teamId: string, agentId: string) =>
      req<Team>('DELETE', `/teams/${teamId}/agents/${agentId}`),
  },

  tools: {
    types: () => req<ToolType[]>('GET', '/tools/types'),
    list: () => req<Tool[]>('GET', '/tools'),
    create: (d: Omit<Tool, 'id' | 'created_at'>) => req<Tool>('POST', '/tools', d),
    update: (id: string, d: Partial<Pick<Tool, 'name' | 'description' | 'config'>>) =>
      req<Tool>('PATCH', `/tools/${id}`, d),
    delete: (id: string) => req<void>('DELETE', `/tools/${id}`),
  },

  workflows: {
    list: () => req<Workflow[]>('GET', '/workflows'),
    create: (d: Omit<Workflow, 'id' | 'agent_ids' | 'created_at'>) =>
      req<Workflow>('POST', '/workflows', d),
    update: (id: string, d: Partial<Omit<Workflow, 'id' | 'agent_ids' | 'created_at'>>) =>
      req<Workflow>('PATCH', `/workflows/${id}`, d),
    delete: (id: string) => req<void>('DELETE', `/workflows/${id}`),
    addAgent: (workflowId: string, agentId: string) =>
      req<Workflow>('POST', `/workflows/${workflowId}/agents/${agentId}`),
    removeAgent: (workflowId: string, agentId: string) =>
      req<Workflow>('DELETE', `/workflows/${workflowId}/agents/${agentId}`),
    run: (workflowId: string, message: string) =>
      req<WorkflowRunResult>('POST', `/workflows/${workflowId}/run`, { message }),
  },

  sessions: {
    list: (teamId?: string) =>
      req<Session[]>('GET', `/sessions${teamId ? `?team_id=${teamId}` : ''}`),
    create: (teamId: string) => req<Session>('POST', '/sessions', { team_id: teamId }),
    delete: (sessionId: string) => req<void>('DELETE', `/sessions/${sessionId}`),
    history: (sessionId: string) => req<SessionHistory>('GET', `/sessions/${sessionId}/history`),
    analytics: (sessionId: string) =>
      req<SessionAnalytics>('GET', `/sessions/${sessionId}/analytics`),
    chat: (sessionId: string, message: string) =>
      req<ChatResponse>('POST', `/sessions/${sessionId}/chat`, { message }),
    // persistMemory: commented out — Cognee/Neo4j disabled
    // persistMemory: (sessionId: string) =>
    //   req<{ session_id: string; turns_ingested: number; status: string }>(
    //     'POST',
    //     `/sessions/${sessionId}/persist-memory`,
    //   ),
  },
}
