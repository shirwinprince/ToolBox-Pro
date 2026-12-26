import { Menu, Moon, Sun, Activity } from 'lucide-react'
import SearchTools from './SearchTools'

export default function Navbar({
  onMenuClick,
  isDark,
  onToggleTheme,
  searchQuery,
  onSearchChange,
  backendStatus,
}) {
  return (
    <header className="glass-panel sticky top-0 z-30 flex h-16 items-center justify-between gap-4 border-b border-slate-200/80 px-4 dark:border-slate-800/80 sm:px-6">
      <div className="flex flex-1 items-center gap-3">
        <button
          onClick={onMenuClick}
          className="rounded-xl border border-slate-200 p-2 text-slate-600 transition hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800 lg:hidden"
          aria-label="Open navigation menu"
        >
          <Menu className="h-5 w-5" />
        </button>

        <div className="w-full max-w-xl">
          <SearchTools value={searchQuery} onChange={onSearchChange} />
        </div>
      </div>

      <div className="flex items-center gap-2.5">
        <div
          className="hidden items-center gap-2 rounded-full border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-600 dark:border-slate-700 dark:bg-slate-800/60 dark:text-slate-300 sm:flex"
          title={
            backendStatus === 'online'
              ? 'FastAPI backend is connected and healthy'
              : backendStatus === 'offline'
              ? 'Backend API is unreachable (start FastAPI on port 8000)'
              : 'Checking backend connection...'
          }
        >
          <Activity className="h-3.5 w-3.5 text-slate-400" />
          <span
            className={`h-2 w-2 rounded-full ${
              backendStatus === 'online'
                ? 'bg-emerald-500 shadow-[0_0_8px_rgba(16,185,129,0.7)]'
                : backendStatus === 'offline'
                ? 'bg-rose-500'
                : 'animate-pulse bg-amber-400'
            }`}
          />
          <span>
            {backendStatus === 'online'
              ? 'API Online'
              : backendStatus === 'offline'
              ? 'API Offline'
              : 'Connecting'}
          </span>
        </div>

        <button
          onClick={onToggleTheme}
          className="flex h-10 w-10 items-center justify-center rounded-xl border border-slate-200 bg-white text-slate-600 transition hover:border-brand-300 hover:bg-brand-50 hover:text-brand-700 dark:border-slate-700 dark:bg-slate-800/60 dark:text-slate-300 dark:hover:border-brand-500/50 dark:hover:text-brand-300"
          aria-label={isDark ? 'Switch to light mode' : 'Switch to dark mode'}
          title={isDark ? 'Light mode' : 'Dark mode'}
        >
          {isDark ? <Sun className="h-4.5 w-4.5" /> : <Moon className="h-4.5 w-4.5" />}
        </button>
      </div>
    </header>
  )
}
