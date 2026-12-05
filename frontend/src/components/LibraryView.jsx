import { useState, useRef } from 'react'
import { Plus, UploadCloud, CheckCircle2, AlertCircle, Loader2, Search, Filter, Sparkles, ChefHat, Flame, BookOpen } from 'lucide-react'
import Chip from './Chip'
import { assistantApi } from '../api/assistantApi'

const ACCEPTED_EXTENSIONS = '.pdf,.docx,.doc,.md,.txt,.json,.csv,.html'

export default function LibraryView({ onUpload, recipes = [], onSelectRecipeForChat, isLoadingRecipes = false }) {
  const [localRecipes, setLocalRecipes] = useState(recipes)
  const [searchQuery, setSearchQuery] = useState('')
  const [selectedTag, setSelectedTag] = useState('all')
  const [selectedRecipe, setSelectedRecipe] = useState(null)
  const [isUploading, setIsUploading] = useState(false)
  const [uploadResult, setUploadResult] = useState(null)
  const [uploadError, setUploadError] = useState(null)
  const [isDragging, setIsDragging] = useState(false)
  const fileInputRef = useRef(null)

  // Sync with prop when parent loads recipes from PDF/backend
  const displayRecipes = localRecipes.length > 0 ? localRecipes : recipes

  const handleFiles = async (fileList) => {
    const files = Array.from(fileList || [])
    if (files.length === 0) return

    setIsUploading(true)
    setUploadResult(null)
    setUploadError(null)

    try {
      const result = await assistantApi.ingest(files)
      setUploadResult(result)

      const successful = (result.files || []).filter((f) => f.status === 'ingested')
      if (successful.length > 0) {
        const newCards = successful.map((f, i) => {
          const ext = f.name.split('.').pop()?.toUpperCase() || 'DOC'
          return {
            id: `uploaded-${Date.now()}-${i}`,
            icon: '📄',
            title: f.name.replace(/\.[^/.]+$/, '').replace(/[-_]/g, ' '),
            country: 'Uploaded',
            cuisine: 'Custom Recipe',
            meta: `${f.name} · ${f.chunksIndexed || 4} chunks · indexed`,
            dietary: ['User Ingested'],
            overview: `Uploaded file ${f.name} indexed into both basic and structured ChromaDB collections.`,
          }
        })
        setLocalRecipes((prev) => [...newCards, ...(prev.length > 0 ? prev : recipes)])
      }
    } catch (err) {
      setUploadError(err.message || 'Failed to upload and index files.')
    } finally {
      setIsUploading(false)
      if (fileInputRef.current) {
        fileInputRef.current.value = ''
      }
    }
  }

  const handleDrop = (e) => {
    e.preventDefault()
    setIsDragging(false)
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      handleFiles(e.dataTransfer.files)
    }
  }

  const handleDragOver = (e) => {
    e.preventDefault()
    setIsDragging(true)
  }

  const handleDragLeave = () => {
    setIsDragging(false)
  }

  const openPicker = () => {
    if (onUpload) onUpload()
    fileInputRef.current?.click()
  }

  // Filter recipes dynamically
  const filteredRecipes = displayRecipes.filter((r) => {
    const matchesSearch =
      !searchQuery ||
      r.title?.toLowerCase().includes(searchQuery.toLowerCase()) ||
      r.cuisine?.toLowerCase().includes(searchQuery.toLowerCase()) ||
      r.country?.toLowerCase().includes(searchQuery.toLowerCase()) ||
      r.origin?.toLowerCase().includes(searchQuery.toLowerCase()) ||
      r.id?.toLowerCase().includes(searchQuery.toLowerCase())

    const matchesTag =
      selectedTag === 'all' ||
      (r.dietary || []).some((t) => t.toLowerCase() === selectedTag.toLowerCase())

    return matchesSearch && matchesTag
  })

  // Extract all unique dietary tags dynamically from the PDF recipes
  const allDietaryTags = Array.from(
    new Set(displayRecipes.flatMap((r) => r.dietary || []).filter(Boolean))
  )

  return (
    <div className="flex-1 overflow-y-auto px-10 py-8">
      {/* Hidden file input */}
      <input
        ref={fileInputRef}
        type="file"
        multiple
        accept={ACCEPTED_EXTENSIONS}
        onChange={(e) => handleFiles(e.target.files)}
        className="hidden"
      />

      {/* Header */}
      <div className="max-w-[980px] mx-auto flex justify-between items-end mb-6">
        <div>
          <div className="text-[11px] font-bold uppercase tracking-wider text-accent mb-1">
            Pantry-to-Plate Assistant · Corpus
          </div>
          <h1 className="font-serif text-[26px] font-semibold">Recipe Library</h1>
          <p className="text-[13px] text-muted mt-1">
            {displayRecipes.length} recipe cards dynamically indexed from{' '}
            <span className="text-text font-medium">data/recipes/</span> and ChromaDB.
          </p>
        </div>
        <button
          onClick={openPicker}
          disabled={isUploading}
          className="flex items-center gap-2 px-4 py-2.5 rounded-sm bg-accent text-[#1B1509] text-[13px] font-bold hover:brightness-105 transition-all disabled:opacity-50"
        >
          {isUploading ? <Loader2 size={14} className="animate-spin" /> : <Plus size={14} strokeWidth={2.4} />}
          {isUploading ? 'Indexing files...' : 'Upload recipes'}
        </button>
      </div>

      {/* Upload Feedback Banners */}
      {uploadResult && (
        <div className="max-w-[980px] mx-auto mb-4 p-3.5 rounded-md bg-herbSoft border border-herb flex items-start gap-2.5 text-[13px] text-text">
          <CheckCircle2 size={16} className="text-herb flex-shrink-0 mt-0.5" />
          <div className="flex-1">
            <span className="font-semibold text-herb">
              Indexed {uploadResult.files?.filter((f) => f.status === 'ingested').length || 0} file(s)
            </span>{' '}
            ({uploadResult.totalChunksIndexed} total chunks indexed into ChromaDB).
            {uploadResult.files?.some((f) => f.status === 'failed') && (
              <ul className="mt-1.5 text-[12px] text-red-400 space-y-0.5">
                {uploadResult.files
                  .filter((f) => f.status === 'failed')
                  .map((f, idx) => (
                    <li key={idx}>⚠️ {f.name}: {f.error}</li>
                  ))}
              </ul>
            )}
          </div>
        </div>
      )}

      {uploadError && (
        <div className="max-w-[980px] mx-auto mb-4 p-3.5 rounded-md bg-red-500/10 border border-red-500/30 flex items-start gap-2.5 text-[13px] text-red-400">
          <AlertCircle size={16} className="text-red-400 flex-shrink-0 mt-0.5" />
          <div className="flex-1">
            <span className="font-semibold">Upload failed:</span> {uploadError}
          </div>
        </div>
      )}

      {/* Drag & Drop Zone */}
      <div
        onClick={openPicker}
        onDrop={handleDrop}
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        className={`max-w-[980px] mx-auto border-[1.5px] border-dashed rounded-lg p-6 text-center text-[13px] mb-6 cursor-pointer transition-colors ${
          isDragging
            ? 'border-accent bg-accentSoft/30 text-accent'
            : isUploading
            ? 'border-accent/40 bg-surface text-muted pointer-events-none'
            : 'border-border text-faint hover:border-accent hover:text-muted bg-surface/50'
        }`}
      >
        {isUploading ? (
          <div className="flex flex-col items-center justify-center py-1">
            <Loader2 size={22} className="animate-spin text-accent mb-2" />
            <strong className="block text-text text-[14px] font-semibold mb-1">
              Extracting & chunking recipes...
            </strong>
            <span>Generating dual representations (Basic & Structured) and upserting to ChromaDB</span>
          </div>
        ) : (
          <>
            <UploadCloud size={22} className="mx-auto mb-1.5 text-accent opacity-80" />
            <strong className="block text-text text-[13.5px] font-semibold mb-0.5">
              Add more recipes to your library
            </strong>
            <span>Drop PDF, DOCX, Markdown, Text, JSON, CSV, HTML files here or click to browse</span>
          </>
        )}
      </div>

      {/* Search & Filter Toolbar */}
      <div className="max-w-[980px] mx-auto mb-6 flex flex-col sm:flex-row gap-3 items-stretch sm:items-center justify-between">
        <div className="relative flex-1 max-w-[360px]">
          <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-faint" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search recipes, origin, or cuisine…"
            className="w-full bg-surface border border-border rounded-md pl-9 pr-3 py-2 text-[13px] text-text placeholder:text-faint focus:outline-none focus:border-accent"
          />
        </div>

        {/* Dietary Filter Pills */}
        <div className="flex items-center gap-1.5 overflow-x-auto pb-1 sm:pb-0">
          <button
            onClick={() => setSelectedTag('all')}
            className={`text-[11.5px] px-2.5 py-1 rounded-sm capitalize transition-colors flex-shrink-0 ${
              selectedTag === 'all'
                ? 'bg-accent text-[#1B1509] font-bold'
                : 'bg-surface border border-border text-muted hover:text-text'
            }`}
          >
            All ({displayRecipes.length})
          </button>
          {allDietaryTags.map((tag) => (
            <button
              key={tag}
              onClick={() => setSelectedTag(tag)}
              className={`text-[11.5px] px-2.5 py-1 rounded-sm capitalize transition-colors flex-shrink-0 ${
                selectedTag === tag
                  ? 'bg-accent text-[#1B1509] font-bold'
                  : 'bg-surface border border-border text-muted hover:text-text'
              }`}
            >
              {tag}
            </button>
          ))}
        </div>
      </div>

      {/* Recipe Cards Grid */}
      {isLoadingRecipes && displayRecipes.length === 0 ? (
        <div className="text-center py-16 text-muted">
          <Loader2 size={28} className="animate-spin mx-auto mb-3 text-accent" />
          <p className="text-[14px]">Loading recipes from PDF compendium...</p>
        </div>
      ) : filteredRecipes.length === 0 ? (
        <div className="text-center py-16 text-faint">
          <ChefHat size={36} className="mx-auto mb-3 opacity-40 text-accent" />
          <p className="text-[14px] text-muted font-medium">No recipes matched your search</p>
          <p className="text-[12px] mt-1">Try clearing filters or searching another keyword.</p>
        </div>
      ) : (
        <div className="max-w-[980px] mx-auto grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {filteredRecipes.map((r) => (
            <div
              key={r.id}
              className="bg-surface border border-border rounded-lg p-4.5 flex flex-col justify-between hover:border-accent/60 transition-all group"
            >
              <div>
                <div className="flex items-start justify-between gap-2 mb-2">
                  <div className="w-[34px] h-[34px] rounded-lg bg-accentSoft flex items-center justify-center text-accent text-[17px] flex-shrink-0">
                    {r.icon || '🍲'}
                  </div>
                  <div className="flex items-center gap-1.5">
                    {r.id && (
                      <span className="font-mono text-[11px] font-bold text-accent bg-accentSoft/50 px-1.5 py-0.5 rounded">
                        {r.id}
                      </span>
                    )}
                    {r.country && (
                      <span className="text-[11px] text-faint uppercase tracking-wider font-semibold">
                        {r.country}
                      </span>
                    )}
                  </div>
                </div>

                <h3 className="text-[14.5px] font-semibold text-text mb-1 leading-snug group-hover:text-accent transition-colors">
                  {r.title}
                </h3>

                {(r.origin || r.cuisine) && (
                  <div className="text-[12px] text-muted mb-2">
                    {r.origin ? `${r.origin} · ` : ''}
                    {r.cuisine || ''}
                  </div>
                )}

                {r.overview && (
                  <p className="text-[12px] text-faint leading-relaxed line-clamp-2 mb-3">
                    {r.overview}
                  </p>
                )}

                {/* Tags */}
                <div className="flex flex-wrap gap-1.5 mb-3">
                  {(r.dietary || []).map((t, idx) => (
                    <Chip key={idx} label={t} tag={t.toLowerCase().includes('vegan') || t.toLowerCase().includes('veg')} />
                  ))}
                  {r.prep && <span className="text-[10.5px] px-1.5 py-0.5 rounded bg-surface2 text-muted border border-border">{r.prep}</span>}
                  {r.serves && <span className="text-[10.5px] px-1.5 py-0.5 rounded bg-surface2 text-muted border border-border">{r.serves}</span>}
                </div>
              </div>

              {/* Card Actions */}
              <div className="pt-3 border-t border-border/60 flex items-center justify-between mt-auto">
                <button
                  type="button"
                  onClick={() => setSelectedRecipe(r)}
                  className="text-[11.5px] font-semibold text-muted hover:text-text flex items-center gap-1 transition-colors"
                >
                  <BookOpen size={12} />
                  View Details
                </button>

                <button
                  type="button"
                  onClick={() => onSelectRecipeForChat && onSelectRecipeForChat(`What are the authentic ingredients and cooking method for ${r.title}?`)}
                  className="text-[11.5px] font-semibold text-accent hover:underline flex items-center gap-1"
                >
                  <Sparkles size={12} />
                  Ask Mise
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Recipe Detail Modal */}
      {selectedRecipe && (
        <div className="fixed inset-0 z-50 bg-black/60 flex items-center justify-center p-4 backdrop-blur-xs">
          <div className="bg-surface border border-border rounded-xl max-w-[620px] w-full max-h-[85vh] flex flex-col overflow-hidden shadow-2xl">
            <div className="px-6 py-4.5 border-b border-border flex items-center justify-between">
              <div className="flex items-center gap-3">
                <div className="w-9 h-9 rounded-lg bg-accentSoft text-accent flex items-center justify-center text-xl">
                  {selectedRecipe.icon || '🍲'}
                </div>
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-[11px] font-bold text-accent">{selectedRecipe.id}</span>
                    <span className="text-[11px] text-faint uppercase font-semibold">{selectedRecipe.country}</span>
                  </div>
                  <h2 className="text-[16px] font-semibold text-text">{selectedRecipe.title}</h2>
                </div>
              </div>
              <button
                onClick={() => setSelectedRecipe(null)}
                className="w-7 h-7 rounded-md flex items-center justify-center text-muted hover:bg-surface2 hover:text-text"
              >
                ✕
              </button>
            </div>

            <div className="p-6 overflow-y-auto space-y-4 text-[13px]">
              <div className="grid grid-cols-3 gap-2.5 p-3 rounded-md bg-surface2 border border-border text-[12px]">
                <div>
                  <span className="text-faint block">Origin</span>
                  <span className="font-medium text-text">{selectedRecipe.origin || 'Regional'}</span>
                </div>
                <div>
                  <span className="text-faint block">Prep & Cook</span>
                  <span className="font-medium text-text">{selectedRecipe.prep || 'Traditional'}</span>
                </div>
                <div>
                  <span className="text-faint block">Servings</span>
                  <span className="font-medium text-text">{selectedRecipe.serves || '4 servings'}</span>
                </div>
              </div>

              <div>
                <h4 className="font-semibold text-text mb-1 text-[12.5px] uppercase tracking-wider text-muted">
                  Regional Overview
                </h4>
                <p className="text-muted leading-relaxed whitespace-pre-wrap">{selectedRecipe.overview}</p>
              </div>

              {selectedRecipe.chefSecret && (
                <div className="p-3.5 rounded-md bg-accentSoft/30 border border-accent/40 text-text">
                  <div className="flex items-center gap-1.5 font-semibold text-accent mb-1 text-[12px]">
                    <Flame size={14} />
                    Chef's Regional Secret
                  </div>
                  <p className="text-[12.5px] text-muted leading-relaxed">{selectedRecipe.chefSecret}</p>
                </div>
              )}

              {selectedRecipe.nutrition && (
                <div>
                  <h4 className="font-semibold text-text mb-1 text-[12.5px] uppercase tracking-wider text-muted">
                    Standardized Nutritional Metrics
                  </h4>
                  <p className="text-muted font-mono text-[11.5px] bg-surface2 p-2.5 rounded border border-border">
                    {selectedRecipe.nutrition}
                  </p>
                </div>
              )}
            </div>

            <div className="px-6 py-3.5 border-t border-border bg-surface2 flex items-center justify-between">
              <span className="text-[11.5px] text-faint">{selectedRecipe.meta}</span>
              <button
                type="button"
                onClick={() => {
                  const query = `What are the authentic ingredients and cooking method for ${selectedRecipe.title}?`
                  setSelectedRecipe(null)
                  if (onSelectRecipeForChat) onSelectRecipeForChat(query)
                }}
                className="flex items-center gap-1.5 px-4 py-2 rounded-sm bg-accent text-[#1B1509] text-[12.5px] font-bold hover:brightness-105"
              >
                <Sparkles size={13} />
                Ask Mise About This Recipe
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
