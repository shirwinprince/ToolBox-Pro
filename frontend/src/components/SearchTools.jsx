import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Search, X, ArrowRight } from 'lucide-react'
import { CATEGORY_MAP, searchTools } from '../data/tools'

export default function SearchTools({ value = '', onChange, placeholder = 'Search 44+ tools (e.g. background, merge, qr, json)...' }) {
  const [focused, setFocused] = useState(false)
  const [localQuery, setLocalQuery] = useState(value)
  const inputRef = useRef(null)
  const wrapperRef = useRef(null)
  const navigate = useNavigate()

  useEffect(() => {
    setLocalQuery(value)
  }, [value])

  useEffect(() => {
    const onKeyDown = (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault()
        inputRef.current?.focus()
      } else if (e.key === 'Escape') {
        setFocused(false)
        inputRef.current?.blur()
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [])

  useEffect(() => {
    const onClickOutside = (e) => {
      if (wrapperRef.current && !wrapperRef.current.contains(e.target)) {
        setFocused(false)
      }
    }
    document.addEventListener('mousedown', onClickOutside)
    return () => document.removeEventListener('mousedown', onClickOutside)
  }, [])

  const handleChange = (v) => {
    setLocalQuery(v)
    onChange?.(v)
  }

  const results = localQuery.trim() ? searchTools(localQuery).slice(0, 8) : []

  return (
    <div ref={wrapperRef} className="relative w-full">
      <div className="relative flex items-center">
        <Search className="pointer-events-none absolute left-3.5 h-4 w-4 text-slate-400" />
        <input
          ref={inputRef}
          type="text"
          value={localQuery}
          onChange={(e) => handleChange(e.target.value)}
          onFocus={() => setFocused(true)}
          placeholder={placeholder}
          className="w-full rounded-xl border border-slate-200 bg-slate-50/80 py-2.5 pl-10 pr-20 text-sm text-slate-900 placeholder-slate-400 transition focus:border-brand-500 focus:bg-white focus:outline-none focus:ring-2 focus:ring-brand-500/20 dark:border-slate-700/80 dark:bg-navy-950/70 dark:text-slate-100 dark:placeholder-slate-500 dark:focus:bg-navy-950"
        />
        <div className="absolute right-3 flex items-center gap-1.5">
          {localQuery ? (
            <button
              type="button"
              onClick={() => handleChange('')}
              className="rounded-md p-1 text-slate-400 hover:bg-slate-200/70 hover:text-slate-600 dark:hover:bg-slate-700"
              aria-label="Clear search"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          ) : (
            <kbd className="hidden rounded-md border border-slate-200 bg-white px-1.5 py-0.5 font-mono text-[10px] font-medium text-slate-400 dark:border-slate-700 dark:bg-slate-800 sm:inline-block">
              Ctrl K
            </kbd>
          )}
        </div>
      </div>

      {/* Instant jump dropdown */}
      {focused && localQuery.trim() && (
        <div className="absolute left-0 right-0 top-full z-50 mt-2 overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xl dark:border-slate-700 dark:bg-[#111833]">
          {results.length === 0 ? (
            <div className="px-4 py-6 text-center text-sm text-slate-500 dark:text-slate-400">
              No tools matching “{localQuery}”
            </div>
          ) : (
            <ul className="max-h-80 divide-y divide-slate-100 overflow-y-auto dark:divide-slate-800">
              {results.map((tool) => {
                const Icon = tool.icon
                const cat = CATEGORY_MAP[tool.category]
                return (
                  <li key={tool.id}>
                    <button
                      type="button"
                      onClick={() => {
                        navigate(tool.path)
                        setFocused(false)
                      }}
                      className="flex w-full items-center gap-3 px-4 py-3 text-left transition hover:bg-brand-50/70 dark:hover:bg-slate-800/70"
                    >
                      <div className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl ${cat?.iconBg}`}>
                        <Icon className="h-4.5 w-4.5" />
                      </div>
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center gap-2">
                          <span className="truncate text-sm font-semibold text-slate-900 dark:text-white">
                            {tool.name}
                          </span>
                          <span className={`rounded-full px-2 py-0.5 text-[10px] font-medium ${cat?.badgeClass}`}>
                            {cat?.shortName}
                          </span>
                        </div>
                        <p className="truncate text-xs text-slate-500 dark:text-slate-400">
                          {tool.description}
                        </p>
                      </div>
                      <ArrowRight className="h-4 w-4 shrink-0 text-slate-300 dark:text-slate-600" />
                    </button>
                  </li>
                )
              })}
            </ul>
          )}
        </div>
      )}
    </div>
  )
}
