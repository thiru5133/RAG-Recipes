import { useEffect, useRef, useState } from 'react'
import { SlidersHorizontal, Sparkles } from 'lucide-react'
import ChatMessage from './ChatMessage'
import Composer from './Composer'
import { sampleRecipeQuestions } from '../data/config'

export default function ChatView({
  messages,
  onSendMessage,
  settings,
  onOpenDrawer,
  onAttach,
  userName,
  isLoading = false,
  initialInput = '',
}) {
  const [input, setInput] = useState(initialInput)
  const scrollRef = useRef(null)

  useEffect(() => {
    if (initialInput) {
      setInput(initialInput)
    }
  }, [initialInput])

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: 'smooth' })
  }, [messages, isLoading])

  const handleSend = (textToSend) => {
    const text = textToSend || input
    if (!text.trim() || isLoading) return
    onSendMessage(text.trim())
    setInput('')
  }

  const handleSelectSuggestion = (q) => {
    handleSend(q)
  }

  return (
    <div className="flex flex-col flex-1 min-h-0">
      {/* Top bar */}
      <div className="h-[58px] flex-shrink-0 flex items-center justify-between px-5.5 border-b border-border">
        <div>
          <div className="text-[14px] font-semibold">
            {messages[0]?.text?.slice(0, 42) || 'New conversation'}
          </div>
          <div className="text-[12px] text-faint mt-0.5">
            Grounded in Pantry-to-Plate Recipe Cards · {settings.searchMode} search
          </div>
        </div>
        <button
          onClick={onOpenDrawer}
          title="Retrieval settings"
          className="w-8 h-8 rounded-lg flex items-center justify-center text-muted border border-transparent hover:bg-surface hover:border-border hover:text-text transition-colors"
        >
          <SlidersHorizontal size={16} />
        </button>
      </div>

      {/* Messages */}
      <div ref={scrollRef} className="flex-1 overflow-y-auto pt-6 pb-2.5">
        <div className="max-w-[720px] mx-auto px-6 flex flex-col gap-5.5">
          {messages.length === 0 ? (
            <div className="flex flex-col items-center justify-center text-center py-12">
              <div className="w-12 h-12 rounded-xl bg-accentSoft text-accent flex items-center justify-center font-serif font-semibold text-xl mb-4">
                M
              </div>
              <h2 className="font-serif text-[22px] font-semibold">
                What are we cooking today, {userName}?
              </h2>
              <p className="text-[13px] text-muted mt-1.5 max-w-[420px] leading-relaxed">
                Ask about any authentic regional dish from your indexed recipe library — I'll ground every answer directly in the source documents.
              </p>

              {/* Dynamic suggestion chips from the PDF */}
              <div className="mt-7 w-full max-w-[560px]">
                <div className="text-[11px] font-bold uppercase tracking-wider text-faint mb-2.5 flex items-center justify-center gap-1.5">
                  <Sparkles size={12} className="text-accent" />
                  Try asking about these indexed recipes
                </div>
                <div className="flex flex-wrap justify-center gap-2">
                  {sampleRecipeQuestions.slice(0, 6).map((q, idx) => (
                    <button
                      key={idx}
                      type="button"
                      onClick={() => handleSelectSuggestion(q)}
                      className="text-[12.5px] px-3 py-1.5 rounded-full bg-surface border border-border text-muted hover:border-accent hover:text-text hover:bg-surface2 transition-all text-left"
                    >
                      {q}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          ) : (
            messages.map((m) => <ChatMessage key={m.id} message={m} />)
          )}
        </div>
      </div>

      <Composer
        value={input}
        onChange={setInput}
        onSend={() => handleSend()}
        settings={settings}
        onOpenDrawer={onOpenDrawer}
        onAttach={onAttach}
        isLoading={isLoading}
      />
    </div>
  )
}
