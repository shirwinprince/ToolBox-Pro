import { Link } from 'react-router-dom'
import { ArrowUpRight } from 'lucide-react'
import { CATEGORY_MAP } from '../data/tools'

export default function ToolCard({ tool, compact = false }) {
  const Icon = tool.icon
  const cat = CATEGORY_MAP[tool.category]

  return (
    <Link
      to={tool.path}
      className="group relative flex flex-col rounded-2xl border border-slate-200/80 bg-white p-5 shadow-card transition-all duration-200 hover:-translate-y-0.5 hover:border-brand-300 hover:shadow-card-hover dark:border-slate-800/80 dark:bg-[#111833] dark:hover:border-brand-500/50"
    >
      <div className="flex items-start justify-between gap-3">
        <div
          className={`flex h-11 w-11 items-center justify-center rounded-xl transition-transform duration-200 group-hover:scale-105 ${cat?.iconBg}`}
        >
          <Icon className="h-5 w-5" />
        </div>
        <div className="flex items-center gap-1.5">
          {tool.badge && (
            <span className="rounded-full bg-gradient-to-r from-navy-800 to-brand-600 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-white">
              {tool.badge}
            </span>
          )}
          <ArrowUpRight className="h-4 w-4 text-slate-300 transition-all duration-200 group-hover:translate-x-0.5 group-hover:-translate-y-0.5 group-hover:text-brand-600 dark:text-slate-600 dark:group-hover:text-brand-400" />
        </div>
      </div>

      <h3 className="mt-4 text-sm font-bold text-slate-900 group-hover:text-navy-800 dark:text-white dark:group-hover:text-brand-300">
        {tool.name}
      </h3>
      {!compact && (
        <p className="mt-1.5 line-clamp-2 text-xs leading-relaxed text-slate-500 dark:text-slate-400">
          {tool.description}
        </p>
      )}

      <div className="mt-auto pt-3.5">
        <span className={`inline-flex rounded-full px-2.5 py-0.5 text-[10px] font-semibold ${cat?.badgeClass}`}>
          {cat?.shortName}
        </span>
      </div>
    </Link>
  )
}
