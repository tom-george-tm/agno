import { useState, useEffect } from 'react'
import { Plus, Bot, Wrench, Pencil, Trash2, ChevronDown, AlertCircle } from 'lucide-react'
import type { Agent, Tool } from '../types'
import { api } from '../api'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { Label } from '@/components/ui/label'
import { Avatar, AvatarFallback } from '@/components/ui/avatar'
import { Switch } from '@/components/ui/switch'
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogBody,
  DialogFooter,
} from '@/components/ui/dialog'
import { ScrollArea } from '@/components/ui/scroll-area'

type FormState = {
  name: string
  role: string
  description: string
  model: string
  instructions: string[]
  reasoning: boolean
  planning: boolean
  stream: boolean
  tool_ids: string[]
}

const BLANK: FormState = {
  name: '',
  role: '',
  description: '',
  model: 'gpt-4o-mini',
  instructions: [''],
  reasoning: false,
  planning: false,
  stream: false,
  tool_ids: [],
}

function initials(name: string) {
  return name
    .split(/\s+/)
    .slice(0, 2)
    .map((w) => w[0])
    .join('')
    .toUpperCase()
}

export default function AgentsPage() {
  const [agents, setAgents] = useState<Agent[]>([])
  const [tools, setTools] = useState<Tool[]>([])
  const [showForm, setShowForm] = useState(false)
  const [editing, setEditing] = useState<Agent | null>(null)
  const [form, setForm] = useState<FormState>(BLANK)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [deleting, setDeleting] = useState<string | null>(null)

  useEffect(() => { load() }, [])

  async function load() {
    try {
      const [ag, tl] = await Promise.all([api.agents.list(), api.tools.list()])
      setAgents(ag)
      setTools(tl)
    } catch (e: any) { setError(e.message) }
  }

  const toolById = Object.fromEntries(tools.map((t) => [t.id, t]))

  function openCreate() {
    setForm(BLANK); setEditing(null); setError(''); setShowForm(true)
  }

  function openEdit(a: Agent) {
    setForm({
      name: a.name, role: a.role ?? '', description: a.description, model: a.model,
      instructions: a.instructions.length ? [...a.instructions] : [''],
      reasoning: a.reasoning ?? false,
      planning: a.planning ?? false,
      stream: a.stream ?? false,
      tool_ids: [...(a.tool_ids ?? [])],
    })
    setEditing(a); setError(''); setShowForm(true)
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    setSaving(true); setError('')
    try {
      const payload = {
        name: form.name, role: form.role || undefined, description: form.description,
        model: form.model, instructions: form.instructions.filter((i) => i.trim()),
        reasoning: form.reasoning,
        planning: form.planning,
        stream: form.stream,
        tool_ids: form.tool_ids,
      }
      if (editing) {
        const updated = await api.agents.update(editing.id, payload)
        setAgents((prev) => prev.map((a) => (a.id === editing.id ? updated : a)))
      } else {
        const created = await api.agents.create(payload)
        setAgents((prev) => [...prev, created])
      }
      setShowForm(false)
    } catch (e: any) { setError(e.message) }
    finally { setSaving(false) }
  }

  async function handleDelete(id: string) {
    setDeleting(id)
    try {
      await api.agents.delete(id)
      setAgents((prev) => prev.filter((a) => a.id !== id))
    } catch (e: any) { alert(e.message) }
    finally { setDeleting(null) }
  }

  function setInstruction(i: number, val: string) {
    setForm((prev) => { const ins = [...prev.instructions]; ins[i] = val; return { ...prev, instructions: ins } })
  }
  function addInstruction() { setForm((p) => ({ ...p, instructions: [...p.instructions, ''] })) }
  function removeInstruction(i: number) {
    setForm((p) => ({ ...p, instructions: p.instructions.filter((_, idx) => idx !== i) }))
  }
  function toggleTool(toolId: string) {
    setForm((p) => ({
      ...p,
      tool_ids: p.tool_ids.includes(toolId) ? p.tool_ids.filter((id) => id !== toolId) : [...p.tool_ids, toolId],
    }))
  }

  return (
    <div className="flex flex-col flex-1 overflow-hidden">
      {/* Page header */}
      <div className="flex items-center justify-between px-8 py-6 border-b border-zinc-800/60 flex-shrink-0">
        <div>
          <h1 className="text-xl font-semibold text-zinc-100">Agents</h1>
          <p className="text-sm text-zinc-500 mt-0.5">Configure AI agents with roles, instructions, and tools</p>
        </div>
        <Button onClick={openCreate} size="sm" className="gap-1.5">
          <Plus className="h-3.5 w-3.5" />
          New Agent
        </Button>
      </div>

      {/* Body */}
      <ScrollArea className="flex-1">
        <div className="p-8">
          {error && (
            <div className="mb-6 flex items-center gap-2 rounded-lg border border-red-500/20 bg-red-500/10 px-4 py-3 text-sm text-red-400">
              <AlertCircle className="h-4 w-4 flex-shrink-0" />
              {error}
            </div>
          )}

          {agents.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-24 text-center">
              <div className="mb-4 flex h-16 w-16 items-center justify-center rounded-2xl border border-zinc-800 bg-zinc-900">
                <Bot className="h-7 w-7 text-zinc-500" />
              </div>
              <h3 className="text-base font-semibold text-zinc-300">No agents yet</h3>
              <p className="mt-1 text-sm text-zinc-500">Create your first agent to get started</p>
              <Button onClick={openCreate} size="sm" className="mt-5 gap-1.5">
                <Plus className="h-3.5 w-3.5" /> New Agent
              </Button>
            </div>
          ) : (
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
              {agents.map((agent) => (
                <AgentCard
                  key={agent.id}
                  agent={agent}
                  toolById={toolById}
                  onEdit={() => openEdit(agent)}
                  onDelete={() => handleDelete(agent.id)}
                  deleting={deleting === agent.id}
                />
              ))}
            </div>
          )}
        </div>
      </ScrollArea>

      {/* Create / Edit Dialog */}
      <Dialog open={showForm} onOpenChange={(v) => { if (!v) setShowForm(false) }}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{editing ? `Edit Agent — ${editing.name}` : 'Create New Agent'}</DialogTitle>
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
                  <Label htmlFor="name">Name *</Label>
                  <Input id="name" required value={form.name} onChange={(e) => setForm((p) => ({ ...p, name: e.target.value }))} placeholder="Customer Support Agent" />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="role">Role</Label>
                  <Input id="role" value={form.role} onChange={(e) => setForm((p) => ({ ...p, role: e.target.value }))} placeholder="Expert Analyst" />
                </div>
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="desc">Description *</Label>
                <Textarea id="desc" required rows={2} value={form.description} onChange={(e) => setForm((p) => ({ ...p, description: e.target.value }))} placeholder="What this agent does…" />
              </div>

              <div className="space-y-1.5">
                <Label>Model</Label>
                <select
                  value={form.model}
                  onChange={(e) => setForm((p) => ({ ...p, model: e.target.value }))}
                  className="flex h-9 w-full rounded-md border border-zinc-700 bg-zinc-900 px-3 py-1 text-sm text-zinc-100 focus:outline-none focus:ring-1 focus:ring-violet-500 focus:border-violet-500"
                >
                  <option value="gpt-4o-mini">gpt-4o-mini</option>
                  <option value="gpt-4o">gpt-4o</option>
                </select>
              </div>

              <div className="flex items-center justify-between rounded-lg border p-4">
                <div className="space-y-0.5">
                  <Label className="text-base">Enable Reasoning</Label>
                  <p className="text-sm text-muted-foreground">
                    Use advanced reasoning to solve complex tasks.
                  </p>
                </div>
                <Switch
                  checked={form.reasoning}
                  onCheckedChange={(v) => setForm({ ...form, reasoning: v })}
                />
              </div>

              <div className="flex items-center justify-between rounded-lg border p-4">
                <div className="space-y-0.5">
                  <Label className="text-base">Enable Planning</Label>
                  <p className="text-sm text-muted-foreground">
                    Add history context and structured planning before acting.
                  </p>
                </div>
                <Switch
                  checked={form.planning}
                  onCheckedChange={(v) => setForm({ ...form, planning: v })}
                />
              </div>

              <div className="flex items-center justify-between rounded-lg border p-4">
                <div className="space-y-0.5">
                  <Label className="text-base">Stream Response</Label>
                  <p className="text-sm text-muted-foreground">
                    Display response chunks as they are generated.
                  </p>
                </div>
                <Switch
                  checked={form.stream}
                  onCheckedChange={(v) => setForm({ ...form, stream: v })}
                />
              </div>

              <div className="space-y-2">
                <Label>Instructions</Label>
                {form.instructions.map((inst, i) => (
                  <div key={i} className="flex gap-2">
                    <Input value={inst} onChange={(e) => setInstruction(i, e.target.value)} placeholder={`Instruction ${i + 1}`} />
                    {form.instructions.length > 1 && (
                      <Button type="button" variant="ghost" size="icon-sm" onClick={() => removeInstruction(i)} className="text-zinc-500 hover:text-red-400 flex-shrink-0">
                        ✕
                      </Button>
                    )}
                  </div>
                ))}
                <Button type="button" variant="ghost" size="sm" onClick={addInstruction} className="text-zinc-400 hover:text-zinc-200">
                  <Plus className="h-3 w-3 mr-1" /> Add Instruction
                </Button>
              </div>

              {tools.length > 0 && (
                <div className="space-y-2">
                  <Label>Tools</Label>
                  <div className="space-y-1.5 rounded-lg border border-zinc-800 bg-zinc-900/50 p-2">
                    {tools.map((tool) => {
                      const checked = form.tool_ids.includes(tool.id)
                      return (
                        <label key={tool.id} className={`flex items-center gap-3 rounded-md px-3 py-2 cursor-pointer transition-colors ${checked ? 'bg-violet-600/10' : 'hover:bg-zinc-800/60'}`}>
                          <input type="checkbox" className="sr-only" checked={checked} onChange={() => toggleTool(tool.id)} />
                          <div className={`h-4 w-4 rounded border flex items-center justify-center flex-shrink-0 transition-colors ${checked ? 'bg-violet-600 border-violet-600' : 'border-zinc-600'}`}>
                            {checked && <span className="text-white text-[10px]">✓</span>}
                          </div>
                          <Wrench className="h-3 w-3 text-zinc-500 flex-shrink-0" />
                          <span className="text-sm text-zinc-200 font-medium">{tool.name}</span>
                          <span className="text-xs text-zinc-500 ml-auto truncate max-w-[120px]">{tool.description}</span>
                        </label>
                      )
                    })}
                  </div>
                </div>
              )}
            </DialogBody>

            <DialogFooter>
              <Button type="button" variant="ghost" onClick={() => setShowForm(false)}>Cancel</Button>
              <Button type="submit" disabled={saving}>
                {saving ? 'Saving…' : editing ? 'Save Changes' : 'Create Agent'}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  )
}

function AgentCard({
  agent, toolById, onEdit, onDelete, deleting,
}: {
  agent: Agent
  toolById: Record<string, Tool>
  onEdit: () => void
  onDelete: () => void
  deleting: boolean
}) {
  const [showAll, setShowAll] = useState(false)
  const visibleInstructions = showAll ? agent.instructions : agent.instructions.slice(0, 3)

  return (
    <div className="flex flex-col rounded-xl border border-zinc-800 bg-zinc-900 hover:border-zinc-700 transition-colors duration-150">
      {/* Card header */}
      <div className="p-5 pb-3">
        <div className="flex items-start gap-3">
          <Avatar className="h-9 w-9 flex-shrink-0">
            <AvatarFallback className="bg-violet-600/20 text-violet-400 text-xs font-bold">
              {initials(agent.name)}
            </AvatarFallback>
          </Avatar>
          <div className="min-w-0 flex-1">
            <div className="flex items-center gap-2 flex-wrap">
              <h3 className="font-semibold text-zinc-100 text-sm truncate">{agent.name}</h3>
              <Badge variant="default" className="text-[10px] px-1.5">{agent.model}</Badge>
              {agent.reasoning && (
                <Badge variant="outline" className="bg-purple-50 text-purple-700 border-purple-200">
                  Reasoning
                </Badge>
              )}
              {agent.planning && (
                <Badge variant="outline" className="bg-amber-50 text-amber-700 border-amber-200">
                  Planning
                </Badge>
              )}
              {agent.stream && (
                <Badge variant="outline" className="bg-blue-50 text-blue-700 border-blue-200">
                  Streaming
                </Badge>
              )}
            </div>
            {agent.role && (
              <p className="text-xs text-violet-400 mt-0.5">{agent.role}</p>
            )}
          </div>
        </div>
        <p className="text-xs text-zinc-400 leading-relaxed mt-3 line-clamp-2">{agent.description}</p>
      </div>

      {/* Instructions */}
      {agent.instructions.length > 0 && (
        <div className="px-5 pb-3">
          <p className="text-[10px] font-semibold uppercase tracking-wider text-zinc-600 mb-1.5">
            Instructions
          </p>
          <ul className="space-y-1">
            {visibleInstructions.map((inst, i) => (
              <li key={i} className="flex gap-1.5 text-xs text-zinc-400">
                <span className="text-zinc-600 flex-shrink-0 mt-0.5">•</span>
                <span className="line-clamp-1">{inst}</span>
              </li>
            ))}
          </ul>
          {agent.instructions.length > 3 && (
            <button
              onClick={() => setShowAll((p) => !p)}
              className="mt-1.5 flex items-center gap-1 text-[11px] text-zinc-500 hover:text-zinc-300 transition-colors"
            >
              <ChevronDown className={`h-3 w-3 transition-transform ${showAll ? 'rotate-180' : ''}`} />
              {showAll ? 'Show less' : `+${agent.instructions.length - 3} more`}
            </button>
          )}
        </div>
      )}

      {/* Tools */}
      {(agent.tool_ids ?? []).length > 0 && (
        <div className="px-5 pb-3">
          <p className="text-[10px] font-semibold uppercase tracking-wider text-zinc-600 mb-1.5">Tools</p>
          <div className="flex flex-wrap gap-1.5">
            {agent.tool_ids.map((tid) => (
              <Badge key={tid} variant="secondary" className="gap-1 text-[10px]">
                <Wrench className="h-2.5 w-2.5" />
                {toolById[tid]?.name ?? tid.slice(0, 8)}
              </Badge>
            ))}
          </div>
        </div>
      )}

      {/* Actions */}
      <div className="flex items-center gap-2 px-5 py-3 mt-auto border-t border-zinc-800/60">
        <Button variant="ghost" size="sm" onClick={onEdit} className="gap-1.5 text-zinc-400 hover:text-zinc-100">
          <Pencil className="h-3 w-3" /> Edit
        </Button>
        <Button
          variant="ghost-destructive" size="sm" onClick={onDelete} disabled={deleting}
          className="gap-1.5 ml-auto"
        >
          <Trash2 className="h-3 w-3" />
          {deleting ? 'Deleting…' : 'Delete'}
        </Button>
      </div>
    </div>
  )
}
