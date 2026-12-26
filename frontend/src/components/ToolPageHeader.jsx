import { Link } from 'react-router-dom'
import { ArrowLeft } from 'lucide-react'
import { CATEGORY_MAP } from '../data/tools'

export default function ToolPageHeader({ tool }) {
  const Icon = tool.icon
  const cat = CATEGORY_MAP[tool.category]

  return (
    <div className="mb-6">
      <Link
        to={`/?category=${tool.category}`}
        className="mb-4 inline-flex items-center gap-1.5 text-xs font-semibold text-slate-500 transition hover:text-brand-600 dark:text-slate-400 dark:hover:text-brand-400"
      >
        <ArrowLeft className="h-3.5 w-3.5" />
        Back to {cat?.name || 'Dashboard'}
      </Link>

      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="flex items-start gap-4">
          <div className={`flex h-13 w-13 shrink-0 items-center justify-center rounded-2xl bg-gradient-to-br p-3 text-white shadow-md ${cat?.accent}`}>
            <Icon className="h-7 w-7" />
          </div>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-2xl font-extrabold tracking-tight text-slate-900 dark:text-white">
                {tool.name}
              </h1>
              {tool.badge && (
                <span className="rounded-full bg-gradient-to-r from-navy-800 to-brand-600 px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wider text-white">
                  {tool.badge}
                </span>
              )}
              <span className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${cat?.badgeClass}`}>
                {cat?.shortName}
              </span>
            </div>
            <p className="mt-1 max-w-2xl text-sm text-slate-500 dark:text-slate-400">
              {tool.description}
            </p>
          </div>
        </div>
      </div>
    </div>
  )
}
