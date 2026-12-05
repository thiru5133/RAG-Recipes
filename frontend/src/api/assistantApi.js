import { request, getApiBaseUrl } from '../lib/http'
import pdfRecipesFallback from '../data/pdf_recipes.json'

const useMock = import.meta.env.VITE_USE_MOCK_API === 'true'

function normalizeStrategy(strategy) {
  const s = String(strategy || '').toLowerCase()
  return s === 'basic' ? 'basic' : 'structured'
}

function normalizeSearchMode(mode) {
  const m = String(mode || '').toLowerCase()
  if (m.includes('dense') || m.includes('semantic')) return 'semantic'
  if (m.includes('keyword') || m.includes('bm25')) return 'bm25'
  return 'hybrid'
}

function normalizeTopK(k) {
  const num = Number(k) || 5
  return Math.min(10, Math.max(1, num))
}

function toAskPayload(input) {
  return {
    question: input.question,
    strategy: normalizeStrategy(input.strategy),
    mode: normalizeSearchMode(input.searchMode || input.mode),
    k: normalizeTopK(input.topK || input.k),
    rerank: input.reranking ?? input.rerank ?? true,
    dietary_tag: input.dietaryTag ? input.dietaryTag.trim() : null,
    generate_answer: input.generateAnswer ?? true,
  }
}

function fromAskResponse(response) {
  const citations = (response.citations || []).map((c) => ({
    chunkId: c.chunk_id,
    recipeId: c.recipe_id,
    section: c.section,
  }))

  const retrievedChunks = (response.retrieved_chunks || []).map((chunk) => ({
    rank: chunk.rank,
    initialRank: chunk.initial_rank,
    score: chunk.score,
    text: chunk.text,
    chunkId: chunk.chunk_id,
    recipeId: chunk.recipe_id,
    section: chunk.section,
    recipeTitle: chunk.recipe_title,
    correct: chunk.correct,
    hasAnswer: chunk.has_answer,
  }))

  // Formatted sources for Evidence component
  const sources = retrievedChunks.map((c) => ({
    name: `#${c.rank} · ${c.recipeTitle || c.recipeId || 'Recipe'} ${c.section ? `(${c.section})` : ''}`,
    score: c.score,
    snippet: c.text,
    chunkId: c.chunkId,
    recipeId: c.recipeId,
    section: c.section,
  }))

  // Formatted citation chips for ChatMessage component
  const chips = citations.map((c) => ({
    label: `${c.chunkId}${c.section ? ` · ${c.section}` : ''}`,
    tag: false,
  }))

  return {
    answer: response.answer,
    generated: response.generated ?? true,
    refused: Boolean(response.refused),
    refusedBy: response.refused_by || null,
    refusalReason: response.refusal_reason,
    error: response.error || null,
    traceId: response.trace_id || null,
    model: response.model || null,
    route: response.route || null,
    totalMs: response.total_ms ?? null,
    totalCostUsd: response.total_cost_usd ?? null,
    citations,
    retrievedChunks,
    sources,
    chips,
  }
}

export const assistantApi = {
  async ask(input, signal) {
    if (useMock) return mockAsk(input)
    const payload = toAskPayload(input)
    const response = await request('/api/v1/ask', {
      method: 'POST',
      body: JSON.stringify(payload),
      signal,
    })
    return fromAskResponse(response)
  },

  async ingest(files) {
    if (useMock) return mockIngest(files)
    const body = new FormData()
    files.forEach((file) => body.append('files', file))

    const baseUrl = getApiBaseUrl()
    const url = `${baseUrl}/api/v1/documents`
    const response = await fetch(url, {
      method: 'POST',
      body,
    })

    if (!response.ok) {
      const errBody = await response.json().catch(() => null)
      throw new Error(errBody?.detail || `Upload failed with status ${response.status}`)
    }

    return response.json()
  },

  async inspect(input) {
    if (useMock) return mockInspection()
    const payload = {
      strategy: normalizeStrategy(input.strategy),
      mode: normalizeSearchMode(input.searchMode || input.mode),
      k: normalizeTopK(input.topK || input.k),
      rerank: input.reranking ?? input.rerank ?? true,
    }
    return request('/api/v1/inspection', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },

  async checkHealth() {
    if (useMock) return { status: 'mock' }
    return request('/health')
  },

  async getRecipes() {
    if (useMock) return pdfRecipesFallback
    try {
      const res = await request('/api/v1/recipes')
      if (res && Array.isArray(res.recipes) && res.recipes.length > 0) {
        return res.recipes
      }
    } catch (err) {
      console.warn('Could not fetch /api/v1/recipes from backend, using PDF fallback:', err.message)
    }
    return pdfRecipesFallback
  },

  async runAgent(payload) {
    return request('/agent/ask', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },

  async getMcpTools(config = 'direct') {
    return request(`/mcp/tools?config=${encodeURIComponent(config)}`)
  },

  async runMcp(payload) {
    return request('/mcp/ask', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },

  async runSquad(payload) {
    return request('/squad/ask', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },

  async getTraces(q = '', limit = 30) {
    const params = new URLSearchParams({ limit: String(limit) })
    if (q.trim()) params.set('q', q.trim())
    return request(`/traces?${params.toString()}`)
  },

  async getTraceDetail(traceId) {
    return request(`/traces/${encodeURIComponent(traceId)}`)
  },
}

// Fallback mocks
async function mockAsk(input) {
  await new Promise((resolve) => setTimeout(resolve, 500))
  return {
    answer: `Mock response: Retrieved for "${input.question}" using ${input.strategy} strategy and ${input.searchMode || 'hybrid'} mode.`,
    generated: true,
    refused: false,
    refusalReason: null,
    citations: [{ chunkId: 'R001-B01', recipeId: 'R001', section: 'Ingredients' }],
    retrievedChunks: [
      {
        rank: 1,
        score: 0.945,
        text: 'Mock retrieval result. Connect to the live backend for real recipe chunks.',
        chunkId: 'R001-B01',
        recipeId: 'R001',
        recipeTitle: 'Paneer Butter Masala',
        section: 'Ingredients',
      },
    ],
    sources: [
      {
        name: '#1 · Paneer Butter Masala (Ingredients)',
        score: 0.95,
        snippet: 'Mock retrieval result. Connect to the live backend for real recipe chunks.',
        chunkId: 'R001-B01',
      },
    ],
    chips: [{ label: 'R001-B01 · Ingredients', tag: false }],
  }
}

async function mockIngest(files) {
  await new Promise((resolve) => setTimeout(resolve, 600))
  return {
    files: files.map((f) => ({ name: f.name, status: 'ingested', chunksIndexed: 4 })),
    totalChunksIndexed: files.length * 4,
  }
}

async function mockInspection() {
  await new Promise((resolve) => setTimeout(resolve, 400))
  return {
    counts: { success: 20, retrieval_failure: 2, generation_failure: 1 },
    questions: [
      {
        qid: 'Q01',
        question: 'How much cream is needed for paneer butter masala?',
        label: 'success',
        reason: 'Gold chunk found at rank 1 with answer text.',
        gold: 'R001',
        expected_answer: '1/2 cup (120 ml) heavy cream',
        first_hit_rank: 1,
        answer_text_in_topk: true,
        retrievedChunks: [
          {
            rank: 1,
            chunkId: 'R001-B02',
            score: 0.9421,
            text: 'Finish with 1/2 cup heavy cream off the heat.',
            recipeTitle: 'Paneer Butter Masala',
            section: 'Ingredients',
            correct: true,
            hasAnswer: true,
          },
        ],
      },
    ],
  }
}
