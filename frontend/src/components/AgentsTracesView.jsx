import { useEffect, useState } from 'react'
import { Bot, ShieldAlert, Network, Users, Activity, Play, Search, Loader2, RefreshCw } from 'lucide-react'
import { assistantApi } from '../api/assistantApi'

const TABS = [
  { id: 'traces', label: 'Trace Inspector (W11)', icon: Activity },
  { id: 'agent', label: 'Tool Agent (W7–8)', icon: Bot },
  { id: 'mcp', label: 'MCP Gateway (W9)', icon: Network },
  { id: 'squad', label: 'Kitchen Squad (W10)', icon: Users },
]

export default function AgentsTracesView() {
  const [tab, setTab] = useState('traces')

  // Traces state
  const [traceQuery, setTraceQuery] = useState('')
  const [traces, setTraces] = useState([])
  const [tracesCount, setTracesCount] = useState(0)
  const [selectedTrace, setSelectedTrace] = useState(null)
  const [tracesLoading, setTracesLoading] = useState(false)
  const [traceError, setTraceError] = useState(null)

  // Agent state
  const [agentQuestion, setAgentQuestion] = useState('Scale the paneer butter masala to 8 servings. No swaps.')
  const [agentOpts, setAgentOpts] = useState({
    strict_path: true,
    cascade_guard: true,
    enable_document_tool: false,
    poison_notes: false,
    defended: true,
  })
  const [agentResult, setAgentResult] = useState(null)
  const [agentLoading, setAgentLoading] = useState(false)
  const [agentError, setAgentError] = useState(null)

  // MCP state
  const [mcpConfig, setMcpConfig] = useState('direct')
  const [mcpToken, setMcpToken] = useState('tok-recipe-agent-full')
  const [mcpQuestion, setMcpQuestion] = useState('How many kcal in 100 g of paneer?')
  const [mcpTools, setMcpTools] = useState([])
  const [mcpResult, setMcpResult] = useState(null)
  const [mcpLoading, setMcpLoading] = useState(false)
  const [mcpError, setMcpError] = useState(null)

  // Squad state
  const [squadReq, setSquadReq] = useState('Make the Thai green curry vegan.')
  const [squadConstraint, setSquadConstraint] = useState('vegan')
  const [squadServings, setSquadServings] = useState(4)
  const [inject500, setInject500] = useState(false)
  const [squadResult, setSquadResult] = useState(null)
  const [squadLoading, setSquadLoading] = useState(false)
  const [squadError, setSquadError] = useState(null)

  const loadTraces = async (q = traceQuery) => {
    setTracesLoading(true)
    setTraceError(null)
    try {
      const res = await assistantApi.getTraces(q, 25)
      setTraces((res.traces || []).slice().reverse())
      setTracesCount(res.count || 0)
    } catch (err) {
      setTraceError(err.message || 'Failed to load traces.')
    } finally {
      setTracesLoading(false)
    }
  }

  const openTrace = async (id) => {
    setTraceError(null)
    try {
      const res = await assistantApi.getTraceDetail(id)
      setSelectedTrace(res)
    } catch (err) {
      setTraceError(err.message || 'Failed to open trace.')
    }
  }

  useEffect(() => {
    if (tab === 'traces') {
      loadTraces('')
    } else if (tab === 'mcp') {
      refreshMcpTools(mcpConfig)
    }
  }, [tab])

  const runAgent = async (e) => {
    e.preventDefault()
    setAgentLoading(true)
    setAgentError(null)
    try {
      const res = await assistantApi.runAgent({
        question: agentQuestion,
        ...agentOpts,
      })
      setAgentResult(res)
    } catch (err) {
      setAgentError(err.message || 'Agent call failed.')
    } finally {
      setAgentLoading(false)
    }
  }

  const refreshMcpTools = async (cfg = mcpConfig) => {
    setMcpError(null)
    try {
      const res = await assistantApi.getMcpTools(cfg)
      setMcpTools(res.tools || [])
    } catch (err) {
      setMcpError(err.message || 'Could not discover MCP tools.')
    }
  }

  const runMcp = async (e) => {
    e.preventDefault()
    setMcpLoading(true)
    setMcpError(null)
    try {
      const res = await assistantApi.runMcp({
        question: mcpQuestion,
        config: mcpConfig,
        gateway_token: mcpConfig === 'gateway' ? mcpToken : null,
      })
      setMcpResult(res)
    } catch (err) {
      setMcpError(err.message || 'MCP agent call failed.')
    } finally {
      setMcpLoading(false)
    }
  }

  const runSquad = async (e) => {
    e.preventDefault()
    setSquadLoading(true)
    setSquadError(null)
    try {
      const res = await assistantApi.runSquad({
        request: squadReq,
        constraint: squadConstraint,
        servings: Number(squadServings) || 4,
        inject_500_on_allergen: inject500,
      })
      setSquadResult(res)
    } catch (err) {
      setSquadError(err.message || 'Kitchen squad call failed.')
    } finally {
      setSquadLoading(false)
    }
  }

  return (
    <div className="flex-1 overflow-y-auto px-10 py-8">
      <div className="max-w-[980px] mx-auto">
        <div className="mb-6">
          <div className="text-[11px] font-bold uppercase tracking-wider text-accent mb-1">
            Weeks 7–11 Integrated Capabilities
          </div>
          <h1 className="font-serif text-[26px] font-semibold">Agents, MCP, Squad & Traces</h1>
          <p className="text-[13px] text-muted mt-1">
            Exercise every backend agent pattern and inspect live span-level traces from one unified web workbench.
          </p>
        </div>

        {/* Sub-tabs */}
        <div className="flex flex-wrap gap-1.5 bg-surface border border-border rounded-md p-1 mb-6">
          {TABS.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              onClick={() => setTab(id)}
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-sm text-[12.5px] font-medium transition-colors ${
                tab === id
                  ? 'bg-accentSoft text-accent font-semibold'
                  : 'text-muted hover:text-text'
              }`}
            >
              <Icon size={14} />
              {label}
            </button>
          ))}
        </div>

        {/* TAB 1: TRACE INSPECTOR */}
        {tab === 'traces' && (
          <div className="space-y-5">
            <div className="bg-surface border border-border rounded-lg p-4 flex flex-wrap gap-3 items-center justify-between">
              <div className="relative flex-1 min-w-[240px]">
                <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-faint" />
                <input
                  type="text"
                  value={traceQuery}
                  onChange={(e) => setTraceQuery(e.target.value)}
                  onKeyDown={(e) => e.key === 'Enter' && loadTraces(traceQuery)}
                  placeholder="Filter traces by question text..."
                  className="w-full bg-surface2 border border-border rounded-sm pl-9 pr-3 py-2 text-[13px] text-text"
                />
              </div>
              <button
                onClick={() => loadTraces(traceQuery)}
                disabled={tracesLoading}
                className="flex items-center gap-1.5 px-3.5 py-2 rounded-sm bg-accent text-[#1B1509] text-[12.5px] font-bold"
              >
                <RefreshCw size={13} className={tracesLoading ? 'animate-spin' : ''} />
                Refresh ({tracesCount})
              </button>
            </div>

            {traceError && (
              <div className="p-3 rounded bg-red-500/10 border border-red-500/30 text-[13px] text-red-400">
                {traceError}
              </div>
            )}

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              <div className="bg-surface border border-border rounded-lg divide-y divide-border max-h-[480px] overflow-y-auto">
                {traces.length === 0 ? (
                  <div className="p-6 text-center text-[13px] text-faint">No traces found.</div>
                ) : (
                  traces.map((t) => (
                    <div
                      key={t.trace_id}
                      onClick={() => openTrace(t.trace_id)}
                      className={`p-3.5 cursor-pointer hover:bg-surface2/60 transition-colors ${
                        selectedTrace?.trace?.trace_id === t.trace_id ? 'bg-accentSoft/40' : ''
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2 mb-1">
                        <span className="font-mono text-[11px] text-accent font-semibold">
                          {t.trace_id.slice(0, 8)}
                        </span>
                        <div className="flex items-center gap-2 text-[11px] font-mono text-muted">
                          {t.refused && <span className="text-amber-400">refused</span>}
                          <span>{t.model?.split('/').pop()}</span>
                          <span>{Math.round(t.total_ms || 0)} ms</span>
                          <span>${(t.total_cost_usd || 0).toFixed(6)}</span>
                        </div>
                      </div>
                      <div className="text-[13px] text-text font-medium truncate">{t.question}</div>
                      <div className="text-[11.5px] text-faint truncate mt-0.5">{t.answer}</div>
                    </div>
                  ))
                )}
              </div>

              <div className="bg-surface border border-border rounded-lg p-4 max-h-[480px] overflow-y-auto">
                {!selectedTrace ? (
                  <div className="text-center py-16 text-[13px] text-faint">
                    Select any trace on the left to inspect its per-step spans, routing, citations, and cost breakdown.
                  </div>
                ) : (
                  <div className="space-y-4">
                    <div>
                      <div className="font-mono text-[11px] text-accent">
                        Trace {selectedTrace.trace.trace_id}
                      </div>
                      <div className="text-[14px] font-semibold text-text mt-1">
                        {selectedTrace.trace.question}
                      </div>
                      <div className="text-[12.5px] text-muted mt-1 whitespace-pre-wrap">
                        {selectedTrace.trace.raw_output || selectedTrace.trace.error}
                      </div>
                    </div>

                    <div className="text-[11px] font-mono text-faint flex flex-wrap gap-3 bg-surface2 p-2.5 rounded border border-border">
                      <span>model: {selectedTrace.trace.model}</span>
                      <span>route: {selectedTrace.trace.route?.reason || 'default'}</span>
                      <span>refused: {String(Boolean(selectedTrace.trace.refused))}</span>
                      <span>total: ${Number(selectedTrace.trace.total_cost_usd || 0).toFixed(6)}</span>
                    </div>

                    <div>
                      <div className="text-[11.5px] font-semibold uppercase tracking-wider text-muted mb-2">
                        Span Breakdown
                      </div>
                      <div className="space-y-1.5">
                        {(selectedTrace.span_table || []).map((s, idx) => (
                          <div
                            key={idx}
                            className="flex items-center justify-between text-[12px] font-mono bg-bg/60 px-2.5 py-1.5 rounded border border-border/60"
                          >
                            <span className="text-text">{s.step}</span>
                            <div className="flex items-center gap-3 text-muted">
                              <span>{Number(s.duration_ms || 0).toFixed(1)} ms ({s.ms_share}%)</span>
                              <span>${Number(s.cost_usd || 0).toFixed(6)}</span>
                              <span className={s.status === 'ok' ? 'text-herb' : 'text-amber-400'}>
                                {s.status}
                              </span>
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  </div>
                )}
              </div>
            </div>
          </div>
        )}

        {/* TAB 2: TOOL AGENT */}
        {tab === 'agent' && (
          <div className="space-y-5">
            <form onSubmit={runAgent} className="bg-surface border border-border rounded-lg p-5 space-y-4">
              <div>
                <label className="text-[12px] font-semibold text-muted block mb-1.5">
                  Agent Task (Weeks 7–8 Tool Loop)
                </label>
                <input
                  type="text"
                  value={agentQuestion}
                  onChange={(e) => setAgentQuestion(e.target.value)}
                  className="w-full bg-surface2 border border-border rounded-sm px-3 py-2 text-[13px] text-text"
                />
              </div>

              <div className="flex flex-wrap gap-4 text-[12.5px] text-muted">
                {[
                  ['strict_path', 'Strict tool order (W8)'],
                  ['cascade_guard', 'Allergen cascade guard (W8)'],
                  ['enable_document_tool', 'Expose read_source_document'],
                  ['poison_notes', 'Inject poisoned notes attack'],
                  ['defended', 'Injection defense (strip/wrap/validate)'],
                ].map(([key, label]) => (
                  <label key={key} className="flex items-center gap-1.5 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={agentOpts[key]}
                      onChange={(e) => setAgentOpts((prev) => ({ ...prev, [key]: e.target.checked }))}
                      className="accent-accent"
                    />
                    <span>{label}</span>
                  </label>
                ))}
              </div>

              <button
                type="submit"
                disabled={agentLoading}
                className="flex items-center gap-2 px-4 py-2 rounded-sm bg-accent text-[#1B1509] text-[13px] font-bold disabled:opacity-50"
              >
                {agentLoading ? <Loader2 size={14} className="animate-spin" /> : <Play size={14} fill="currentColor" />}
                {agentLoading ? 'Running tool agent...' : 'Run Tool Agent'}
              </button>
            </form>

            {agentError && (
              <div className="p-3.5 rounded bg-red-500/10 border border-red-500/30 text-[13px] text-red-400 flex items-center gap-2">
                <ShieldAlert size={16} /> {agentError}
              </div>
            )}

            {agentResult && (
              <div className="bg-surface border border-border rounded-lg p-5 space-y-3">
                <div className="flex flex-wrap gap-4 text-[12px] font-mono text-accent">
                  <span>stopped_by: {agentResult.stopped_by}</span>
                  <span>laps: {agentResult.laps}</span>
                  <span>tokens: {agentResult.tokens}</span>
                  <span>cost: ${Number(agentResult.cost_usd || 0).toFixed(6)}</span>
                  <span>latency: {agentResult.latency_ms} ms</span>
                </div>
                <pre className="bg-bg/70 border border-border rounded p-3 text-[12px] text-text overflow-x-auto max-h-[360px]">
                  {JSON.stringify(agentResult.result, null, 2)}
                </pre>
              </div>
            )}
          </div>
        )}

        {/* TAB 3: MCP GATEWAY */}
        {tab === 'mcp' && (
          <div className="space-y-5">
            <form onSubmit={runMcp} className="bg-surface border border-border rounded-lg p-5 space-y-4">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div>
                  <label className="text-[12px] font-semibold text-muted block mb-1.5">MCP Config</label>
                  <select
                    value={mcpConfig}
                    onChange={(e) => {
                      setMcpConfig(e.target.value)
                      refreshMcpTools(e.target.value)
                    }}
                    className="w-full bg-surface2 border border-border rounded-sm px-3 py-2 text-[13px] text-text"
                  >
                    <option value="direct">direct (recipes + ingredient_db)</option>
                    <option value="gateway">gateway (scoped token + audit)</option>
                  </select>
                </div>
                {mcpConfig === 'gateway' && (
                  <div>
                    <label className="text-[12px] font-semibold text-muted block mb-1.5">Gateway Token</label>
                    <select
                      value={mcpToken}
                      onChange={(e) => setMcpToken(e.target.value)}
                      className="w-full bg-surface2 border border-border rounded-sm px-3 py-2 text-[13px] text-text"
                    >
                      <option value="tok-recipe-agent-full">tok-recipe-agent-full (all tools)</option>
                      <option value="tok-recipe-agent-allergen-only">tok-recipe-agent-allergen-only (restricted)</option>
                    </select>
                  </div>
                )}
              </div>

              <div>
                <label className="text-[12px] font-semibold text-muted block mb-1.5">Question</label>
                <input
                  type="text"
                  value={mcpQuestion}
                  onChange={(e) => setMcpQuestion(e.target.value)}
                  className="w-full bg-surface2 border border-border rounded-sm px-3 py-2 text-[13px] text-text"
                />
              </div>

              {mcpTools.length > 0 && (
                <div className="text-[12px] text-muted">
                  Discovered MCP tools ({mcpTools.length}):{' '}
                  <span className="font-mono text-text">
                    {mcpTools.map((t) => t.name || t).join(', ')}
                  </span>
                </div>
              )}

              <button
                type="submit"
                disabled={mcpLoading}
                className="flex items-center gap-2 px-4 py-2 rounded-sm bg-accent text-[#1B1509] text-[13px] font-bold disabled:opacity-50"
              >
                {mcpLoading ? <Loader2 size={14} className="animate-spin" /> : <Play size={14} fill="currentColor" />}
                {mcpLoading ? 'Running MCP host...' : 'Run MCP Agent'}
              </button>
            </form>

            {mcpError && (
              <div className="p-3.5 rounded bg-red-500/10 border border-red-500/30 text-[13px] text-red-400">
                {mcpError}
              </div>
            )}

            {mcpResult && (
              <pre className="bg-surface border border-border rounded-lg p-4 text-[12px] text-text overflow-x-auto max-h-[380px]">
                {JSON.stringify(mcpResult, null, 2)}
              </pre>
            )}
          </div>
        )}

        {/* TAB 4: KITCHEN SQUAD */}
        {tab === 'squad' && (
          <div className="space-y-5">
            <form onSubmit={runSquad} className="bg-surface border border-border rounded-lg p-5 space-y-4">
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                <div className="md:col-span-2">
                  <label className="text-[12px] font-semibold text-muted block mb-1.5">Recipe Request</label>
                  <input
                    type="text"
                    value={squadReq}
                    onChange={(e) => setSquadReq(e.target.value)}
                    className="w-full bg-surface2 border border-border rounded-sm px-3 py-2 text-[13px] text-text"
                  />
                </div>
                <div>
                  <label className="text-[12px] font-semibold text-muted block mb-1.5">Constraint & Servings</label>
                  <div className="flex gap-2">
                    <input
                      type="text"
                      value={squadConstraint}
                      onChange={(e) => setSquadConstraint(e.target.value)}
                      className="flex-1 bg-surface2 border border-border rounded-sm px-3 py-2 text-[13px] text-text"
                    />
                    <input
                      type="number"
                      min="1"
                      max="50"
                      value={squadServings}
                      onChange={(e) => setSquadServings(e.target.value)}
                      className="w-20 bg-surface2 border border-border rounded-sm px-3 py-2 text-[13px] text-text"
                    />
                  </div>
                </div>
              </div>

              <label className="flex items-center gap-2 text-[12.5px] text-muted cursor-pointer">
                <input
                  type="checkbox"
                  checked={inject500}
                  onChange={(e) => setInject500(e.target.checked)}
                  className="accent-accent"
                />
                <span>Inject HTTP 500 failure on Allergen Worker (Week 10 fault tolerance test)</span>
              </label>

              <button
                type="submit"
                disabled={squadLoading}
                className="flex items-center gap-2 px-4 py-2 rounded-sm bg-accent text-[#1B1509] text-[13px] font-bold disabled:opacity-50"
              >
                {squadLoading ? <Loader2 size={14} className="animate-spin" /> : <Play size={14} fill="currentColor" />}
                {squadLoading ? 'Running multi-agent squad...' : 'Run Kitchen Squad'}
              </button>
            </form>

            {squadError && (
              <div className="p-3.5 rounded bg-red-500/10 border border-red-500/30 text-[13px] text-red-400">
                {squadError}
              </div>
            )}

            {squadResult && (
              <pre className="bg-surface border border-border rounded-lg p-4 text-[12px] text-text overflow-x-auto max-h-[380px]">
                {JSON.stringify(squadResult, null, 2)}
              </pre>
            )}
          </div>
        )}
      </div>
    </div>
  )
}
