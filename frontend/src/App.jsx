import { useState } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import Layout from './components/Layout'
import Dashboard from './pages/Dashboard'
import ToolPage from './pages/ToolPage'
import { ToastProvider } from './context/ToastContext'
import { useTheme } from './hooks/useTheme'
import { useRecentTools } from './hooks/useRecentTools'

export default function App() {
  const { isDark, toggleTheme } = useTheme()
  const { recentTools, recordToolUse, clearRecent } = useRecentTools()
  const [searchQuery, setSearchQuery] = useState('')
  const [selectedCategory, setSelectedCategory] = useState('all')

  return (
    <ToastProvider>
      <BrowserRouter>
        <Layout
          isDark={isDark}
          onToggleTheme={toggleTheme}
          searchQuery={searchQuery}
          onSearchChange={setSearchQuery}
          selectedCategory={selectedCategory}
          onSelectCategory={setSelectedCategory}
        >
          <Routes>
            <Route
              path="/"
              element={
                <Dashboard
                  searchQuery={searchQuery}
                  onSearchChange={setSearchQuery}
                  selectedCategory={selectedCategory}
                  onSelectCategory={setSelectedCategory}
                  recentTools={recentTools}
                  onClearRecent={clearRecent}
                />
              }
            />
            <Route
              path="/tools/:toolId"
              element={<ToolPage onRecordUse={recordToolUse} />}
            />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Layout>
      </BrowserRouter>
    </ToastProvider>
  )
}
