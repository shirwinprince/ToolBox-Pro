import { Link, useLocation } from 'react-router-dom'
import { ChevronRight, Home, Layers, Sparkles, X } from 'lucide-react'
import { CATEGORIES, TOOLS } from '../data/tools'

export default function Sidebar({ isOpen, onClose, selectedCategory, onSelectCategory }) {
  const location = useLocation()
  const isHome = location.pathname === '/'

  const handleCategoryClick = (catId) => {
    onSelectCategory?.(catId)
    onClose?.()
  }

  return (
    <>
      {/* Mobile backdrop */}
      {isOpen && (
        <div
          className="fixed inset-0 z-40 bg-slate-900/50 backdrop-blur-sm lg:hidden"
          onClick={onClose}
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-50 flex w-64 flex-col border-r border-slate-200/80 bg-white transition-transform duration-200 ease-out dark:border-slate-800/80 dark:bg-[#0E152E] lg:static lg:translate-x-0 ${
          isOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        {/* Brand */}
        <div className="flex h-16 items-center justify-between border-b border-slate-200/70 px-5 dark:border-slate-800/70">
          <Link to="/" onClick={() => handleCategoryClick('all')} className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-navy-800 via-navy-700 to-brand-600 text-white shadow-sm">
              <Layers className="h-5 w-5" />
            </div>
            <div>
              <div className="text-base font-extrabold tracking-tight text-navy-900 dark:text-white">
                ToolBox <span className="text-brand-600 dark:text-brand-400">Pro</span>
              </div>
              <div className="text-[10px] font-medium uppercase tracking-widest text-slate-400">
                Utility Suite
              </div>
            </div>
          </Link>
          <button
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800 lg:hidden"
            aria-label="Close sidebar"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Nav Links */}
        <div className="flex-1 overflow-y-auto px-3 py-4">
          <div className="mb-2 px-3 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
            Workspace
          </div>
          <nav className="space-y-1">
            <Link
              to="/"
              onClick={() => handleCategoryClick('all')}
              className={`flex items-center justify-between rounded-xl px-3 py-2.5 text-sm font-medium transition ${
                isHome && selectedCategory === 'all'
                  ? 'bg-gradient-to-r from-navy-800 to-brand-600 text-white shadow-sm'
                  : 'text-slate-700 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800/70'
              }`}
            >
              <span className="flex items-center gap-2.5">
                <Home className="h-4 w-4" />
                Dashboard
              </span>
              <span
                className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                  isHome && selectedCategory === 'all'
                    ? 'bg-white/20 text-white'
                    : 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300'
                }`}
              >
                {TOOLS.length}
              </span>
            </Link>
          </nav>

          <div className="mb-2 mt-6 px-3 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
            Categories
          </div>
          <nav className="space-y-1">
            {CATEGORIES.map((cat) => {
              const Icon = cat.icon
              const count = TOOLS.filter((t) => t.category === cat.id).length
              const active = isHome && selectedCategory === cat.id
              return (
                <Link
                  key={cat.id}
                  to={`/?category=${cat.id}`}
                  onClick={() => handleCategoryClick(cat.id)}
                  className={`group flex items-center justify-between rounded-xl px-3 py-2.5 text-sm font-medium transition ${
                    active
                      ? 'bg-brand-50 text-brand-700 dark:bg-brand-500/15 dark:text-brand-300'
                      : 'text-slate-700 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800/70'
                  }`}
                >
                  <span className="flex items-center gap-2.5 truncate">
                    <Icon
                      className={`h-4 w-4 shrink-0 ${
                        active ? 'text-brand-600 dark:text-brand-400' : 'text-slate-400 group-hover:text-navy-700 dark:group-hover:text-slate-200'
                      }`}
                    />
                    <span className="truncate">{cat.shortName}</span>
                  </span>
                  <span className="flex items-center gap-1 text-xs text-slate-400">
                    {count}
                    <ChevronRight className="h-3.5 w-3.5 opacity-0 transition group-hover:opacity-100" />
                  </span>
                </Link>
              )
            })}
          </nav>
        </div>

        {/* Bottom promo card */}
        <div className="border-t border-slate-200/70 p-3 dark:border-slate-800/70">
          <div className="rounded-xl bg-gradient-to-br from-navy-900 to-brand-700 p-3.5 text-white">
            <div className="flex items-center gap-2 text-xs font-semibold text-brand-200">
              <Sparkles className="h-3.5 w-3.5" />
              100% Real Processing
            </div>
            <p className="mt-1 text-[11px] leading-relaxed text-slate-200/90">
              Powered by FastAPI, rembg, PyMuPDF, OpenCV, Pillow & LibreOffice. Files auto-delete after processing.
            </p>
          </div>
        </div>
      </aside>
    </>
  )
}
