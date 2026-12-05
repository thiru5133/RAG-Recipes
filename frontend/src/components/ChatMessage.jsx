import Chip from './Chip'
import Evidence from './Evidence'

export default function ChatMessage({ message }) {
  const isUser = message.role === 'user'

  return (
    <div className="flex gap-3">
      <div
        className={`w-7 h-7 rounded-lg flex-shrink-0 flex items-center justify-center text-[13px] font-semibold ${
          isUser
            ? 'bg-herbSoft text-herb'
            : message.error
            ? 'bg-red-500/10 text-red-400'
            : 'bg-accentSoft text-accent'
        }`}
      >
        {isUser ? 'T' : 'M'}
      </div>
      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2 mb-1">
          <span className="text-[12px] font-semibold text-muted">
            {isUser ? 'You' : 'Mise'}
          </span>
          {message.refused && (
            <span className="text-[10px] uppercase font-semibold px-1.5 py-0.5 rounded bg-amber-500/10 text-amber-400 border border-amber-500/20">
              Refused by Guardrails
            </span>
          )}
          {message.isEvidenceOnly && (
            <span className="text-[10px] uppercase font-semibold px-1.5 py-0.5 rounded bg-surface2 text-muted border border-border">
              Retrieval Evidence
            </span>
          )}
        </div>

        {message.loading ? (
          <div className="flex items-center gap-2 py-1.5 text-[13.5px] text-muted animate-pulse">
            <span className="inline-block w-2 h-2 rounded-full bg-accent animate-ping" />
            <span>Searching recipe library & synthesizing answer...</span>
          </div>
        ) : message.error ? (
          <div className="text-[14px] leading-relaxed text-red-400 bg-red-500/10 border border-red-500/20 rounded-md p-3">
            {message.text}
          </div>
        ) : (
          <div className="text-[14.5px] leading-relaxed text-text whitespace-pre-wrap">{message.text}</div>
        )}

        {message.chips && message.chips.length > 0 && (
          <div className="flex flex-wrap gap-1.5 mt-2.5">
            {message.chips.map((c, i) => (
              <Chip key={i} label={c.label} tag={c.tag} />
            ))}
          </div>
        )}

        {!isUser && !message.loading && (message.traceId || message.model || message.totalMs !== undefined) && (
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1 mt-2 text-[11px] font-mono text-faint">
            {message.model && <span>model: {message.model}</span>}
            {message.routeReason && <span>route: {message.routeReason}</span>}
            {typeof message.totalMs === 'number' && <span>{Math.round(message.totalMs)} ms</span>}
            {typeof message.totalCostUsd === 'number' && (
              <span>${message.totalCostUsd.toFixed(6)}</span>
            )}
            {message.traceId && <span>trace: {message.traceId.slice(0, 8)}</span>}
            {message.refusedBy && <span>guard: {message.refusedBy}</span>}
          </div>
        )}

        {message.sources && message.sources.length > 0 && (
          <Evidence sources={message.sources} defaultOpen={false} />
        )}
      </div>
    </div>
  )
}
