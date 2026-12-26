import { useCallback, useEffect, useState } from 'react'
import { TOOL_MAP } from '../data/tools'

const STORAGE_KEY = 'toolbox_pro_recent_tools'
const MAX_RECENT = 6

export function useRecentTools() {
  const [recentIds, setRecentIds] = useState(() => {
    try {
      const raw = localStorage.getItem(STORAGE_KEY)
      const parsed = raw ? JSON.parse(raw) : []
      return Array.isArray(parsed) ? parsed.filter((id) => TOOL_MAP[id]) : []
    } catch {
      return []
    }
  })

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(recentIds))
    } catch {
      // Ignore storage quota errors
    }
  }, [recentIds])

  const recordToolUse = useCallback((toolId) => {
    if (!TOOL_MAP[toolId]) return
    setRecentIds((prev) => [toolId, ...prev.filter((id) => id !== toolId)].slice(0, MAX_RECENT))
  }, [])

  const clearRecent = useCallback(() => {
    setRecentIds([])
  }, [])

  const recentTools = recentIds.map((id) => TOOL_MAP[id]).filter(Boolean)

  return { recentTools, recentIds, recordToolUse, clearRecent }
}
