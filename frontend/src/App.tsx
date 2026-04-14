import { useState } from 'react'
import { Bot, Users, Wrench, GitBranch, MessageSquare, Zap } from 'lucide-react'
import AgentsPage from './components/AgentsPage'
import TeamsPage from './components/TeamsPage'
import ChatPage from './components/ChatPage'
import ToolsPage from './components/ToolsPage'
import WorkflowsPage from './components/WorkflowsPage'
import { cn } from '@/lib/utils'
import { TooltipProvider } from '@/components/ui/tooltip'

type Tab = 'agents' | 'teams' | 'tools' | 'workflows' | 'chat'

const TABS: { id: Tab; label: string; Icon: React.FC<{ className?: string }> }[] = [
  { id: 'agents', label: 'Agents', Icon: Bot },
  { id: 'teams', label: 'Teams', Icon: Users },
  { id: 'tools', label: 'Tools', Icon: Wrench },
  { id: 'workflows', label: 'Workflows', Icon: GitBranch },
  { id: 'chat', label: 'Chat', Icon: MessageSquare },
]

export default function App() {
  const [tab, setTab] = useState<Tab>('agents')

  return (
    <TooltipProvider delayDuration={300}>
      <div className="flex h-full bg-zinc-950">
        {/* Sidebar */}
        <aside className="flex w-56 flex-shrink-0 flex-col border-r border-zinc-800/80 bg-zinc-950">
          {/* Brand */}
          <div className="flex items-center gap-2.5 px-5 py-5 border-b border-zinc-800/60">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-violet-600 shadow-lg shadow-violet-900/40">
              <Zap className="h-4 w-4 text-white" />
            </div>
            <div>
              <span className="text-sm font-bold text-zinc-100 tracking-tight">Agno</span>
              <p className="text-[10px] text-zinc-500 leading-none mt-0.5">Agent Manager</p>
            </div>
          </div>

          {/* Nav */}
          <nav className="flex flex-1 flex-col gap-1 p-3">
            {TABS.map(({ id, label, Icon }) => (
              <button
                key={id}
                onClick={() => setTab(id)}
                className={cn(
                  'flex items-center gap-3 w-full rounded-lg px-3 py-2.5 text-sm font-medium transition-all duration-150 text-left',
                  tab === id
                    ? 'bg-violet-600/15 text-violet-400 border border-violet-500/20'
                    : 'text-zinc-400 hover:bg-zinc-800/60 hover:text-zinc-200 border border-transparent',
                )}
              >
                <Icon
                  className={cn(
                    'h-4 w-4 flex-shrink-0',
                    tab === id ? 'text-violet-400' : 'text-zinc-500',
                  )}
                />
                {label}
              </button>
            ))}
          </nav>

          {/* Footer */}
          <div className="px-4 py-3 border-t border-zinc-800/60">
            <p className="text-[10px] text-zinc-600">Powered by agno v2.5.7+</p>
          </div>
        </aside>

        {/* Main content */}
        <main className="flex flex-1 min-w-0 overflow-hidden">
          {tab === 'agents' && <AgentsPage />}
          {tab === 'teams' && <TeamsPage />}
          {tab === 'tools' && <ToolsPage />}
          {tab === 'workflows' && <WorkflowsPage />}
          {tab === 'chat' && <ChatPage />}
        </main>
      </div>
    </TooltipProvider>
  )
}
