import { useState, useEffect } from 'react'
import { Plus, Wrench, Pencil, Trash2, AlertCircle, Settings } from 'lucide-react'
import type { Tool, ToolType } from '../types'
import { api } from '../api'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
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

type FormState = { name: string; description: string; tool_type: string; config: Record<string, unknown> }
const BLANK: FormState = { name: '', description: '', tool_type: '', config: {} }

const TOOL_TYPE_COLORS: Record<string, string> = {
  duckduckgo: 'text-orange-400',
  yfinance: 'text-emerald-400',
  wikipedia: 'text-blue-400',
  arxiv: 'text-purple-400',
  calculator: 'text-yellow-400',
  newspaper4k: 'text-pink-400',
  pubmed: 'text-red-400',
  hackernews: 'text-orange-500',
}

export default function ToolsPage() {
  const [tools, setTools] = useState<Tool[]>([])
  const [toolTypes, setToolTypes] = useState<ToolType[]>([])
  const [showForm, setShowForm] = useState(false)
  const [editing, setEditing] = useState<Tool | null>(null)
  const [form, setForm] = useState<FormState>(BLANK)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => { load() }, [])

  async function load() {
    try {
      const [t, tt] = await Promise.all([api.tools.list(), api.tools.types()])
      setTools(t); setToolTypes(tt)
    } catch (e: any) { setError(e.message) }
  }

  const selectedType = toolTypes.find((t) => t.tool_type === form.tool_type)

  function openCreate() { setForm(BLANK); setEditing(null); setError(''); setShowForm(true) }
  function openEdit(t: Tool) {
    setForm({ name: t.name, description: t.description, tool_type: t.tool_type, config: { ...t.config } })
    setEditing(t); setError(''); setShowForm(true)
  }

  function handleTypeChange(tool_type: string) {
    const tt = toolTypes.find((t) => t.tool_type === tool_type)
    const defaultConfig: Record<string, unknown> = {}
    if (tt) for (const [k, v] of Object.entries(tt.config_schema)) defaultConfig[k] = v.default
    setForm((p) => ({ ...p, tool_type, config: defaultConfig }))
  }

  function setConfigValue(key: string, value: unknown) {
    setForm((p) => ({ ...p, config: { ...p.config, [key]: value } }))
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault(); setSaving(true); setError('')
    try {
      if (editing) {
        const updated = await api.tools.update(editing.id, { name: form.name, description: form.description, config: form.config })
        setTools((prev) => prev.map((t) => (t.id === editing.id ? updated : t)))
      } else {
        const created = await api.tools.create({ name: form.name, description: form.description, tool_type: form.tool_type, config: form.config })
        setTools((prev) => [...prev, created])
      }
      setShowForm(false)
    } catch (e: any) { setError(e.message) }
    finally { setSaving(false) }
  }

  async function handleDelete(id: string, name: string) {
    if (!confirm(`Delete tool "${name}"?`)) return
    try {
      await api.tools.delete(id)
      setTools((prev) => prev.filter((t) => t.id !== id))
    } catch (e: any) { alert(e.message) }
  }

  const typeLabel = (tool_type: string) => toolTypes.find((t) => t.tool_type === tool_type)?.label ?? tool_type

  return (
    <div className="flex flex-col flex-1 overflow-hidden">
      {/* Header */}
      <div className="flex items-center justify-between px-8 py-6 border-b border-zinc-800/60 flex-shrink-0">
        <div>
          <h1 className="text-xl font-semibold text-zinc-100">Tools</h1>
          <p className="text-sm text-zinc-500 mt-0.5">Configure tools that agents can use to interact with the world</p>
        </div>
        <Button onClick={openCreate} size="sm" className="gap-1.5">
          <Plus className="h-3.5 w-3.5" /> New Tool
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

          {tools.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-24 text-center">
              <div className="mb-4 flex h-16 w-16 items-center justify-center rounded-2xl border border-zinc-800 bg-zinc-900">
                <Wrench className="h-7 w-7 text-zinc-500" />
              </div>
              <h3 className="text-base font-semibold text-zinc-300">No tools yet</h3>
              <p className="mt-1 text-sm text-zinc-500">Add tools like web search, finance data, or Wikipedia</p>
              <Button onClick={openCreate} size="sm" className="mt-5 gap-1.5">
                <Plus className="h-3.5 w-3.5" /> New Tool
              </Button>
            </div>
          ) : (
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
              {tools.map((tool) => (
                <div key={tool.id} className="flex flex-col rounded-xl border border-zinc-800 bg-zinc-900 hover:border-zinc-700 transition-colors duration-150">
                  <div className="p-5 pb-3">
                    <div className="flex items-start gap-3">
                      <div className="flex h-9 w-9 flex-shrink-0 items-center justify-center rounded-lg border border-zinc-800 bg-zinc-800/80">
                        <Wrench className={`h-4 w-4 ${TOOL_TYPE_COLORS[tool.tool_type] ?? 'text-zinc-400'}`} />
                      </div>
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center gap-2 flex-wrap">
                          <h3 className="font-semibold text-zinc-100 text-sm">{tool.name}</h3>
                          <Badge variant="warning" className="text-[10px] px-1.5">{typeLabel(tool.tool_type)}</Badge>
                        </div>
                        <p className="text-xs text-zinc-400 leading-relaxed mt-1.5 line-clamp-2">{tool.description}</p>
                      </div>
                    </div>
                  </div>

                  {Object.keys(tool.config).length > 0 && (
                    <div className="px-5 pb-3">
                      <p className="text-[10px] font-semibold uppercase tracking-wider text-zinc-600 mb-2 flex items-center gap-1">
                        <Settings className="h-2.5 w-2.5" /> Config
                      </p>
                      <div className="space-y-1">
                        {Object.entries(tool.config).map(([k, v]) => (
                          <div key={k} className="flex items-center justify-between text-xs">
                            <span className="text-zinc-500">{k}</span>
                            <span className="font-medium text-zinc-300">{String(v)}</span>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  <div className="flex items-center gap-2 px-5 py-3 mt-auto border-t border-zinc-800/60">
                    <Button variant="ghost" size="sm" onClick={() => openEdit(tool)} className="gap-1.5 text-zinc-400 hover:text-zinc-100">
                      <Pencil className="h-3 w-3" /> Edit
                    </Button>
                    <Button variant="ghost-destructive" size="sm" onClick={() => handleDelete(tool.id, tool.name)} className="gap-1.5 ml-auto">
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
            <DialogTitle>{editing ? `Edit Tool — ${editing.name}` : 'Create New Tool'}</DialogTitle>
          </DialogHeader>
          <form onSubmit={handleSubmit} className="flex flex-col flex-1 overflow-hidden">
            <DialogBody className="space-y-4">
              {error && (
                <div className="flex items-center gap-2 rounded-lg border border-red-500/20 bg-red-500/10 px-3 py-2 text-xs text-red-400">
                  <AlertCircle className="h-3.5 w-3.5 flex-shrink-0" /> {error}
                </div>
              )}

              <div className="space-y-1.5">
                <Label>Tool Type *</Label>
                <select
                  required
                  value={form.tool_type}
                  disabled={!!editing}
                  onChange={(e) => handleTypeChange(e.target.value)}
                  className="flex h-9 w-full rounded-md border border-zinc-700 bg-zinc-900 px-3 py-1 text-sm text-zinc-100 focus:outline-none focus:ring-1 focus:ring-violet-500 focus:border-violet-500 disabled:opacity-50"
                >
                  <option value="">— Select a tool type —</option>
                  {toolTypes.map((tt) => (
                    <option key={tt.tool_type} value={tt.tool_type}>{tt.label}</option>
                  ))}
                </select>
                {selectedType && <p className="text-xs text-zinc-500">{selectedType.description}</p>}
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div className="space-y-1.5">
                  <Label>Name *</Label>
                  <Input required value={form.name} onChange={(e) => setForm((p) => ({ ...p, name: e.target.value }))} placeholder="My Search Tool" />
                </div>
                <div className="space-y-1.5">
                  <Label>Description *</Label>
                  <Input required value={form.description} onChange={(e) => setForm((p) => ({ ...p, description: e.target.value }))} placeholder="Searches the web" />
                </div>
              </div>

              {selectedType && Object.keys(selectedType.config_schema).length > 0 && (
                <div className="space-y-3 rounded-lg border border-zinc-800 bg-zinc-900/50 p-3">
                  <Label className="text-zinc-300">Configuration</Label>
                  {Object.entries(selectedType.config_schema).map(([key, schema]) => (
                    <div key={key} className="flex items-center justify-between gap-4">
                      <span className="text-sm text-zinc-300">{schema.label}</span>
                      {schema.type === 'bool' ? (
                        <Switch
                          checked={Boolean(form.config[key] ?? schema.default)}
                          onCheckedChange={(v) => setConfigValue(key, v)}
                        />
                      ) : (
                        <Input
                          className="w-40"
                          value={String(form.config[key] ?? schema.default ?? '')}
                          onChange={(e) => setConfigValue(key, e.target.value)}
                        />
                      )}
                    </div>
                  ))}
                </div>
              )}
            </DialogBody>
            <DialogFooter>
              <Button type="button" variant="ghost" onClick={() => setShowForm(false)}>Cancel</Button>
              <Button type="submit" disabled={saving}>{saving ? 'Saving…' : editing ? 'Save Changes' : 'Create Tool'}</Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  )
}
