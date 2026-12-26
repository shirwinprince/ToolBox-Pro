import { useEffect, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import Sidebar from './Sidebar'
import Navbar from './Navbar'
import { checkHealth } from '../services/api'

export default function Layout({ children, isDark, onToggleTheme, searchQuery, onSearchChange, selectedCategory, onSelectCategory }) {
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [backendStatus, setBackendStatus] = useState('checking')
  const location = useLocation()
  const navigate = useNavigate()

  useEffect(() => {
    let active = true
    const ping = async () => {
      try {
        await checkHealth()
        if (active) setBackendStatus('online')
      } catch {
        if (active) setBackendStatus('offline')
      }
    }
    ping()
    const timer = setInterval(ping, 30000)
    return () => {
      active = false
      clearInterval(timer)
    }
  }, [])

  useEffect(() => {
    setSidebarOpen(false)
    window.scrollTo({ top: 0, behavior: 'instant' })
  }, [location.pathname])

  const handleSearchChange = (q) => {
    onSearchChange(q)
    if (q.trim() && location.pathname !== '/') {
      navigate('/')
    }
  }

  return (
    <div className="flex min-h-screen bg-[#F8FAFC] text-slate-900 dark:bg-navy-950 dark:text-slate-100">
      <Sidebar
        isOpen={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
        selectedCategory={selectedCategory}
        onSelectCategory={onSelectCategory}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <Navbar
          onMenuClick={() => setSidebarOpen(true)}
          isDark={isDark}
          onToggleTheme={onToggleTheme}
          searchQuery={searchQuery}
          onSearchChange={handleSearchChange}
          backendStatus={backendStatus}
        />

        <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6 lg:px-8">
          {children}
        </main>

        <footer className="border-t border-slate-200/70 px-6 py-4 text-center text-xs text-slate-400 dark:border-slate-800/70">
          <span className="font-semibold text-navy-800 dark:text-brand-400">ToolBox Pro</span> — Real full-stack file, image, PDF, document, text & productivity utilities.
        </footer>
      </div>
    </div>
  )
}
