import { useState } from 'react'
import { Play, CheckCircle, AlertTriangle, XCircle, ChevronDown, ChevronRight, Layers, Workflow, BookCheck, ShieldAlert } from 'lucide-react'
import { assistantApi } from '../api/assistantApi'

const labelMeta = {
  success: { label: 'Success', color: 'text-herb bg-herbSoft border-herb/30' },
  retrieval_failure: { label: 'Retrieval Failure', color: 'text-amber-400 bg-amber-500/10 border-amber-500/30' },
  generation_failure: { label: 'Generation Failure', color: 'text-red-400 bg-red-500/10 border-red-500/30' },
}

export default function InspectionView({ settings }) {
  const [activeTab, setActiveTab] = useState('inspection') // 'inspection' | 'architecture'
  const [data, setData] = useState(null)
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState(null)
  const [filter, setFilter] = useState('all') // 'all' | 'success' | 'retrieval_failure' | 'generation_failure'
  const [expandedQid, setExpandedQid] = useState({})

  const runInspection = async () => {
    setIsLoading(true)
    setError(null)
    try {
      const res = await assistantApi.inspect(settings)
      setData(res)
      // Open non-success items by default
      const openState = {}
      ;(res.questions || []).forEach((q) => {
        if (q.label !== 'success') {
          openState[q.qid] = true
        }
      })
      setExpandedQid(openState)
    } catch (err) {
      setError(err.message || 'Inspection request failed.')
    } finally {
      setIsLoading(false)
    }
  }

  const toggleExpand = (qid) => {
    setExpandedQid((prev) => ({ ...prev, [qid]: !prev[qid] }))
  }

  const filteredQuestions = (data?.questions || []).filter((q) => {
    if (filter === 'all') return true
    return q.label === filter
  })

  return (
    <div className="flex-1 overflow-y-auto px-10 py-8">
      <div className="max-w-[980px] mx-auto">
        {/* Header */}
        <div className="flex justify-between items-end mb-6">
          <div>
            <div className="text-[11px] font-bold uppercase tracking-wider text-accent mb-1">
              Golden-Set Evaluation & Pipeline
            </div>
            <h1 className="font-serif text-[26px] font-semibold">System & Flow</h1>
            <p className="text-[13px] text-muted mt-1">
              Evaluate retrieval quality against the 26-question golden benchmark and inspect system architecture.
            </p>
          </div>

          {/* Tab Selector */}
          <div className="flex bg-surface border border-border rounded-md p-1">
            <button
              onClick={() => setActiveTab('inspection')}
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-sm text-[12.5px] font-medium transition-colors ${
                activeTab === 'inspection'
                  ? 'bg-accentSoft text-accent font-semibold'
                  : 'text-muted hover:text-text'
              }`}
            >
              <BookCheck size={14} />
              Benchmark Inspection
            </button>
            <button
              onClick={() => setActiveTab('architecture')}
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-sm text-[12.5px] font-medium transition-colors ${
                activeTab === 'architecture'
                  ? 'bg-accentSoft text-accent font-semibold'
                  : 'text-muted hover:text-text'
              }`}
            >
              <Workflow size={14} />
              RAG Architecture
            </button>
          </div>
        </div>

        {activeTab === 'inspection' && (
          <div>
            {/* Control card */}
            <div className="bg-surface border border-border rounded-lg p-5 mb-6 flex items-center justify-between">
              <div>
                <h2 className="text-[15px] font-semibold">Run Golden-Set Evaluation</h2>
                <div className="text-[12px] text-muted mt-1">
                  Active configuration: <span className="text-text font-medium">{settings.strategy}</span> strategy ·{' '}
                  <span className="text-text font-medium">{settings.searchMode}</span> search ·{' '}
                  <span className="text-text font-medium">Top {settings.topK}</span> ·{' '}
                  <span className="text-text font-medium">Reranking {settings.reranking ? 'ON' : 'OFF'}</span>
                </div>
              </div>
              <button
                onClick={runInspection}
                disabled={isLoading}
                className="flex items-center gap-2 px-4 py-2 rounded-sm bg-accent text-[#1B1509] text-[13px] font-bold hover:brightness-105 transition-all disabled:opacity-50"
              >
                {isLoading ? (
                  <>
                    <div className="w-3.5 h-3.5 border-2 border-[#1B1509] border-t-transparent rounded-full animate-spin" />
                    Evaluating 26 questions...
                  </>
                ) : (
                  <>
                    <Play size={14} fill="currentColor" />
                    Run Inspection
                  </>
                )}
              </button>
            </div>

            {/* Error Message */}
            {error && (
              <div className="mb-6 p-4 rounded-md bg-red-500/10 border border-red-500/30 text-[13px] text-red-400 flex items-center gap-2.5">
                <ShieldAlert size={16} />
                <span>{error}</span>
              </div>
            )}

            {/* Results */}
            {data && (
              <>
                {/* Metrics Grid */}
                <div className="grid grid-cols-3 gap-3.5 mb-6">
                  <div
                    onClick={() => setFilter(filter === 'success' ? 'all' : 'success')}
                    className={`bg-surface border rounded-md p-4 cursor-pointer transition-all ${
                      filter === 'success' ? 'border-herb ring-1 ring-herb' : 'border-border hover:border-herb/40'
                    }`}
                  >
                    <div className="flex items-center justify-between text-herb mb-1">
                      <span className="text-[12.5px] font-semibold">Success</span>
                      <CheckCircle size={16} />
                    </div>
                    <div className="text-[28px] font-serif font-bold text-text">
                      {data.counts?.success ?? 0}
                    </div>
                    <div className="text-[11px] text-faint">Answer retrieved in Top {settings.topK}</div>
                  </div>

                  <div
                    onClick={() => setFilter(filter === 'retrieval_failure' ? 'all' : 'retrieval_failure')}
                    className={`bg-surface border rounded-md p-4 cursor-pointer transition-all ${
                      filter === 'retrieval_failure' ? 'border-amber-400 ring-1 ring-amber-400' : 'border-border hover:border-amber-400/40'
                    }`}
                  >
                    <div className="flex items-center justify-between text-amber-400 mb-1">
                      <span className="text-[12.5px] font-semibold">Retrieval Failures</span>
                      <AlertTriangle size={16} />
                    </div>
                    <div className="text-[28px] font-serif font-bold text-text">
                      {data.counts?.retrieval_failure ?? 0}
                    </div>
                    <div className="text-[11px] text-faint">Expected answer missing from retrieved chunks</div>
                  </div>

                  <div
                    onClick={() => setFilter(filter === 'generation_failure' ? 'all' : 'generation_failure')}
                    className={`bg-surface border rounded-md p-4 cursor-pointer transition-all ${
                      filter === 'generation_failure' ? 'border-red-400 ring-1 ring-red-400' : 'border-border hover:border-red-400/40'
                    }`}
                  >
                    <div className="flex items-center justify-between text-red-400 mb-1">
                      <span className="text-[12.5px] font-semibold">Generation Failures</span>
                      <XCircle size={16} />
                    </div>
                    <div className="text-[28px] font-serif font-bold text-text">
                      {data.counts?.generation_failure ?? 0}
                    </div>
                    <div className="text-[11px] text-faint">Retrieval succeeded but LLM answer declined</div>
                  </div>
                </div>

                {/* Filter tags */}
                <div className="flex items-center gap-2 mb-4">
                  <span className="text-[12px] text-muted">Showing:</span>
                  {['all', 'success', 'retrieval_failure', 'generation_failure'].map((f) => (
                    <button
                      key={f}
                      onClick={() => setFilter(f)}
                      className={`text-[11.5px] px-2.5 py-1 rounded capitalize transition-colors ${
                        filter === f
                          ? 'bg-accent text-[#1B1509] font-bold'
                          : 'bg-surface2 text-muted hover:text-text'
                      }`}
                    >
                      {f.replace('_', ' ')} ({f === 'all' ? data.questions.length : data.questions.filter((q) => q.label === f).length})
                    </button>
                  ))}
                </div>

                {/* Question List */}
                <div className="space-y-3">
                  {filteredQuestions.map((q) => {
                    const isOpen = Boolean(expandedQid[q.qid])
                    const meta = labelMeta[q.label] || labelMeta.success
                    return (
                      <div
                        key={q.qid}
                        className="bg-surface border border-border rounded-lg overflow-hidden transition-all"
                      >
                        <div
                          onClick={() => toggleExpand(q.qid)}
                          className="px-4 py-3.5 flex items-center justify-between cursor-pointer select-none hover:bg-surface2/50"
                        >
                          <div className="flex items-center gap-3 min-w-0 pr-4">
                            {isOpen ? <ChevronDown size={15} className="text-muted" /> : <ChevronRight size={15} className="text-muted" />}
                            <span className="font-mono text-[12px] text-accent font-semibold flex-shrink-0">
                              {q.qid}
                            </span>
                            <span className="text-[13.5px] text-text font-medium truncate">
                              {q.question}
                            </span>
                          </div>
                          <span
                            className={`text-[11px] font-semibold px-2 py-0.5 rounded border flex-shrink-0 ${meta.color}`}
                          >
                            {meta.label}
                          </span>
                        </div>

                        {isOpen && (
                          <div className="px-5 pb-5 pt-1 border-t border-border/60 bg-bg/40 space-y-4">
                            {/* Gold metadata grid */}
                            <div className="grid grid-cols-4 gap-3 p-3 rounded-md bg-surface border border-border text-[12px]">
                              <div>
                                <span className="text-faint block mb-0.5">Gold Source</span>
                                <span className="font-mono font-medium text-text">{q.gold}</span>
                              </div>
                              <div>
                                <span className="text-faint block mb-0.5">Expected Answer</span>
                                <span className="font-medium text-text">{q.expected_answer}</span>
                              </div>
                              <div>
                                <span className="text-faint block mb-0.5">First Hit Rank</span>
                                <span className="font-mono font-medium text-text">
                                  {q.first_hit_rank ? `#${q.first_hit_rank}` : 'Not retrieved'}
                                </span>
                              </div>
                              <div>
                                <span className="text-faint block mb-0.5">Answer in Top K</span>
                                <span
                                  className={`font-medium ${
                                    q.answer_text_in_topk ? 'text-herb' : 'text-amber-400'
                                  }`}
                                >
                                  {q.answer_text_in_topk ? 'Yes' : 'No'}
                                </span>
                              </div>
                            </div>

                            {q.reason && (
                              <div className="text-[12.5px] text-muted leading-relaxed bg-surface2/50 p-2.5 rounded border border-border/50">
                                <strong>Diagnostic:</strong> {q.reason}
                              </div>
                            )}

                            {/* Retrieved Chunks */}
                            {q.retrievedChunks && q.retrievedChunks.length > 0 && (
                              <div>
                                <div className="text-[12px] font-semibold text-muted uppercase tracking-wider mb-2">
                                  Retrieved Chunks ({q.retrievedChunks.length})
                                </div>
                                <div className="space-y-2">
                                  {q.retrievedChunks.map((chunk, idx) => (
                                    <div
                                      key={chunk.chunkId || idx}
                                      className="p-3 bg-surface rounded border border-border text-[12.5px]"
                                    >
                                      <div className="flex items-center justify-between mb-1.5">
                                        <div className="flex items-center gap-2">
                                          <span className="font-mono font-bold text-accent">
                                            #{chunk.rank}
                                          </span>
                                          {chunk.initialRank && chunk.initialRank !== chunk.rank && (
                                            <span className="text-[11px] text-faint">
                                              (initial #{chunk.initialRank})
                                            </span>
                                          )}
                                          <span className="font-semibold text-text">
                                            {chunk.recipeTitle || chunk.recipeId}
                                          </span>
                                          {chunk.section && (
                                            <span className="text-muted">· {chunk.section}</span>
                                          )}
                                        </div>
                                        <div className="flex items-center gap-2">
                                          {chunk.correct && (
                                            <span className="text-[10px] px-1.5 py-0.5 rounded bg-herbSoft text-herb border border-herb/30">
                                              Correct section
                                            </span>
                                          )}
                                          {chunk.hasAnswer && (
                                            <span className="text-[10px] px-1.5 py-0.5 rounded bg-accentSoft text-accent border border-accent/30">
                                              Answer present
                                            </span>
                                          )}
                                          <span className="font-mono text-[11px] text-muted">
                                            score: {typeof chunk.score === 'number' ? chunk.score.toFixed(4) : chunk.score}
                                          </span>
                                        </div>
                                      </div>
                                      <p className="text-muted leading-relaxed whitespace-pre-wrap font-sans">
                                        {chunk.text}
                                      </p>
                                    </div>
                                  ))}
                                </div>
                              </div>
                            )}
                          </div>
                        )}
                      </div>
                    )
                  })}
                </div>
              </>
            )}

            {!data && !isLoading && (
              <div className="text-center py-16 text-faint">
                <BookCheck size={36} className="mx-auto mb-3 opacity-40 text-accent" />
                <p className="text-[14px] text-muted font-medium">Ready to run golden-set evaluation</p>
                <p className="text-[12px] max-w-[360px] mx-auto mt-1">
                  Click the button above to evaluate all 26 benchmark questions with the active retrieval settings.
                </p>
              </div>
            )}
          </div>
        )}

        {activeTab === 'architecture' && (
          <div className="space-y-6">
            <div className="bg-surface border border-border rounded-lg p-6">
              <h2 className="font-serif text-[18px] font-semibold mb-2">Recipe RAG Pipeline Architecture</h2>
              <p className="text-[13px] text-muted leading-relaxed mb-6">
                Mise implements an advanced Retrieval-Augmented Generation pipeline tailored specifically for structured recipe documents, combining multi-strategy chunking, hybrid retrieval, cross-encoder reranking, and Groq-grounded LLM synthesis.
              </p>

              <div className="grid grid-cols-1 md:grid-cols-5 gap-3 text-[12.5px]">
                <div className="p-3.5 rounded bg-surface2 border border-border">
                  <span className="font-mono text-[11px] text-accent font-bold block mb-1">01 · INGESTION</span>
                  <strong className="block text-text mb-1">Multi-Format Loader</strong>
                  <span className="text-muted">Parses PDF, DOCX, Markdown, Text, JSON, CSV, and HTML files into normalized recipe objects.</span>
                </div>
                <div className="p-3.5 rounded bg-surface2 border border-border">
                  <span className="font-mono text-[11px] text-accent font-bold block mb-1">02 · CHUNKING</span>
                  <strong className="block text-text mb-1">Dual Representations</strong>
                  <span className="text-muted">Splits each recipe into <strong>Basic</strong> (paragraph) and <strong>Structured</strong> (Ingredients, Method, Overview) chunks.</span>
                </div>
                <div className="p-3.5 rounded bg-surface2 border border-border">
                  <span className="font-mono text-[11px] text-accent font-bold block mb-1">03 · RETRIEVAL</span>
                  <strong className="block text-text mb-1">Hybrid Search (RRF)</strong>
                  <span className="text-muted">Blends dense vector search (all-MiniLM-L6-v2) and sparse keyword search (BM25) via Reciprocal Rank Fusion.</span>
                </div>
                <div className="p-3.5 rounded bg-surface2 border border-border">
                  <span className="font-mono text-[11px] text-accent font-bold block mb-1">04 · RERANKING</span>
                  <strong className="block text-text mb-1">Cross-Encoder</strong>
                  <span className="text-muted">ms-marco-MiniLM-L-6-v2 scores question-chunk pairs jointly for high-precision top-K reordering.</span>
                </div>
                <div className="p-3.5 rounded bg-surface2 border border-border">
                  <span className="font-mono text-[11px] text-accent font-bold block mb-1">05 · GENERATION</span>
                  <strong className="block text-text mb-1">Routed Groq Guardrails</strong>
                  <span className="text-muted">Routed gpt-oss-120b / gpt-oss-20b synthesizes cited answers with refusal, dairy, and token-budget guards.</span>
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
