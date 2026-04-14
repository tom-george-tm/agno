import { useState, useEffect } from 'react'
import { Plus, Users, UserPlus, UserMinus, Pencil, Trash2, AlertCircle } from 'lucide-react'
import type { Agent, Team } from '../types'
import { api } from '../api'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { Label } from '@/components/ui/label'
import { Switch } from '@/components/ui/switch'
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

type FormState = { name: string; description: string; model: string; reasoning: boolean; planning: boolean; stream: boolean; instructions: string[] }
const BLANK: FormState = { name: '', description: '', model: 'gpt-4o-mini', reasoning: false, planning: false, stream: false, instructions: [''] }

function initials(name: string) {
  return name.split(/\s+/).slice(0, 2).map((w) => w[0]).join('').toUpperCase()
}

export default function TeamsPage() {
  const [teams, setTeams] = useState<Team[]>([])
  const [agents, setAgents] = useState<Agent[]>([])
  const [showForm, setShowForm] = useState(false)
  const [editing, setEditing] = useState<Team | null>(null)
  const [membersTeam, setMembersTeam] = useState<Team | null>(null)
  const [form, setForm] = useState<FormState>(BLANK)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => { load() }, [])

  async function load() {
    try {
      const [t, a] = await Promise.all([api.teams.list(), api.agents.list()])
      setTeams(t); setAgents(a)
    } catch (e: any) { setError(e.message) }
  }

  function openCreate() { setForm(BLANK); setEditing(null); setError(''); setShowForm(true) }
  function openEdit(t: Team) {
    setForm({
      name: t.name,
      description: t.description,
      model: t.model,
      reasoning: t.reasoning ?? false,
      planning: t.planning ?? false,
      stream: t.stream ?? false,
      instructions: t.instructions?.length ? [...t.instructions] : [''],
    })
    setEditing(t); setError(''); setShowForm(true)
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault(); setSaving(true); setError('')
    try {
      const payload = {
        name: form.name,
        description: form.description,
        model: form.model,
        reasoning: form.reasoning,
        planning: form.planning,
        stream: form.stream,
        instructions: form.instructions.filter((i) => i.trim()),
      }
      if (editing) {
        const updated = await api.teams.update(editing.id, payload)
        setTeams((prev) => prev.map((t) => (t.id === editing.id ? updated : t)))
      } else {
        const created = await api.teams.create(payload)
        setTeams((prev) => [...prev, created])
      }
      setShowForm(false)
    } catch (e: any) { setError(e.message) }
    finally { setSaving(false) }
  }

  async function handleDelete(id: string) {
    if (!confirm('Delete this team?')) return
    try {
      await api.teams.delete(id)
      setTeams((prev) => prev.filter((t) => t.id !== id))
    } catch (e: any) { alert(e.message) }
  }

  async function toggleMember(team: Team, agentId: string) {
    try {
      const isMember = team.agent_ids.includes(agentId)
      const updated = isMember ? await api.teams.removeAgent(team.id, agentId) : await api.teams.addAgent(team.id, agentId)
      setTeams((prev) => prev.map((t) => (t.id === team.id ? updated : t)))
      setMembersTeam(updated)
    } catch (e: any) { alert(e.message) }
  }

  function setInstruction(i: number, val: string) {
    setForm((prev) => { const ins = [...prev.instructions]; ins[i] = val; return { ...prev, instructions: ins } })
  }
  function addInstruction() { setForm((p) => ({ ...p, instructions: [...p.instructions, ''] })) }
  function removeInstruction(i: number) {
    setForm((p) => ({ ...p, instructions: p.instructions.filter((_, idx) => idx !== i) }))
  }

  const agentById = Object.fromEntries(agents.map((a) => [a.id, a]))

  return (
    <div className="flex flex-col flex-1 overflow-hidden">
      {/* Header */}
      <div className="flex items-center justify-between px-8 py-6 border-b border-zinc-800/60 flex-shrink-0">
        <div>
          <h1 className="text-xl font-semibold text-zinc-100">Teams</h1>
          <p className="text-sm text-zinc-500 mt-0.5">Compose agents into collaborative teams with a shared goal</p>
        </div>
        <Button onClick={openCreate} size="sm" className="gap-1.5">
          <Plus className="h-3.5 w-3.5" /> New Team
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

          {teams.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-24 text-center">
              <div className="mb-4 flex h-16 w-16 items-center justify-center rounded-2xl border border-zinc-800 bg-zinc-900">
                <Users className="h-7 w-7 text-zinc-500" />
              </div>
              <h3 className="text-base font-semibold text-zinc-300">No teams yet</h3>
              <p className="mt-1 text-sm text-zinc-500">Create a team and add agents to it</p>
              <Button onClick={openCreate} size="sm" className="mt-5 gap-1.5">
                <Plus className="h-3.5 w-3.5" /> New Team
              </Button>
            </div>
          ) : (
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
              {teams.map((team) => (
                <div key={team.id} className="flex flex-col rounded-xl border border-zinc-800 bg-zinc-900 hover:border-zinc-700 transition-colors duration-150">
                  {/* Card header */}
                  <div className="p-5 pb-3">
                    <div className="flex items-start gap-3">
                      <Avatar className="h-9 w-9 flex-shrink-0">
                        <AvatarFallback className="bg-blue-600/20 text-blue-400 text-xs font-bold">
                          {initials(team.name)}
                        </AvatarFallback>
                      </Avatar>
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center gap-2 flex-wrap">
                          <h3 className="font-semibold text-zinc-100 text-sm">{team.name}</h3>
                          <Badge variant="blue" className="text-[10px] px-1.5">{team.model}</Badge>
                          {team.reasoning && (
                            <Badge variant="outline" className="bg-purple-50 text-purple-700 border-purple-200">
                              Reasoning
                            </Badge>
                          )}
                          {team.planning && (
                            <Badge variant="outline" className="bg-amber-50 text-amber-700 border-amber-200">
                              Planning
                            </Badge>
                          )}
                          {team.stream && (
                            <Badge variant="outline" className="bg-blue-50 text-blue-700 border-blue-200">
                              Streaming
                            </Badge>
                          )}
                        </div>
                        <p className="text-xs text-zinc-400 leading-relaxed mt-1.5 line-clamp-2">{team.description}</p>
                      </div>
                    </div>
                  </div>

                  {/* Members */}
                  <div className="px-5 pb-4">
                    <p className="text-[10px] font-semibold uppercase tracking-wider text-zinc-600 mb-2">
                      Members ({team.agent_ids.length})
                    </p>
                    {team.agent_ids.length === 0 ? (
                      <p className="text-xs text-zinc-600 italic">No agents assigned</p>
                    ) : (
                      <div className="flex flex-wrap gap-1.5">
                        {team.agent_ids.map((aid) => (
                          <Badge key={aid} variant="secondary" className="text-[10px]">
                            {agentById[aid]?.name ?? aid.slice(-6)}
                          </Badge>
                        ))}
                      </div>
                    )}
                  </div>

                  {/* Actions */}
                  <div className="flex items-center gap-2 px-5 py-3 mt-auto border-t border-zinc-800/60">
                    <Button variant="ghost" size="sm" onClick={() => setMembersTeam(team)} className="gap-1.5 text-zinc-400 hover:text-zinc-100">
                      <UserPlus className="h-3 w-3" /> Members
                    </Button>
                    <Button variant="ghost" size="sm" onClick={() => openEdit(team)} className="gap-1.5 text-zinc-400 hover:text-zinc-100">
                      <Pencil className="h-3 w-3" /> Edit
                    </Button>
                    <Button variant="ghost-destructive" size="sm" onClick={() => handleDelete(team.id)} className="gap-1.5 ml-auto">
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
            <DialogTitle>{editing ? `Edit Team — ${editing.name}` : 'Create New Team'}</DialogTitle>
          </DialogHeader>
          <form onSubmit={handleSubmit} className="flex flex-col flex-1 overflow-hidden">
            <DialogBody className="space-y-4">
              {error && (
                <div className="flex items-center gap-2 rounded-lg border border-red-500/20 bg-red-500/10 px-3 py-2 text-xs text-red-400">
                  <AlertCircle className="h-3.5 w-3.5 flex-shrink-0" /> {error}
                </div>
              )}
              <div className="space-y-1.5">
                <Label>Name *</Label>
                <Input required value={form.name} onChange={(e) => setForm((p) => ({ ...p, name: e.target.value }))} placeholder="Research Team" />
              </div>
              <div className="space-y-1.5">
                <Label>Description *</Label>
                <Textarea required rows={2} value={form.description} onChange={(e) => setForm((p) => ({ ...p, description: e.target.value }))} placeholder="Researches topics and writes detailed reports." />
              </div>
              <div className="space-y-1.5">
                <Label>Coordinator Model</Label>
                <select value={form.model} onChange={(e) => setForm((p) => ({ ...p, model: e.target.value }))} className="flex h-9 w-full rounded-md border border-zinc-700 bg-zinc-900 px-3 py-1 text-sm text-zinc-100 focus:outline-none focus:ring-1 focus:ring-violet-500 focus:border-violet-500">
                  <option value="gpt-4o">gpt-4o</option>
                </select>
              </div>
              <div className="flex items-center justify-between rounded-lg border p-4">
                <div className="space-y-0.5">
                  <Label className="text-base">Enable Reasoning</Label>
                  <p className="text-sm text-muted-foreground">Apply multi-agent reasoning steps.</p>
                </div>
                <Switch checked={form.reasoning} onCheckedChange={(v) => setForm({ ...form, reasoning: v })} />
              </div>

              <div className="flex items-center justify-between rounded-lg border p-4">
                <div className="space-y-0.5">
                  <Label className="text-base">Enable Planning</Label>
                  <p className="text-sm text-muted-foreground">
                    Coordinator uses conversation history to plan before delegating (last 3 turns, member responses hidden from context).
                  </p>
                </div>
                <Switch checked={form.planning} onCheckedChange={(v) => setForm({ ...form, planning: v })} />
              </div>

              <div className="flex items-center justify-between rounded-lg border p-4">
                <div className="space-y-0.5">
                  <Label className="text-base">Stream Response</Label>
                  <p className="text-sm text-muted-foreground">Show responses chunk-by-chunk.</p>
                </div>
                <Switch checked={form.stream} onCheckedChange={(v) => setForm({ ...form, stream: v })} />
              </div>
              <div className="space-y-2">
                <Label>Instructions</Label>
                {form.instructions.map((inst, i) => (
                  <div key={i} className="flex gap-2">
                    <Input value={inst} onChange={(e) => setInstruction(i, e.target.value)} placeholder={`Instruction ${i + 1}`} />
                    {form.instructions.length > 1 && (
                      <Button type="button" variant="ghost" size="icon-sm" onClick={() => removeInstruction(i)} className="text-zinc-500 hover:text-red-400 flex-shrink-0">✕</Button>
                    )}
                  </div>
                ))}
                <Button type="button" variant="ghost" size="sm" onClick={addInstruction} className="text-zinc-400 hover:text-zinc-200">
                  <Plus className="h-3 w-3 mr-1" /> Add Instruction
                </Button>
              </div>
            </DialogBody>
            <DialogFooter>
              <Button type="button" variant="ghost" onClick={() => setShowForm(false)}>Cancel</Button>
              <Button type="submit" disabled={saving}>{saving ? 'Saving…' : editing ? 'Save Changes' : 'Create Team'}</Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      {/* Manage Members Dialog */}
      <Dialog open={!!membersTeam} onOpenChange={(v) => { if (!v) setMembersTeam(null) }}>
        <DialogContent wide>
          <DialogHeader>
            <DialogTitle>Manage Members — {membersTeam?.name}</DialogTitle>
          </DialogHeader>
          <DialogBody className="py-4">
            {agents.length === 0 ? (
              <div className="py-8 text-center text-sm text-zinc-500">No agents available. Create agents first.</div>
            ) : (
              <div className="space-y-2">
                {agents.map((agent) => {
                  const isMember = membersTeam?.agent_ids.includes(agent.id) ?? false
                  return (
                    <div key={agent.id} className={`flex items-center gap-3 rounded-lg border px-4 py-3 transition-colors ${isMember ? 'border-violet-500/20 bg-violet-600/5' : 'border-zinc-800 bg-zinc-900/50 hover:border-zinc-700'}`}>
                      <Avatar className="h-8 w-8 flex-shrink-0">
                        <AvatarFallback className={`text-xs font-bold ${isMember ? 'bg-violet-600/20 text-violet-400' : 'bg-zinc-800 text-zinc-400'}`}>
                          {initials(agent.name)}
                        </AvatarFallback>
                      </Avatar>
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center gap-2">
                          <span className="text-sm font-medium text-zinc-200">{agent.name}</span>
                          {agent.role && <Badge variant="outline" className="text-[10px]">{agent.role}</Badge>}
                        </div>
                        <p className="text-xs text-zinc-500 truncate">{agent.description}</p>
                      </div>
                      <Button
                        variant={isMember ? 'ghost-destructive' : 'default'}
                        size="sm"
                        className="flex-shrink-0 gap-1.5"
                        onClick={() => membersTeam && toggleMember(membersTeam, agent.id)}
                      >
                        {isMember ? <><UserMinus className="h-3 w-3" /> Remove</> : <><UserPlus className="h-3 w-3" /> Add</>}
                      </Button>
                    </div>
                  )
                })}
              </div>
            )}
          </DialogBody>
        </DialogContent>
      </Dialog>
    </div>
  )
}
