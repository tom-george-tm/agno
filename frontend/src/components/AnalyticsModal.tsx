import { useState, useEffect } from 'react'
import { BarChart2, ChevronDown, ChevronRight, Zap, Clock, Database, ArrowUpDown } from 'lucide-react'
import type { Session, SessionAnalytics, RunAnalytics, AgentRunAnalytics } from '../types'
import { api } from '../api'
import { Badge } from '@/components/ui/badge'
import { Separator } from '@/components/ui/separator'
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogBody,
} from '@/components/ui/dialog'

interface Props {
  session: Session
  teamName: string
  onClose: () => void
}

function fmt(n?: number | null, decimals = 2) {
  if (n == null) return '—'
  return n.toFixed(decimals)
}

function fmtTokens(n?: number | null) {
  if (n == null || n === 0) return '—'
  return n.toLocaleString()
}

function fmtTime(ts?: number | null) {
  if (!ts) return '—'
  return new Date(ts * 1000).toLocaleTimeString()
}

export function AnalyticsModal({ session, teamName, onClose }: Props) {
  const [data, setData] = useState<SessionAnalytics | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [expandedRun, setExpandedRun] = useState<string | null>(null)

  useEffect(() => {
    api.sessions.analytics(session.session_id)
      .then(setData)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false))
  }, [session.session_id])

  const sm = data?.session_metrics ?? {}

  return (
    <Dialog open onOpenChange={(v) => { if (!v) onClose() }}>
      <DialogContent wide>
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <BarChart2 className="h-4 w-4 text-violet-400" />
            Analytics — {teamName}
          </DialogTitle>
        </DialogHeader>
        <DialogBody className="space-y-6">
          {loading && (
            <div className="flex justify-center py-10">
              <div className="flex gap-1">
                <span className="typing-dot" />
                <span className="typing-dot" />
                <span className="typing-dot" />
              </div>
            </div>
          )}
          {error && (
            <div className="rounded-lg border border-red-500/20 bg-red-500/10 px-4 py-3 text-sm text-red-400">{error}</div>
          )}

          {data && (
            <>
              {/* Session totals */}
              <section>
                <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-500 mb-3">Session Totals</h3>
                <div className="grid grid-cols-5 gap-3">
                  <StatCard icon={<Zap className="h-3 w-3" />} label="Total Tokens" value={fmtTokens(sm.total_tokens)} accent />
                  <StatCard icon={<ArrowUpDown className="h-3 w-3" />} label="Input" value={fmtTokens(sm.input_tokens)} />
                  <StatCard icon={<ArrowUpDown className="h-3 w-3 rotate-180" />} label="Output" value={fmtTokens(sm.output_tokens)} />
                  <StatCard icon={<Database className="h-3 w-3" />} label="Cache Read" value={fmtTokens(sm.cache_read_tokens)} dim={!sm.cache_read_tokens} />
                  <StatCard icon={<BarChart2 className="h-3 w-3" />} label="Messages" value={String(data.runs.length)} />
                </div>
              </section>

              <Separator />

              {/* Per-message breakdown */}
              <section>
                <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-500 mb-3">Per-Message Breakdown</h3>
                {data.runs.length === 0 ? (
                  <div className="py-8 text-center text-sm text-zinc-500">No messages yet.</div>
                ) : (
                  <div className="space-y-2">
                    {data.runs.map((run, i) => (
                      <RunRow
                        key={run.run_id ?? i}
                        run={run}
                        index={i}
                        expanded={expandedRun === (run.run_id ?? String(i))}
                        onToggle={() =>
                          setExpandedRun((prev) =>
                            prev === (run.run_id ?? String(i)) ? null : (run.run_id ?? String(i)),
                          )
                        }
                      />
                    ))}
                  </div>
                )}
              </section>
            </>
          )}
        </DialogBody>
      </DialogContent>
    </Dialog>
  )
}

function StatCard({ label, value, accent, dim, icon }: { label: string; value: string; accent?: boolean; dim?: boolean; icon?: React.ReactNode }) {
  return (
    <div className={`flex flex-col gap-1.5 rounded-lg border p-3 ${accent ? 'border-violet-500/30 bg-violet-500/10' : 'border-zinc-800 bg-zinc-900'} ${dim ? 'opacity-40' : ''}`}>
      {icon && <span className={accent ? 'text-violet-400' : 'text-zinc-500'}>{icon}</span>}
      <span className={`text-lg font-bold tabular-nums ${accent ? 'text-violet-300' : 'text-zinc-200'}`}>{value}</span>
      <span className="text-[10px] text-zinc-500">{label}</span>
    </div>
  )
}

function RunRow({ run, index, expanded, onToggle }: { run: RunAnalytics; index: number; expanded: boolean; onToggle: () => void }) {
  const hasAgents = run.agent_runs.length > 0

  return (
    <div className="rounded-lg border border-zinc-800 bg-zinc-900/50 overflow-hidden">
      {/* Header */}
      <div
        className={`flex items-center gap-3 px-4 py-3 ${hasAgents ? 'cursor-pointer hover:bg-zinc-800/40' : ''} transition-colors`}
        onClick={hasAgents ? onToggle : undefined}
      >
        <span className="flex h-5 w-5 items-center justify-center rounded-full bg-zinc-800 text-[10px] font-bold text-zinc-400 flex-shrink-0">
          {index + 1}
        </span>
        <span className="flex-1 text-sm text-zinc-300 truncate">{run.user_message_preview}</span>
        {run.created_at && (
          <span className="text-[10px] text-zinc-600 flex-shrink-0 flex items-center gap-1">
            <Clock className="h-2.5 w-2.5" /> {fmtTime(run.created_at)}
          </span>
        )}
        <div className="flex items-center gap-2 flex-shrink-0">
          <TokenPill label="in" value={run.input_tokens} />
          <TokenPill label="out" value={run.output_tokens} />
          <TokenPill label="total" value={run.total_tokens} accent />
          {run.duration != null && (
            <span className="text-[10px] text-zinc-500">{fmt(run.duration)}s</span>
          )}
          {hasAgents && (
            <span className="text-zinc-500">
              {expanded ? <ChevronDown className="h-3.5 w-3.5" /> : <ChevronRight className="h-3.5 w-3.5" />}
            </span>
          )}
        </div>
      </div>

      {/* TTFT */}
      {run.time_to_first_token != null && (
        <div className="px-4 pb-2.5 flex items-center gap-3 text-[10px] text-zinc-600">
          <span>TTFT: <span className="text-zinc-400 font-medium">{fmt(run.time_to_first_token)}s</span></span>
          {run.cache_read_tokens > 0 && (
            <Badge variant="secondary" className="text-[9px] py-0">{fmtTokens(run.cache_read_tokens)} cached</Badge>
          )}
        </div>
      )}

      {/* Agent sub-runs */}
      {expanded && hasAgents && (
        <div className="border-t border-zinc-800 bg-zinc-950/50">
          <div className="px-4 py-2 text-[10px] font-semibold uppercase tracking-wider text-zinc-600">
            Agent Responses
          </div>
          <div className="divide-y divide-zinc-800/60">
            {run.agent_runs.map((ar, j) => (
              <AgentRunRow key={j} ar={ar} />
            ))}
          </div>
        </div>
      )}
    </div>
  )
}

function AgentRunRow({ ar }: { ar: AgentRunAnalytics }) {
  return (
    <div className="flex items-center gap-3 px-4 py-2.5">
      <Badge variant="secondary" className="text-[10px] flex-shrink-0">{ar.agent_name}</Badge>
      <div className="flex items-center gap-2 ml-auto">
        <TokenPill label="in" value={ar.input_tokens} />
        <TokenPill label="out" value={ar.output_tokens} />
        <TokenPill label="total" value={ar.total_tokens} accent />
        {ar.duration != null && <span className="text-[10px] text-zinc-500">{fmt(ar.duration)}s</span>}
        {ar.time_to_first_token != null && <span className="text-[10px] text-zinc-600">TTFT {fmt(ar.time_to_first_token)}s</span>}
      </div>
    </div>
  )
}

function TokenPill({ label, value, accent }: { label: string; value: number; accent?: boolean }) {
  return (
    <span className={`inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-[10px] font-mono ${accent ? 'bg-violet-500/15 text-violet-400' : 'bg-zinc-800 text-zinc-400'}`}>
      <span className="text-zinc-600">{label}</span>
      {value.toLocaleString()}
    </span>
  )
}
