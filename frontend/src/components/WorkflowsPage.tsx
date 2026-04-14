import { useState, useEffect } from 'react'
import ReactMarkdown from 'react-markdown'
import { Plus, GitBranch, Pencil, Trash2, Play, AlertCircle, UserPlus, UserMinus, ArrowRight, Layers } from 'lucide-react'
import type { Workflow, Agent, WorkflowRunResult } from '../types'
import { api } from '../api'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { Label } from '@/components/ui/label'
import { Avatar, AvatarFallback } from '@/components/ui/avatar'
import { Separator } from '@/components/ui/separator'
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogBody,
  DialogFooter,
} from '@/components/ui/dialog'
import { ScrollArea } from '@/components/ui/scroll-area'

type FormState = { name: string; description: string; mode: 'sequential' | 'parallel'; model: string; instructions: string[] }
const BLANK: FormState = { name: '', description: '', mode: 'sequential', model: 'gpt-4o-mini', instructions: [] }

function initials(name: string) {
  return name.split(/\s+/).slice(0, 2).map((w) => w[0]).join('').toUpperCase()
}

export default function WorkflowsPage() {
  const [workflows, setWorkflows] = useState<Workflow[]>([])
  const [agents, setAgents] = useState<Agent[]>([])
  const [showForm, setShowForm] = useState(false)
  const [editing, setEditing] = useState<Workflow | null>(null)
  const [form, setForm] = useState<FormState>(BLANK)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [membersWorkflow, setMembersWorkflow] = useState<Workflow | null>(null)
  const [runWorkflow, setRunWorkflow] = useState<Workflow | null>(null)
  const [runResult, setRunResult] = useState<WorkflowRunResult | null>(null)
  const [runMessage, setRunMessage] = useState('')
  const [running, setRunning] = useState(false)
  const [runError, setRunError] = useState('')

  useEffect(() => { load() }, [])

  async function load() {
    try {
      const [wf, ag] = await Promise.all([api.workflows.list(), api.agents.list()])
      setWorkflows(wf); setAgents(ag)
    } catch (e: any) { setError(e.message) }
  }

  const agentById = Object.fromEntries(agents.map((a) => [a.id, a]))

  function openCreate() { setForm(BLANK); setEditing(null); setError(''); setShowForm(true) }
  function openEdit(wf: Workflow) {
    setForm({ name: wf.name, description: wf.description, mode: wf.mode, model: wf.model, instructions: [...(wf.instructions ?? [])] })
    setEditing(wf); setError(''); setShowForm(true)
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault(); setSaving(true); setError('')
    try {
      const payload = { ...form, instructions: form.instructions.filter((i) => i.trim()) }
      if (editing) {
        const updated = await api.workflows.update(editing.id, payload)
        setWorkflows((prev) => prev.map((w) => (w.id === editing.id ? updated : w)))
      } else {
        const created = await api.workflows.create(payload)
        setWorkflows((prev) => [...prev, created])
      }
      setShowForm(false)
    } catch (e: any) { setError(e.message) }
    finally { setSaving(false) }
  }

  async function handleDelete(id: string, name: string) {
    if (!confirm(`Delete workflow "${name}"?`)) return
    try {
      await api.workflows.delete(id)
      setWorkflows((prev) => prev.filter((w) => w.id !== id))
    } catch (e: any) { alert(e.message) }
  }

  async function toggleAgent(wf: Workflow, agentId: string) {
    try {
      const has = wf.agent_ids.includes(agentId)
      const updated = has ? await api.workflows.removeAgent(wf.id, agentId) : await api.workflows.addAgent(wf.id, agentId)
      setWorkflows((prev) => prev.map((w) => (w.id === wf.id ? updated : w)))
      setMembersWorkflow(updated)
    } catch (e: any) { alert(e.message) }
  }

  async function handleRun(e: React.FormEvent) {
    e.preventDefault()
    if (!runWorkflow || !runMessage.trim()) return
    setRunning(true); setRunError(''); setRunResult(null)
    try {
      const result = await api.workflows.run(runWorkflow.id, runMessage.trim())
      setRunResult(result)
    } catch (e: any) { setRunError(e.message) }
    finally { setRunning(false) }
  }

  function addInstruction() { setForm((p) => ({ ...p, instructions: [...p.instructions, ''] })) }
  function setInstruction(i: number, val: string) {
    setForm((p) => { const ins = [...p.instructions]; ins[i] = val; return { ...p, instructions: ins } })
  }
  function removeInstruction(i: number) {
    setForm((p) => ({ ...p, instructions: p.instructions.filter((_, idx) => idx !== i) }))
  }

  return (
    <div className="flex flex-col flex-1 overflow-hidden">
      {/* Header */}
      <div className="flex items-center justify-between px-8 py-6 border-b border-zinc-800/60 flex-shrink-0">
        <div>
          <h1 className="text-xl font-semibold text-zinc-100">Workflows</h1>
          <p className="text-sm text-zinc-500 mt-0.5">Chain agents sequentially or run them in parallel</p>
        </div>
        <Button onClick={openCreate} size="sm" className="gap-1.5">
          <Plus className="h-3.5 w-3.5" /> New Workflow
        </Button>
      </div>

      {/* Body */}
      <ScrollArea className="flex-1">
        <div className="p-8">
          {error && (
            <div className="mb-6 flex items-center gap-2 rounded-lg border border-red-500/20 bg-red-500/10 px-4 py-3 text-sm text-red-400">
              <AlertCircle className="h-4 w-4 flex-shrink-0" /> {error}
            </div>
          )}

          {workflows.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-24 text-center">
              <div className="mb-4 flex h-16 w-16 items-center justify-center rounded-2xl border border-zinc-800 bg-zinc-900">
                <GitBranch className="h-7 w-7 text-zinc-500" />
              </div>
              <h3 className="text-base font-semibold text-zinc-300">No workflows yet</h3>
              <p className="mt-1 text-sm text-zinc-500">Create a workflow to chain agents together</p>
              <Button onClick={openCreate} size="sm" className="mt-5 gap-1.5">
                <Plus className="h-3.5 w-3.5" /> New Workflow
              </Button>
            </div>
          ) : (
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
              {workflows.map((wf) => (
                <div key={wf.id} className="flex flex-col rounded-xl border border-zinc-800 bg-zinc-900 hover:border-zinc-700 transition-colors duration-150">
                  <div className="p-5 pb-3">
                    <div className="flex items-start gap-3">
                      <div className="flex h-9 w-9 flex-shrink-0 items-center justify-center rounded-lg border border-zinc-800 bg-zinc-800/80">
                        <GitBranch className="h-4 w-4 text-emerald-400" />
                      </div>
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center gap-2 flex-wrap">
                          <h3 className="font-semibold text-zinc-100 text-sm">{wf.name}</h3>
                          <Badge variant={wf.mode === 'sequential' ? 'success' : 'warning'} className="text-[10px] px-1.5">
                            {wf.mode}
                          </Badge>
                          <Badge variant="secondary" className="text-[10px] px-1.5">{wf.model}</Badge>
                        </div>
                        <p className="text-xs text-zinc-400 leading-relaxed mt-1.5 line-clamp-2">{wf.description}</p>
                      </div>
                    </div>
                  </div>

                  {wf.agent_ids.length > 0 && (
                    <div className="px-5 pb-3">
                      <p className="text-[10px] font-semibold uppercase tracking-wider text-zinc-600 mb-2">
                        Agents ({wf.agent_ids.length}) — {wf.mode === 'sequential' ? 'in order' : 'in parallel'}
                      </p>
                      <div className="flex items-center gap-1 flex-wrap">
                        {wf.agent_ids.map((id, i) => (
                          <div key={id} className="flex items-center gap-1">
                            {i > 0 && wf.mode === 'sequential' && <ArrowRight className="h-2.5 w-2.5 text-zinc-600" />}
                            {i > 0 && wf.mode === 'parallel' && <span className="text-zinc-600 text-xs">·</span>}
                            <Badge variant="secondary" className="text-[10px] gap-1">
                              {wf.mode === 'sequential' && <span className="text-zinc-500">{i + 1}.</span>}
                              {agentById[id]?.name ?? id.slice(0, 8)}
                            </Badge>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  <div className="flex items-center gap-1.5 px-5 py-3 mt-auto border-t border-zinc-800/60 flex-wrap">
                    <Button size="sm" className="gap-1.5 h-7 text-xs" onClick={() => { setRunWorkflow(wf); setRunResult(null); setRunMessage(''); setRunError('') }}>
                      <Play className="h-3 w-3" /> Run
                    </Button>
                    <Button variant="ghost" size="sm" onClick={() => setMembersWorkflow(wf)} className="gap-1.5 text-zinc-400 hover:text-zinc-100 h-7 text-xs">
                      <Layers className="h-3 w-3" /> Agents
                    </Button>
                    <Button variant="ghost" size="sm" onClick={() => openEdit(wf)} className="gap-1.5 text-zinc-400 hover:text-zinc-100 h-7 text-xs">
                      <Pencil className="h-3 w-3" /> Edit
                    </Button>
                    <Button variant="ghost-destructive" size="sm" onClick={() => handleDelete(wf.id, wf.name)} className="gap-1.5 ml-auto h-7 text-xs">
                      <Trash2 className="h-3 w-3" /> Delete
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </ScrollArea>

      {/* Create / Edit Dialog */}
      <Dialog open={showForm} onOpenChange={(v) => { if (!v) setShowForm(false) }}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{editing ? `Edit Workflow — ${editing.name}` : 'Create New Workflow'}</DialogTitle>
          </DialogHeader>
          <form onSubmit={handleSubmit} className="flex flex-col flex-1 overflow-hidden">
            <DialogBody className="space-y-4">
              {error && (
                <div className="flex items-center gap-2 rounded-lg border border-red-500/20 bg-red-500/10 px-3 py-2 text-xs text-red-400">
                  <AlertCircle className="h-3.5 w-3.5 flex-shrink-0" /> {error}
                </div>
              )}
              <div className="grid grid-cols-2 gap-3">
                <div className="space-y-1.5">
                  <Label>Name *</Label>
                  <Input required value={form.name} onChange={(e) => setForm((p) => ({ ...p, name: e.target.value }))} placeholder="Research Pipeline" />
                </div>
                <div className="space-y-1.5">
                  <Label>Mode</Label>
                  <select value={form.mode} onChange={(e) => setForm((p) => ({ ...p, mode: e.target.value as any }))} className="flex h-9 w-full rounded-md border border-zinc-700 bg-zinc-900 px-3 py-1 text-sm text-zinc-100 focus:outline-none focus:ring-1 focus:ring-violet-500 focus:border-violet-500">
                    <option value="sequential">Sequential — chain outputs</option>
                    <option value="parallel">Parallel — run simultaneously</option>
                  </select>
                </div>
              </div>
              <div className="space-y-1.5">
                <Label>Description *</Label>
                <Textarea required rows={2} value={form.description} onChange={(e) => setForm((p) => ({ ...p, description: e.target.value }))} placeholder="Searches the web, then summarises the findings" />
              </div>
              <div className="space-y-1.5">
                <Label>Model</Label>
                <select value={form.model} onChange={(e) => setForm((p) => ({ ...p, model: e.target.value }))} className="flex h-9 w-full rounded-md border border-zinc-700 bg-zinc-900 px-3 py-1 text-sm text-zinc-100 focus:outline-none focus:ring-1 focus:ring-violet-500 focus:border-violet-500">
                  <option value="gpt-4o-mini">gpt-4o-mini</option>
                  <option value="gpt-4o">gpt-4o</option>
                </select>
              </div>
              <div className="space-y-2">
                <Label>Instructions</Label>
                {form.instructions.map((inst, i) => (
                  <div key={i} className="flex gap-2">
                    <Input value={inst} onChange={(e) => setInstruction(i, e.target.value)} placeholder={`Instruction ${i + 1}`} />
                    <Button type="button" variant="ghost" size="icon-sm" onClick={() => removeInstruction(i)} className="text-zinc-500 hover:text-red-400 flex-shrink-0">✕</Button>
                  </div>
                ))}
                <Button type="button" variant="ghost" size="sm" onClick={addInstruction} className="text-zinc-400 hover:text-zinc-200">
                  <Plus className="h-3 w-3 mr-1" /> Add Instruction
                </Button>
              </div>
            </DialogBody>
            <DialogFooter>
              <Button type="button" variant="ghost" onClick={() => setShowForm(false)}>Cancel</Button>
              <Button type="submit" disabled={saving}>{saving ? 'Saving…' : editing ? 'Save Changes' : 'Create Workflow'}</Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      {/* Manage Agents Dialog */}
      <Dialog open={!!membersWorkflow} onOpenChange={(v) => { if (!v) setMembersWorkflow(null) }}>
        <DialogContent wide>
          <DialogHeader>
            <DialogTitle>Manage Agents — {membersWorkflow?.name}</DialogTitle>
          </DialogHeader>
          <DialogBody className="py-4">
            {membersWorkflow && (
              <p className="mb-4 text-xs text-zinc-500 rounded-lg border border-zinc-800 bg-zinc-900/50 px-3 py-2">
                {membersWorkflow.mode === 'sequential'
                  ? 'Agents run in the order shown below (sequential mode).'
                  : 'All agents run simultaneously on the same input (parallel mode).'}
              </p>
            )}
            {agents.length === 0 ? (
              <div className="py-8 text-center text-sm text-zinc-500">No agents available. Create agents first.</div>
            ) : (
              <div className="space-y-2">
                {agents.map((a) => {
                  const idx = membersWorkflow?.agent_ids.indexOf(a.id) ?? -1
                  const has = idx !== -1
                  return (
                    <div key={a.id} className={`flex items-center gap-3 rounded-lg border px-4 py-3 transition-colors ${has ? 'border-violet-500/20 bg-violet-600/5' : 'border-zinc-800 hover:border-zinc-700'}`}>
                      {has && membersWorkflow?.mode === 'sequential' && (
                        <span className="flex h-5 w-5 items-center justify-center rounded-full bg-violet-600/20 text-[10px] font-bold text-violet-400 flex-shrink-0">{idx + 1}</span>
                      )}
                      <Avatar className="h-8 w-8 flex-shrink-0">
                        <AvatarFallback className={`text-xs font-bold ${has ? 'bg-violet-600/20 text-violet-400' : 'bg-zinc-800 text-zinc-400'}`}>
                          {initials(a.name)}
                        </AvatarFallback>
                      </Avatar>
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center gap-2">
                          <span className="text-sm font-medium text-zinc-200">{a.name}</span>
                          {a.role && <Badge variant="outline" className="text-[10px]">{a.role}</Badge>}
                        </div>
                        <p className="text-xs text-zinc-500 truncate">{a.description}</p>
                      </div>
                      <Button
                        variant={has ? 'ghost-destructive' : 'default'}
                        size="sm"
                        className="flex-shrink-0 gap-1.5"
                        onClick={() => membersWorkflow && toggleAgent(membersWorkflow, a.id)}
                      >
                        {has ? <><UserMinus className="h-3 w-3" /> Remove</> : <><UserPlus className="h-3 w-3" /> Add</>}
                      </Button>
                    </div>
                  )
                })}
              </div>
            )}
          </DialogBody>
        </DialogContent>
      </Dialog>

      {/* Run Workflow Dialog */}
      <Dialog open={!!runWorkflow} onOpenChange={(v) => { if (!v) setRunWorkflow(null) }}>
        <DialogContent wide>
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2">
              <Play className="h-4 w-4 text-violet-400" /> Run — {runWorkflow?.name}
            </DialogTitle>
          </DialogHeader>
          <DialogBody>
            <form onSubmit={handleRun} className="space-y-4">
              <div className="space-y-1.5">
                <Label>Message *</Label>
                <Textarea
                  required rows={3} value={runMessage} disabled={running}
                  onChange={(e) => setRunMessage(e.target.value)}
                  placeholder="What would you like the workflow to do?"
                />
              </div>
              {runError && (
                <div className="flex items-center gap-2 rounded-lg border border-red-500/20 bg-red-500/10 px-3 py-2 text-xs text-red-400">
                  <AlertCircle className="h-3.5 w-3.5 flex-shrink-0" /> {runError}
                </div>
              )}
              <div className="flex gap-2">
                <Button type="button" variant="ghost" onClick={() => setRunWorkflow(null)}>Cancel</Button>
                <Button type="submit" disabled={running || !runMessage.trim()} className="gap-1.5">
                  <Play className="h-3.5 w-3.5" />
                  {running ? 'Running…' : 'Run Workflow'}
                </Button>
              </div>
            </form>

            {runResult && (
              <div className="mt-6 space-y-4">
                <Separator />
                <div>
                  <div className="flex items-center gap-2 mb-3">
                    <h4 className="text-sm font-semibold text-zinc-200">Final Response</h4>
                    <Badge variant={runResult.mode === 'sequential' ? 'success' : 'warning'} className="text-[10px]">{runResult.mode}</Badge>
                  </div>
                  <div className="markdown-body rounded-lg border border-zinc-800 bg-zinc-900/60 p-4">
                    <ReactMarkdown>{runResult.final_response}</ReactMarkdown>
                  </div>
                </div>

                {runResult.steps.length > 1 && (
                  <div>
                    <h4 className="text-sm font-semibold text-zinc-200 mb-3">Steps</h4>
                    <div className="space-y-3">
                      {runResult.steps.map((step, i) => (
                        <div key={i} className="rounded-lg border border-zinc-800 bg-zinc-900/40 overflow-hidden">
                          <div className="flex items-center gap-2 px-4 py-2.5 border-b border-zinc-800 bg-zinc-900">
                            <span className="flex h-5 w-5 items-center justify-center rounded-full bg-violet-600/20 text-[10px] font-bold text-violet-400">{i + 1}</span>
                            <Badge variant="secondary" className="text-xs">{step.agent_name}</Badge>
                          </div>
                          {runResult.mode === 'sequential' && i > 0 && (
                            <div className="px-4 py-2 text-xs text-zinc-500 border-b border-zinc-800/60 bg-zinc-950/30">
                              <span className="font-medium text-zinc-600">Input: </span>
                              {step.input.slice(0, 120)}{step.input.length > 120 && '…'}
                            </div>
                          )}
                          <div className="markdown-body p-4">
                            <ReactMarkdown>{step.output}</ReactMarkdown>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}
          </DialogBody>
        </DialogContent>
      </Dialog>
    </div>
  )
}
