import { X } from 'lucide-react'

export default function RetrievalDrawer({ open, onClose, settings, onChange }) {
  const update = (key, value) => onChange({ ...settings, [key]: value })

  return (
    <>
      <div
        onClick={onClose}
        className={`absolute inset-0 bg-black/35 transition-opacity z-10 ${
          open ? 'opacity-100 pointer-events-auto' : 'opacity-0 pointer-events-none'
        }`}
      />
      <div
        className={`absolute top-0 right-0 bottom-0 w-[340px] bg-surface border-l border-border flex flex-col z-20 transition-transform duration-200 ${
          open ? 'translate-x-0' : 'translate-x-full'
        }`}
      >
        <div className="flex items-center justify-between px-5 py-4.5 border-b border-border">
          <div className="text-[14px] font-semibold">Retrieval settings</div>
          <button
            onClick={onClose}
            className="w-8 h-8 rounded-lg flex items-center justify-center text-muted hover:bg-surface2 hover:text-text"
          >
            <X size={16} />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto px-5 py-4.5 space-y-5">
          {/* Strategy */}
          <div>
            <label className="text-[12px] font-semibold text-muted mb-1.5 block">Strategy</label>
            <select
              value={settings.strategy}
              onChange={(e) => update('strategy', e.target.value)}
              className="w-full bg-surface2 border border-border rounded-sm text-text text-[13px] px-2.5 py-2.5"
            >
              <option value="Structured">Structured (Ingredients, Steps, Overview)</option>
              <option value="Basic">Basic (Standard paragraph chunking)</option>
            </select>
            <div className="text-[11px] text-faint mt-1.5">
              Corpus chunking strategy used during retrieval.
            </div>
          </div>

          {/* Search mode */}
          <div>
            <label className="text-[12px] font-semibold text-muted mb-1.5 block">
              Search mode
            </label>
            <div className="flex bg-surface2 border border-border rounded-sm p-1">
              {[
                { id: 'Hybrid', label: 'Hybrid' },
                { id: 'Dense', label: 'Dense' },
                { id: 'Keyword', label: 'BM25' },
              ].map(({ id, label }) => (
                <div
                  key={id}
                  onClick={() => update('searchMode', id)}
                  className={`flex-1 text-center text-[12px] py-1.5 rounded cursor-pointer ${
                    settings.searchMode === id
                      ? 'bg-accentSoft text-accent font-semibold'
                      : 'text-muted'
                  }`}
                >
                  {label}
                </div>
              ))}
            </div>
            <div className="text-[11px] text-faint mt-1.5">
              Dense semantic embeddings, BM25 keyword matching, or RRF hybrid.
            </div>
          </div>

          {/* Top K */}
          <div>
            <label className="text-[12px] font-semibold text-muted mb-1.5 block">
              Top K passages (1–10)
            </label>
            <div className="flex items-center gap-2.5">
              <input
                type="range"
                min="1"
                max="10"
                value={settings.topK}
                onChange={(e) => update('topK', Number(e.target.value))}
                className="flex-1 accent-accent"
              />
              <span className="font-mono text-[12px] text-accent w-5 text-right">
                {settings.topK}
              </span>
            </div>
          </div>

          {/* Dietary tag */}
          <div>
            <label className="text-[12px] font-semibold text-muted mb-1.5 block">
              Dietary tag
            </label>
            <input
              type="text"
              value={settings.dietaryTag || ''}
              onChange={(e) => update('dietaryTag', e.target.value)}
              placeholder="e.g. vegan, vegetarian, gluten-free"
              className="w-full bg-surface2 border border-border rounded-sm text-text text-[13px] px-2.5 py-2.5"
            />
            <div className="text-[11px] text-faint mt-1.5">
              Filters retrieved passages to recipes matching this tag.
            </div>
          </div>

          {/* Reranking toggle */}
          <div className="flex items-center justify-between">
            <div>
              <div className="text-[13px] text-text">Cross-encoder reranking</div>
              <div className="text-[11px] text-faint mt-0.5">More accurate, slightly slower</div>
            </div>
            <div
              onClick={() => update('reranking', !settings.reranking)}
              className={`w-9 h-5 rounded-full border relative cursor-pointer flex-shrink-0 ${
                settings.reranking ? 'bg-herbSoft border-herb' : 'bg-surface2 border-border'
              }`}
            >
              <div
                className={`w-3.5 h-3.5 rounded-full absolute top-0.5 transition-all ${
                  settings.reranking ? 'left-[18px] bg-herb' : 'left-0.5 bg-faint'
                }`}
              />
            </div>
          </div>

          {/* Generate Answer toggle */}
          <div className="flex items-center justify-between pt-2 border-t border-border">
            <div>
              <div className="text-[13px] text-text">Groq Grounded Generation</div>
              <div className="text-[11px] text-faint mt-0.5">Synthesize answer vs retrieve evidence only</div>
            </div>
            <div
              onClick={() => update('generateAnswer', settings.generateAnswer === false ? true : false)}
              className={`w-9 h-5 rounded-full border relative cursor-pointer flex-shrink-0 ${
                settings.generateAnswer !== false ? 'bg-herbSoft border-herb' : 'bg-surface2 border-border'
              }`}
            >
              <div
                className={`w-3.5 h-3.5 rounded-full absolute top-0.5 transition-all ${
                  settings.generateAnswer !== false ? 'left-[18px] bg-herb' : 'left-0.5 bg-faint'
                }`}
              />
            </div>
          </div>
        </div>

        <div className="px-5 py-4 border-t border-border">
          <button
            onClick={onClose}
            className="w-full py-2.5 rounded-sm bg-accent text-[#1B1509] text-[13px] font-bold"
          >
            Apply to this chat
          </button>
        </div>
      </div>
    </>
  )
}
