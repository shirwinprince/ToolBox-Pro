import { Check, Download } from 'lucide-react'
import { useState } from 'react'

export default function DownloadButton({ url, filename, label = 'Download File', className = '' }) {
  const [downloaded, setDownloaded] = useState(false)

  if (!url) return null

  const handleDownload = () => {
    const a = document.createElement('a')
    a.href = url
    a.download = filename || 'download'
    document.body.appendChild(a)
    a.click()
    a.remove()
    setDownloaded(true)
    setTimeout(() => setDownloaded(false), 2500)
  }

  return (
    <button
      type="button"
      onClick={handleDownload}
      className={`btn-primary ${className}`}
    >
      {downloaded ? <Check className="h-4 w-4" /> : <Download className="h-4 w-4" />}
      {downloaded ? 'Downloaded!' : label}
    </button>
  )
}
