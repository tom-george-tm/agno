import { useState, useEffect, useRef } from 'react'
import ReactMarkdown from 'react-markdown'
import {
  Plus, Trash2, BarChart2, Brain, ChevronDown, ChevronRight, Send,
  Users, MessageSquare, Bot, Sparkles, AlertCircle, Zap, Map
} from 'lucide-react'
import type { Team, Session, ChatRun, MemberResponse } from '../types'
import { api } from '../api'
import { AnalyticsModal } from './AnalyticsModal'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Avatar, AvatarFallback } from '@/components/ui/avatar'
import { ScrollArea } from '@/components/ui/scroll-area'
import { Separator } from '@/components/ui/separator'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import { cn } from '@/lib/utils'

function initials(name: string) {
  return name.split(/\s+/).slice(0, 2).map((w) => w[0]).join('').toUpperCase()
}

export default function ChatPage() {
  const [teams, setTeams] = useState<Team[]>([])
  const [selectedTeam, setSelectedTeam] = useState<Team | null>(null)
  const [sessions, setSessions] = useState<Session[]>([])
  const [selectedSession, setSelectedSession] = useState<Session | null>(null)
  const [history, setHistory] = useState<ChatRun[]>([])
  const [message, setMessage] = useState('')
  const [sending, setSending] = useState(false)
  const [loadingHistory, setLoadingHistory] = useState(false)
  const [error, setError] = useState('')
  const [analyticsSession, setAnalyticsSession] = useState<Session | null>(null)
  const [streamingRun, setStreamingRun] = useState<ChatRun | null>(null)
  const [isStreaming, setIsStreaming] = useState(false)
  const bottomRef = useRef<HTMLDivElement>(null)
  const inputRef = useRef<HTMLTextAreaElement>(null)
  const streamingRunRef = useRef<ChatRun | null>(null)

  useEffect(() => { api.teams.list().then(setTeams).catch(() => { }) }, [])

  useEffect(() => {
    if (!selectedTeam) return
    setSessions([]); setSelectedSession(null); setHistory([])
    api.sessions.list(selectedTeam.id).then(setSessions).catch(() => { })
  }, [selectedTeam])

  useEffect(() => {
    if (!selectedSession) return
    setLoadingHistory(true); setHistory([])
    api.sessions.history(selectedSession.session_id)
      .then((h) => setHistory(h.runs))
      .catch(() => setHistory([]))
      .finally(() => setLoadingHistory(false))
  }, [selectedSession])

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [history, sending, streamingRun])

  async function createSession() {
    if (!selectedTeam) return
    try {
      const s = await api.sessions.create(selectedTeam.id)
      setSessions((prev) => [s, ...prev])
      setSelectedSession(s); setHistory([])
    } catch (e: any) { alert(e.message) }
  }

  async function deleteSession(s: Session) {
    if (!confirm('Delete this session and all its history?')) return
    try {
      await api.sessions.delete(s.session_id)
      setSessions((prev) => prev.filter((x) => x.session_id !== s.session_id))
      if (selectedSession?.session_id === s.session_id) { setSelectedSession(null); setHistory([]) }
    } catch (e: any) { alert(e.message) }
  }

  async function sendMessage(e: React.FormEvent) {
    e.preventDefault()
    if (!selectedSession || !message.trim()) return
    const text = message.trim()
    setMessage(''); setSending(true); setError('')

    // 1. If not streaming, use standard POST
    if (!selectedTeam?.stream) {
      const optimistic: ChatRun = { user_message: text, response: '', member_responses: [] }
      setHistory((prev) => [...prev, optimistic])

      try {
        const res = await api.sessions.chat(selectedSession.session_id, text)
        setHistory((prev) => [
          ...prev.slice(0, -1),
          { user_message: text, response: res.response, member_responses: res.member_responses },
        ])
        setSessions((prev) => prev.map((s) => s.session_id === selectedSession.session_id ? { ...s, message_count: s.message_count + 1 } : s))
      } catch (e: any) {
        setError(e.message)
        setHistory((prev) => prev.slice(0, -1))
      } finally { setSending(false) }
      return
    }

    // 2. WebSocket Streaming Path
    setIsStreaming(true)
    streamingRunRef.current = { user_message: text, response: '', reasoning: '', member_responses: [] }
    setStreamingRun(streamingRunRef.current)

    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const ws = new WebSocket(`${protocol}//${window.location.host}/sessions/${selectedSession.session_id}/ws`)

    ws.onopen = () => {
      ws.send(JSON.stringify({ message: text }))
    }

    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data)
        if (!streamingRunRef.current) return;
        console.log("data", data)
        if (data.type === 'content') {
          // Only the team's final response streams visually
          streamingRunRef.current = {
            ...streamingRunRef.current,
            response: (streamingRunRef.current.response || '') + data.delta
          };
          setStreamingRun({ ...streamingRunRef.current });
        } else if (data.type === 'member_content') {
          // Collect silently in the ref — NOT shown during stream.
          // Member responses appear collapsed after completion.
          const idx = streamingRunRef.current.member_responses.findIndex(m => m.agent_name === data.agent_name);
          const newResponses = [...streamingRunRef.current.member_responses];
          if (idx > -1) {
            newResponses[idx] = { ...newResponses[idx], content: newResponses[idx].content + data.delta };
          } else {
            newResponses.push({ agent_name: data.agent_name, content: data.delta });
          }
          streamingRunRef.current = { ...streamingRunRef.current, member_responses: newResponses };
          // No setStreamingRun — UI stays clean during member streaming
        } else if (data.type === 'reasoning') {
          streamingRunRef.current = {
            ...streamingRunRef.current,
            reasoning: (streamingRunRef.current.reasoning || '') + data.delta
          };
          setStreamingRun({ ...streamingRunRef.current });
        } else if (data.type === 'completed') {
          const finalRun: ChatRun = {
            user_message: text,
            response: data.full_response || streamingRunRef.current.response,
            // Member responses collected in background appear collapsed here
            member_responses: streamingRunRef.current.member_responses,
            created_at: Date.now()
          }
          setHistory(prev => [...prev, finalRun])
          setSessions(prev => prev.map(s => s.session_id === selectedSession.session_id ? { ...s, message_count: s.message_count + 1 } : s))
          setStreamingRun(null)
          streamingRunRef.current = null
          setIsStreaming(false)
          setSending(false)
          ws.close()
        } else if (data.type === 'error') {
          setError(data.message)
          setStreamingRun(null)
          streamingRunRef.current = null
          setIsStreaming(false)
          setSending(false)
          ws.close()
        }
      } catch (err) {
        console.error('WS parse error', err)
      }
    }

    ws.onerror = (err) => {
      setError('WebSocket connection error')
      setIsStreaming(false)
      setSending(false)
      setStreamingRun(null)
    }
  }

  async function toggleTeamFlag(flag: 'stream' | 'planning') {
    if (!selectedTeam) return
    const updated = await api.teams.update(selectedTeam.id, { [flag]: !selectedTeam[flag] })
    setTeams((prev) => prev.map((t) => (t.id === updated.id ? updated : t)))
    setSelectedTeam(updated)
  }

  function handleKeyDown(e: React.KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      if (message.trim() && !sending) sendMessage(e as any)
    }
  }

  const teamById = Object.fromEntries(teams.map((t) => [t.id, t]))

  return (
    <div className="flex flex-1 overflow-hidden">
      {/* Teams panel */}
      <aside className="flex w-52 flex-shrink-0 flex-col border-r border-zinc-800/60">
        <div className="flex items-center gap-2 px-4 py-4 border-b border-zinc-800/60">
          <Users className="h-3.5 w-3.5 text-zinc-500" />
          <h2 className="text-xs font-semibold uppercase tracking-wider text-zinc-500">Teams</h2>
        </div>
        <ScrollArea className="flex-1">
          {teams.length === 0 ? (
            <div className="px-4 py-6 text-center text-xs text-zinc-600">No teams yet.</div>
          ) : (
            <div className="p-2 space-y-0.5">
              {teams.map((t) => (
                <button
                  key={t.id}
                  onClick={() => setSelectedTeam(t)}
                  className={cn(
                    'w-full rounded-lg px-3 py-2.5 text-left transition-colors',
                    selectedTeam?.id === t.id ? 'bg-violet-600/15 border border-violet-500/20' : 'hover:bg-zinc-800/60 border border-transparent',
                  )}
                >
                  <div className="flex items-center gap-2.5">
                    <Avatar className="h-7 w-7 flex-shrink-0">
                      <AvatarFallback className={cn('text-[10px] font-bold', selectedTeam?.id === t.id ? 'bg-violet-600/30 text-violet-300' : 'bg-zinc-800 text-zinc-400')}>
                        {initials(t.name)}
                      </AvatarFallback>
                    </Avatar>
                    <div className="min-w-0">
                      <p className={cn('text-xs font-medium truncate', selectedTeam?.id === t.id ? 'text-violet-300' : 'text-zinc-300')}>{t.name}</p>
                      <div className="flex items-center gap-1 mt-0.5 flex-wrap">
                        <span className="text-[10px] text-zinc-600">{t.agent_ids.length} agent{t.agent_ids.length !== 1 ? 's' : ''}</span>
                        {t.stream && <span className="text-[9px] px-1 rounded bg-blue-900/40 text-blue-400">stream</span>}
                        {t.planning && <span className="text-[9px] px-1 rounded bg-amber-900/40 text-amber-400">plan</span>}
                        {t.reasoning && <span className="text-[9px] px-1 rounded bg-purple-900/40 text-purple-400">reason</span>}
                      </div>
                    </div>
                  </div>
                </button>
              ))}
            </div>
          )}
        </ScrollArea>
      </aside>

      {/* Sessions panel */}
      <aside className="flex w-52 flex-shrink-0 flex-col border-r border-zinc-800/60">
        <div className="flex items-center justify-between px-4 py-4 border-b border-zinc-800/60">
          <div className="flex items-center gap-2">
            <MessageSquare className="h-3.5 w-3.5 text-zinc-500" />
            <h2 className="text-xs font-semibold uppercase tracking-wider text-zinc-500">Sessions</h2>
          </div>
          {selectedTeam && (
            <Tooltip>
              <TooltipTrigger asChild>
                <Button size="icon-sm" onClick={createSession} className="h-6 w-6">
                  <Plus className="h-3 w-3" />
                </Button>
              </TooltipTrigger>
              <TooltipContent>New session</TooltipContent>
            </Tooltip>
          )}
        </div>
        <ScrollArea className="flex-1">
          {!selectedTeam ? (
            <div className="px-4 py-6 text-center text-xs text-zinc-600">Select a team</div>
          ) : sessions.length === 0 ? (
            <div className="flex flex-col items-center gap-3 px-4 py-8 text-center">
              <p className="text-xs text-zinc-600">No sessions yet.</p>
              <Button size="sm" onClick={createSession} className="h-7 text-xs gap-1">
                <Plus className="h-3 w-3" /> Start Session
              </Button>
            </div>
          ) : (
            <div className="p-2 space-y-0.5">
              {sessions.map((s) => (
                <div
                  key={s.session_id}
                  onClick={() => setSelectedSession(s)}
                  className={cn(
                    'group relative rounded-lg px-3 py-2.5 cursor-pointer transition-colors',
                    selectedSession?.session_id === s.session_id ? 'bg-violet-600/15 border border-violet-500/20' : 'hover:bg-zinc-800/60 border border-transparent',
                  )}
                >
                  <div className="flex items-center gap-1.5 mb-1">
                    <MessageSquare className={cn('h-3 w-3 flex-shrink-0', selectedSession?.session_id === s.session_id ? 'text-violet-400' : 'text-zinc-600')} />
                    <span className={cn('text-xs font-mono font-medium truncate', selectedSession?.session_id === s.session_id ? 'text-violet-300' : 'text-zinc-400')}>
                      {s.session_id.slice(0, 8)}…
                    </span>
                  </div>
                  <p className="text-[10px] text-zinc-600">
                    {s.message_count} msg · {new Date(s.last_active).toLocaleDateString()}
                  </p>
                  {/* Action icons */}
                  <div className={cn('absolute right-2 top-1/2 -translate-y-1/2 flex items-center gap-0.5 transition-opacity', selectedSession?.session_id === s.session_id ? 'opacity-100' : 'opacity-0 group-hover:opacity-100')}>
                    <Tooltip>
                      <TooltipTrigger asChild>
                        <button
                          className="flex h-5 w-5 items-center justify-center rounded text-zinc-500 hover:text-zinc-300 hover:bg-zinc-700 transition-colors"
                          onClick={(e) => { e.stopPropagation(); setAnalyticsSession(s) }}
                        >
                          <BarChart2 className="h-2.5 w-2.5" />
                        </button>
                      </TooltipTrigger>
                      <TooltipContent>Analytics</TooltipContent>
                    </Tooltip>
                    <Tooltip>
                      <TooltipTrigger asChild>
                        <button
                          className="flex h-5 w-5 items-center justify-center rounded text-zinc-500 hover:text-red-400 hover:bg-red-950/60 transition-colors"
                          onClick={(e) => { e.stopPropagation(); deleteSession(s) }}
                        >
                          <Trash2 className="h-2.5 w-2.5" />
                        </button>
                      </TooltipTrigger>
                      <TooltipContent>Delete session</TooltipContent>
                    </Tooltip>
                  </div>
                </div>
              ))}
            </div>
          )}
        </ScrollArea>
      </aside>

      {/* Chat window */}
      <section className="flex flex-1 flex-col min-w-0 overflow-hidden">
        {!selectedSession ? (
          <div className="flex flex-1 flex-col items-center justify-center text-center p-8">
            <div className="mb-5 flex h-16 w-16 items-center justify-center rounded-2xl border border-zinc-800 bg-zinc-900">
              <Sparkles className="h-7 w-7 text-zinc-500" />
            </div>
            <h3 className="text-base font-semibold text-zinc-300">Start a conversation</h3>
            <p className="mt-1 text-sm text-zinc-500">Pick a team on the left, then open or create a session</p>
          </div>
        ) : (
          <>
            {/* Chat header */}
            <div className="flex items-center justify-between px-6 py-3.5 border-b border-zinc-800/60 flex-shrink-0">
              <div className="flex items-center gap-3">
                <Avatar className="h-8 w-8">
                  <AvatarFallback className="bg-violet-600/20 text-violet-400 text-xs font-bold">
                    {initials(teamById[selectedSession.team_id]?.name ?? 'T')}
                  </AvatarFallback>
                </Avatar>
                <div>
                  <p className="text-sm font-semibold text-zinc-100">
                    {teamById[selectedSession.team_id]?.name ?? 'Team'}
                  </p>
                  <p className="text-[10px] text-zinc-500 font-mono">{selectedSession.session_id.slice(0, 16)}…</p>
                </div>
                <Badge variant="secondary" className="text-[10px] ml-1">
                  {selectedSession.message_count} messages
                </Badge>
              </div>
              <div className="flex items-center gap-2">
                {/* Stream toggle */}
                <Tooltip>
                  <TooltipTrigger asChild>
                    <button
                      onClick={() => toggleTeamFlag('stream')}
                      className={cn(
                        'flex items-center gap-1.5 rounded-md px-2.5 py-1.5 text-[11px] font-medium transition-colors border',
                        selectedTeam?.stream
                          ? 'bg-blue-600/15 border-blue-500/30 text-blue-400 hover:bg-blue-600/25'
                          : 'border-zinc-700 text-zinc-500 hover:text-zinc-300 hover:border-zinc-600'
                      )}
                    >
                      <Zap className="h-3 w-3" /> Stream
                    </button>
                  </TooltipTrigger>
                  <TooltipContent>Toggle streaming responses</TooltipContent>
                </Tooltip>

                {/* Planning toggle */}
                <Tooltip>
                  <TooltipTrigger asChild>
                    <button
                      onClick={() => toggleTeamFlag('planning')}
                      className={cn(
                        'flex items-center gap-1.5 rounded-md px-2.5 py-1.5 text-[11px] font-medium transition-colors border',
                        selectedTeam?.planning
                          ? 'bg-amber-600/15 border-amber-500/30 text-amber-400 hover:bg-amber-600/25'
                          : 'border-zinc-700 text-zinc-500 hover:text-zinc-300 hover:border-zinc-600'
                      )}
                    >
                      <Map className="h-3 w-3" /> Planning
                    </button>
                  </TooltipTrigger>
                  <TooltipContent>Toggle planning mode (history context + token limit)</TooltipContent>
                </Tooltip>

                <Button
                  variant="ghost"
                  size="sm"
                  className="gap-1.5 text-zinc-400 hover:text-zinc-100 h-7 text-xs"
                  onClick={() => setAnalyticsSession(selectedSession)}
                >
                  <BarChart2 className="h-3 w-3" /> Analytics
                </Button>
              </div>
            </div>

            {/* Messages */}
            <ScrollArea className="flex-1">
              <div className="px-6 py-4 space-y-4">
                {loadingHistory ? (
                  <div className="flex justify-center py-12">
                    <div className="flex gap-1">
                      <span className="typing-dot" />
                      <span className="typing-dot" />
                      <span className="typing-dot" />
                    </div>
                  </div>
                ) : history.length === 0 && !streamingRun ? (
                  <div className="flex flex-col items-center justify-center py-16 text-center">
                    <Bot className="h-10 w-10 text-zinc-700 mb-3" />
                    <p className="text-sm text-zinc-500">No messages yet.</p>
                    <p className="text-xs text-zinc-600 mt-1">Say something to get started!</p>
                  </div>
                ) : (
                  <>
                    {history.map((run, i) => <ChatRunView key={run.run_id ?? i} run={run} />)}
                    {streamingRun && <ChatRunView run={streamingRun} isStreaming={true} />}
                  </>
                )}

                {sending && !isStreaming && (
                  <div className="flex items-end gap-3">
                    <Avatar className="h-7 w-7 flex-shrink-0">
                      <AvatarFallback className="bg-violet-600/20 text-violet-400 text-[10px] font-bold">AI</AvatarFallback>
                    </Avatar>
                    <div className="rounded-2xl rounded-bl-sm bg-zinc-800 px-4 py-3 border border-zinc-700/50">
                      <div className="flex gap-1 items-center">
                        <span className="typing-dot" />
                        <span className="typing-dot" />
                        <span className="typing-dot" />
                      </div>
                    </div>
                  </div>
                )}

                {error && (
                  <div className="flex items-center gap-2 rounded-lg border border-red-500/20 bg-red-500/10 px-4 py-3 text-sm text-red-400">
                    <AlertCircle className="h-4 w-4 flex-shrink-0" /> {error}
                  </div>
                )}
                <div ref={bottomRef} />
              </div>
            </ScrollArea>

            {/* Input bar */}
            <form onSubmit={sendMessage} className="flex-shrink-0 border-t border-zinc-800/60 bg-zinc-950/80 px-6 py-4">
              <div className="flex items-end gap-3 rounded-xl border border-zinc-700 bg-zinc-900 px-4 py-3 focus-within:border-violet-500/50 transition-colors">
                <textarea
                  ref={inputRef}
                  className="flex-1 resize-none bg-transparent text-sm text-zinc-100 placeholder:text-zinc-500 focus:outline-none max-h-32 min-h-[20px]"
                  placeholder="Message the team… (Enter to send, Shift+Enter for newline)"
                  value={message}
                  rows={1}
                  disabled={sending}
                  onChange={(e) => {
                    setMessage(e.target.value)
                    e.target.style.height = 'auto'
                    e.target.style.height = Math.min(e.target.scrollHeight, 128) + 'px'
                  }}
                  onKeyDown={handleKeyDown}
                />
                <Button
                  type="submit"
                  size="icon"
                  disabled={sending || !message.trim()}
                  className="h-8 w-8 flex-shrink-0 rounded-lg"
                >
                  <Send className="h-3.5 w-3.5" />
                </Button>
              </div>
            </form>
          </>
        )}
      </section>

      {/* Analytics modal */}
      {analyticsSession && (
        <AnalyticsModal
          session={analyticsSession}
          teamName={teamById[analyticsSession.team_id]?.name ?? 'Team'}
          onClose={() => setAnalyticsSession(null)}
        />
      )}
    </div>
  )
}

function ChatRunView({ run, isStreaming }: { run: ChatRun, isStreaming?: boolean }) {
  const [expanded, setExpanded] = useState(isStreaming) // Auto-expand during stream
  const [reasoningExpanded, setReasoningExpanded] = useState(isStreaming)
  const hasMembers = run.member_responses.length > 0

  // Keep expanded while streaming
  useEffect(() => {
    if (isStreaming) {
      setExpanded(true)
      setReasoningExpanded(true)
    }
  }, [isStreaming])

  return (
    <div className="space-y-3 chat-message-in">
      {/* User bubble */}
      <div className="flex justify-end">
        <div className="max-w-[75%] rounded-2xl rounded-br-sm bg-violet-600 px-4 py-3 shadow-sm shadow-violet-900/30">
          <p className="text-sm text-white leading-relaxed">{run.user_message}</p>
        </div>
      </div>

      {/* Team response */}
      {(run.response || run.reasoning) && (
        <div className="flex items-end gap-3">
          <Avatar className="h-7 w-7 flex-shrink-0">
            <AvatarFallback className="bg-violet-600/20 text-violet-400 text-[10px] font-bold">AI</AvatarFallback>
          </Avatar>
          <div className="max-w-[80%] space-y-2">
            {/* Reasoning block */}
            {run.reasoning && (
              <div className="rounded-lg border border-zinc-800 bg-zinc-900/40 overflow-hidden">
                <button
                  onClick={() => setReasoningExpanded(!reasoningExpanded)}
                  className="flex w-full items-center gap-2 px-3 py-1.5 text-[10px] font-medium text-zinc-500 hover:bg-zinc-800/50 transition-colors"
                >
                  <Brain className={cn("h-3 w-3", isStreaming && "animate-pulse text-violet-400")} />
                  <span>Thinking...</span>
                  {reasoningExpanded ? <ChevronDown className="ml-auto h-2.5 w-2.5" /> : <ChevronRight className="ml-auto h-2.5 w-2.5" />}
                </button>
                {reasoningExpanded && (
                  <div className="px-3 pb-3 pt-1 text-xs text-zinc-400 italic font-serif border-t border-zinc-800/30 whitespace-pre-wrap">
                    {run.reasoning}
                    {isStreaming && <span className="streaming-cursor ml-1" />}
                  </div>
                )}
              </div>
            )}

            {/* Answer bubble */}
            <div className={cn(
              "rounded-2xl rounded-bl-sm bg-zinc-800 px-4 py-3 border border-zinc-700/50 shadow-sm",
              isStreaming && !run.response && "animate-pulse"
            )}>
              {run.response ? (
                <div className="markdown-body">
                  <ReactMarkdown
                    components={{
                      p: ({ children }) => <p>{children}{isStreaming && <span className="streaming-cursor ml-1" />}</p>,
                      li: ({ children }) => <li>{children}{isStreaming && <span className="streaming-cursor ml-1" />}</li>,
                      h1: ({ children }) => <h1>{children}{isStreaming && <span className="streaming-cursor ml-1" />}</h1>,
                      h2: ({ children }) => <h2>{children}{isStreaming && <span className="streaming-cursor ml-1" />}</h2>,
                      h3: ({ children }) => <h3>{children}{isStreaming && <span className="streaming-cursor ml-1" />}</h3>,
                    }}
                  >
                    {run.response}
                  </ReactMarkdown>
                </div>
              ) : isStreaming ? (
                <div className="flex gap-1 py-1">
                  <span className="typing-dot" />
                  <span className="typing-dot" />
                  <span className="typing-dot" />
                </div>
              ) : null}
              {run.metrics?.total_tokens != null && (
                <p className="mt-2 text-[10px] text-zinc-600">
                  {run.metrics.total_tokens.toLocaleString()} tokens
                  {run.metrics.duration != null && ` · ${run.metrics.duration.toFixed(1)}s`}
                </p>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Agent responses collapsible */}
      {hasMembers && (
        <div className="ml-10">
          <button
            onClick={() => setExpanded((p) => !p)}
            className="flex items-center gap-1.5 text-xs text-zinc-500 hover:text-zinc-300 transition-colors"
          >
            {expanded ? <ChevronDown className="h-3 w-3" /> : <ChevronRight className="h-3 w-3" />}
            Agent Responses ({run.member_responses.length})
          </button>
          {expanded && (
            <div className="mt-2 space-y-2">
              {run.member_responses.map((mr, i) => (
                <AgentResponseCard key={i} mr={mr} />
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  )
}

function AgentResponseCard({ mr }: { mr: MemberResponse }) {
  return (
    <div className="rounded-lg border border-zinc-800 bg-zinc-900/60 overflow-hidden">
      <div className="flex items-center justify-between px-3 py-2 border-b border-zinc-800/60 bg-zinc-900">
        <div className="flex items-center gap-2">
          <Bot className="h-3 w-3 text-zinc-500" />
          <Badge variant="secondary" className="text-[10px]">{mr.agent_name}</Badge>
        </div>
        {mr.metrics?.total_tokens != null && (
          <span className="text-[10px] text-zinc-600">
            {mr.metrics.total_tokens.toLocaleString()} tokens
            {mr.metrics.duration != null && ` · ${mr.metrics.duration.toFixed(1)}s`}
          </span>
        )}
      </div>
      <div className="markdown-body p-3">
        <ReactMarkdown
          components={{
            p: ({ children }) => <p>{children}{mr.is_streaming && <span className="streaming-cursor ml-1" />}</p>,
            li: ({ children }) => <li>{children}{mr.is_streaming && <span className="streaming-cursor ml-1" />}</li>,
            h3: ({ children }) => <h3>{children}{mr.is_streaming && <span className="streaming-cursor ml-1" />}</h3>,
          }}
        >
          {mr.content}
        </ReactMarkdown>
      </div>
    </div>
  )
}
