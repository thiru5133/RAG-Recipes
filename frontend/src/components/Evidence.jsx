import { useState } from 'react'
import { BookOpen, ChevronRight } from 'lucide-react'

export default function Evidence({ sources, defaultOpen = false }) {
  const [open, setOpen] = useState(defaultOpen)

  if (!sources || sources.length === 0) return null

  return (
    <div className="mt-3 border border-border rounded-md bg-surface overflow-hidden">
      <div
        onClick={() => setOpen((o) => !o)}
        className="flex items-center justify-between px-3 py-2.5 cursor-pointer select-none"
      >
        <div className="flex items-center gap-2 text-[12px] text-muted">
          <BookOpen size={13} className="text-accent" />
          Sourced from {sources.length} passage{sources.length > 1 ? 's' : ''}
        </div>
        <ChevronRight
          size={13}
          className={`text-faint transition-transform ${open ? 'rotate-90' : ''}`}
        />
      </div>
      {open && (
        <div className="px-3 pb-3 space-y-1.5">
          {sources.map((s, i) => (
            <div key={i} className="p-2.5 bg-bg rounded-sm border border-border">
              <div className="flex justify-between items-baseline mb-1">
                <span className="text-[12px] font-semibold text-text">{s.name}</span>
                <span className="font-mono text-[10.5px] text-accent">{s.score.toFixed(2)}</span>
              </div>
              <div className="text-[12px] text-muted leading-relaxed">{s.snippet}</div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
