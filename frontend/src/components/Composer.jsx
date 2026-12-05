import { useRef } from 'react'
import { Paperclip, SlidersHorizontal, Send } from 'lucide-react'
import Chip from './Chip'

export default function Composer({ value, onChange, onSend, settings, onOpenDrawer, onAttach, isLoading = false }) {
  const textareaRef = useRef(null)

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      if (!isLoading) {
        onSend()
      }
    }
  }

  return (
    <div>
      {/* Active settings pills */}
      <div className="max-w-[720px] mx-auto flex flex-wrap gap-1.5 px-6 mb-2.5">
        <Chip label={`${settings.strategy} · ${settings.searchMode}`} onClick={onOpenDrawer} />
        <Chip label={`Top K: ${settings.topK}`} onClick={onOpenDrawer} />
        {settings.dietaryTag && <Chip label={`Diet: ${settings.dietaryTag}`} tag onClick={onOpenDrawer} />}
        <Chip label={`Rerank: ${settings.reranking ? 'on' : 'off'}`} onClick={onOpenDrawer} />
        <Chip
          label={settings.generateAnswer !== false ? 'Groq Answer' : 'Evidence Only'}
          onClick={onOpenDrawer}
        />
      </div>

      <div className="px-6 pb-5">
        <div className="max-w-[720px] mx-auto bg-surface border border-border rounded-lg p-2.5 pl-4">
          <div className="flex items-end gap-2.5">
            <textarea
              ref={textareaRef}
              rows={1}
              value={value}
              onChange={(e) => onChange(e.target.value)}
              onKeyDown={handleKeyDown}
              disabled={isLoading}
              placeholder={isLoading ? "Retrieving evidence & generating answer..." : "Ask about a recipe, ingredient swap, or technique…"}
              className="flex-1 bg-transparent border-none resize-none text-text text-[14px] leading-relaxed py-2 placeholder:text-faint max-h-[120px] disabled:opacity-60"
            />
            <div className="flex items-center gap-1.5 flex-shrink-0">
              <button
                type="button"
                onClick={onAttach}
                disabled={isLoading}
                title="Attach a recipe file"
                className="w-[34px] h-[34px] rounded-[9px] flex items-center justify-center bg-surface2 border border-border text-muted hover:border-accent hover:text-accent transition-colors disabled:opacity-50"
              >
                <Paperclip size={15} />
              </button>
              <button
                type="button"
                onClick={onOpenDrawer}
                disabled={isLoading}
                title="Retrieval settings"
                className="w-[34px] h-[34px] rounded-[9px] flex items-center justify-center bg-accentSoft border border-accent text-accent disabled:opacity-50"
              >
                <SlidersHorizontal size={15} />
              </button>
              <button
                type="button"
                onClick={onSend}
                disabled={isLoading || !value.trim()}
                className="w-[34px] h-[34px] rounded-[9px] flex items-center justify-center bg-accent text-[#1B1509] disabled:opacity-50 disabled:cursor-not-allowed transition-opacity"
              >
                {isLoading ? (
                  <div className="w-4 h-4 border-2 border-[#1B1509] border-t-transparent rounded-full animate-spin" />
                ) : (
                  <Send size={15} />
                )}
              </button>
            </div>
          </div>
        </div>
        <div className="text-center text-[11px] text-faint mt-2.5">
          Answers are grounded in your uploaded recipes · Press Enter to send
        </div>
      </div>
    </div>
  )
}
