import { MessageCircle, BookOpen, SlidersHorizontal, LayoutGrid, Plus, LogOut, Clock, Activity } from 'lucide-react'

const navItems = [
  { key: 'chat', label: 'Chat', icon: MessageCircle },
  { key: 'library', label: 'Recipe library', icon: BookOpen },
  { key: 'settings', label: 'Retrieval settings', icon: SlidersHorizontal },
  { key: 'system', label: 'System & flow', icon: LayoutGrid },
  { key: 'workbench', label: 'Agents & traces', icon: Activity },
]

export default function Sidebar({
  activeView,
  onNavigate,
  onOpenDrawer,
  userName,
  onLogout,
  onNewChat,
  backendStatus,
  recentChats = [],
  onSelectRecent,
}) {
  const initial = userName ? userName.trim().charAt(0).toUpperCase() : '?'

  return (
    <div className="w-[248px] flex-shrink-0 bg-[#120F0B] border-r border-border flex flex-col p-3.5">
      {/* Brand */}
      <div className="flex items-center gap-2.5 px-2 pb-5 pt-1">
        <div className="w-[30px] h-[30px] rounded-lg bg-gradient-to-br from-accent to-[#B9863A] flex items-center justify-center font-serif font-semibold text-[15px] text-[#1B1509]">
          M
        </div>
        <div>
          <div className="font-serif text-lg font-semibold tracking-tight">Mise</div>
          <div className="flex items-center gap-1.5 -mt-0.5">
            <span className="text-[11px] text-faint">Recipe RAG</span>
            {backendStatus === 'online' ? (
              <span className="inline-flex items-center gap-1 text-[9.5px] font-semibold text-herb" title="FastAPI backend connected">
                <span className="w-1.5 h-1.5 rounded-full bg-herb" />
                Live
              </span>
            ) : backendStatus === 'offline' ? (
              <span className="inline-flex items-center gap-1 text-[9.5px] font-semibold text-amber-400" title="Backend not reachable">
                <span className="w-1.5 h-1.5 rounded-full bg-amber-400" />
                Offline
              </span>
            ) : null}
          </div>
        </div>
      </div>

      {/* Nav */}
      <nav className="flex flex-col gap-0.5 mt-1.5">
        {navItems.map(({ key, label, icon: Icon }) => {
          const isActive = activeView === key
          return (
            <div
              key={key}
              onClick={() => (key === 'settings' ? onOpenDrawer() : onNavigate(key))}
              className={`flex items-center gap-2.5 px-2.5 py-2.5 rounded-sm text-[13.5px] font-medium cursor-pointer select-none transition-colors ${
                isActive
                  ? 'bg-accentSoft text-accent'
                  : 'text-muted hover:bg-surface hover:text-text'
              }`}
            >
              <Icon size={16} strokeWidth={2} className={isActive ? 'opacity-100' : 'opacity-85'} />
              {label}
            </div>
          )
        })}
      </nav>

      <div className="flex-1" />

      {/* New chat */}
      <button
        onClick={onNewChat}
        className="flex items-center justify-center gap-2 p-2.5 rounded-sm bg-surface border border-border text-text text-[13px] font-semibold cursor-pointer mb-3.5 hover:border-accent transition-colors"
      >
        <Plus size={14} strokeWidth={2.4} />
        New conversation
      </button>

      {/* Dynamic Recent Queries */}
      <div className="text-[10.5px] uppercase tracking-wider text-faint px-2.5 pt-2 pb-1.5 flex items-center justify-between">
        <span>Recent Queries</span>
        {recentChats.length > 0 && <Clock size={11} className="text-faint" />}
      </div>

      <div className="max-h-[160px] overflow-y-auto flex flex-col gap-0.5">
        {recentChats.length === 0 ? (
          <div className="px-2.5 py-2 text-[11.5px] text-faint italic">
            No queries yet. Ask a question to start.
          </div>
        ) : (
          recentChats.map((chat, idx) => (
            <div
              key={`${chat}-${idx}`}
              onClick={() => onSelectRecent && onSelectRecent(chat)}
              title={chat}
              className="px-2.5 py-1.5 text-[12px] text-muted rounded-sm cursor-pointer whitespace-nowrap overflow-hidden text-ellipsis hover:bg-surface hover:text-text transition-colors"
            >
              {chat}
            </div>
          ))
        )}
      </div>

      {/* User profile */}
      <div className="flex items-center gap-2.5 p-2.5 mt-2 border-t border-border group">
        <div className="w-[26px] h-[26px] rounded-full bg-herbSoft text-herb flex items-center justify-center text-[11px] font-bold flex-shrink-0">
          {initial}
        </div>
        <div className="text-[12.5px] text-muted flex-1 truncate">{userName}</div>
        <button
          onClick={onLogout}
          title="Switch user"
          className="w-6 h-6 rounded-md flex items-center justify-center text-faint opacity-0 group-hover:opacity-100 hover:bg-surface2 hover:text-text transition-opacity flex-shrink-0"
        >
          <LogOut size={13} />
        </button>
      </div>
    </div>
  )
}
