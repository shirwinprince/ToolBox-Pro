import { useEffect, useMemo } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Clock, Flame, Layers, ShieldCheck, Trash2, Zap } from 'lucide-react'
import { CATEGORIES, TOOLS, searchTools } from '../data/tools'
import ToolCard from '../components/ToolCard'
import CategorySection from '../components/CategorySection'
import EmptyState from '../components/EmptyState'

export default function Dashboard({
  searchQuery,
  onSearchChange,
  selectedCategory,
  onSelectCategory,
  recentTools,
  onClearRecent,
}) {
  const [searchParams, setSearchParams] = useSearchParams()

  useEffect(() => {
    const paramCat = searchParams.get('category')
    if (paramCat && (paramCat === 'all' || CATEGORIES.some((c) => c.id === paramCat))) {
      onSelectCategory(paramCat)
    }
  }, [searchParams, onSelectCategory])

  const handleCategoryFilter = (catId) => {
    onSelectCategory(catId)
    if (catId === 'all') {
      setSearchParams({})
    } else {
      setSearchParams({ category: catId })
    }
  }

  const filteredTools = useMemo(
    () => searchTools(searchQuery, selectedCategory),
    [searchQuery, selectedCategory]
  )

  const popularTools = useMemo(() => TOOLS.filter((t) => t.popular), [])
  const isFiltering = Boolean(searchQuery.trim()) || selectedCategory !== 'all'

  return (
    <div className="space-y-8">
      {/* Hero Banner */}
      {!isFiltering && (
        <section className="relative overflow-hidden rounded-3xl bg-gradient-to-br from-navy-900 via-navy-800 to-brand-700 p-6 text-white shadow-lg sm:p-10">
          <div className="pointer-events-none absolute -right-16 -top-16 h-64 w-64 rounded-full bg-brand-400/20 blur-3xl" />
          <div className="pointer-events-none absolute -bottom-20 left-1/3 h-64 w-64 rounded-full bg-indigo-400/20 blur-3xl" />

          <div className="relative z-10 max-w-2xl">
            <div className="inline-flex items-center gap-2 rounded-full bg-white/10 px-3.5 py-1 text-xs font-semibold text-brand-100 ring-1 ring-white/20 backdrop-blur">
              <Zap className="h-3.5 w-3.5 text-amber-300" />
              All-in-One Production Utility Platform
            </div>
            <h1 className="mt-4 text-3xl font-extrabold tracking-tight sm:text-4xl">
              Every file, image, PDF & text tool in{' '}
              <span className="bg-gradient-to-r from-brand-200 to-purple-200 bg-clip-text text-transparent">
                one workspace.
              </span>
            </h1>
            <p className="mt-3 text-sm leading-relaxed text-indigo-100/90 sm:text-base">
              Real server-side processing powered by Python FastAPI, rembg AI, PyMuPDF, OpenCV, Pillow, pdf2docx, and LibreOffice. No fake demos, no watermarks, automatic file cleanup.
            </p>

            <div className="mt-6 flex flex-wrap gap-6 text-xs text-indigo-100/90">
              <div className="flex items-center gap-2">
                <Layers className="h-4 w-4 text-brand-300" />
                <span><strong className="text-white">{TOOLS.length}</strong> Working Tools</span>
              </div>
              <div className="flex items-center gap-2">
                <ShieldCheck className="h-4 w-4 text-emerald-300" />
                <span>Auto-deleted Temp Files</span>
              </div>
              <div className="flex items-center gap-2">
                <Zap className="h-4 w-4 text-amber-300" />
                <span>FastAPI + React Vite</span>
              </div>
            </div>
          </div>
        </section>
      )}

      {/* Category Filter Pills */}
      <div className="flex flex-wrap items-center gap-2">
        <button
          onClick={() => handleCategoryFilter('all')}
          className={`rounded-full px-4 py-2 text-xs font-semibold transition ${
            selectedCategory === 'all'
              ? 'bg-navy-800 text-white shadow-sm dark:bg-brand-600'
              : 'border border-slate-200 bg-white text-slate-600 hover:border-brand-300 hover:text-navy-800 dark:border-slate-700 dark:bg-slate-800/60 dark:text-slate-300'
          }`}
        >
          All Tools ({TOOLS.length})
        </button>
        {CATEGORIES.map((cat) => {
          const active = selectedCategory === cat.id
          const count = TOOLS.filter((t) => t.category === cat.id).length
          return (
            <button
              key={cat.id}
              onClick={() => handleCategoryFilter(cat.id)}
              className={`rounded-full px-4 py-2 text-xs font-semibold transition ${
                active
                  ? 'bg-brand-600 text-white shadow-sm'
                  : 'border border-slate-200 bg-white text-slate-600 hover:border-brand-300 hover:text-navy-800 dark:border-slate-700 dark:bg-slate-800/60 dark:text-slate-300'
              }`}
            >
              {cat.shortName} ({count})
            </button>
          )
        })}
      </div>

      {/* Recently Used Section */}
      {!isFiltering && recentTools.length > 0 && (
        <section className="space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-100 text-navy-800 dark:bg-indigo-500/20 dark:text-indigo-300">
                <Clock className="h-4 w-4" />
              </div>
              <h2 className="text-lg font-bold tracking-tight text-slate-900 dark:text-white">
                Recently Used
              </h2>
            </div>
            <button
              onClick={onClearRecent}
              className="inline-flex items-center gap-1 text-xs font-medium text-slate-400 transition hover:text-rose-500"
            >
              <Trash2 className="h-3.5 w-3.5" /> Clear
            </button>
          </div>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
            {recentTools.map((tool) => (
              <ToolCard key={tool.id} tool={tool} compact />
            ))}
          </div>
        </section>
      )}

      {/* Popular Tools Section */}
      {!isFiltering && (
        <section className="space-y-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-purple-100 text-brand-700 dark:bg-purple-500/20 dark:text-brand-300">
              <Flame className="h-4 w-4" />
            </div>
            <h2 className="text-lg font-bold tracking-tight text-slate-900 dark:text-white">
              Popular Tools
            </h2>
          </div>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {popularTools.map((tool) => (
              <ToolCard key={tool.id} tool={tool} />
            ))}
          </div>
        </section>
      )}

      {/* Filtered Results or Full Category Sections */}
      {isFiltering ? (
        <section className="space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-bold text-slate-900 dark:text-white">
              {searchQuery.trim()
                ? `Search results for “${searchQuery.trim()}”`
                : CATEGORIES.find((c) => c.id === selectedCategory)?.name}
              <span className="ml-2 text-sm font-normal text-slate-400">
                ({filteredTools.length} found)
              </span>
            </h2>
            {(searchQuery.trim() || selectedCategory !== 'all') && (
              <button
                onClick={() => {
                  onSearchChange('')
                  handleCategoryFilter('all')
                }}
                className="text-xs font-semibold text-brand-600 hover:underline dark:text-brand-400"
              >
                Reset filters
              </button>
            )}
          </div>

          {filteredTools.length === 0 ? (
            <EmptyState
              title="No matching tools"
              description={`We couldn't find any tool matching "${searchQuery}". Try keywords like PDF, compress, QR, JSON, or password.`}
              action={
                <button
                  onClick={() => {
                    onSearchChange('')
                    handleCategoryFilter('all')
                  }}
                  className="btn-secondary"
                >
                  Show all tools
                </button>
              }
            />
          ) : (
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
              {filteredTools.map((tool) => (
                <ToolCard key={tool.id} tool={tool} />
              ))}
            </div>
          )}
        </section>
      ) : (
        <div className="space-y-10">
          {CATEGORIES.map((cat) => (
            <CategorySection
              key={cat.id}
              category={cat}
              tools={TOOLS.filter((t) => t.category === cat.id)}
            />
          ))}
        </div>
      )}
    </div>
  )
}
