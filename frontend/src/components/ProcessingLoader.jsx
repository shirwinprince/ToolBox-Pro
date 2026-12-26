import { Loader2 } from 'lucide-react'

export default function ProcessingLoader({
  progress = 0,
  stage = 'processing',
  message = 'Processing your file on the server...',
}) {
  const isUploading = stage === 'uploading' && progress < 100
  return (
    <div className="card-surface flex flex-col items-center justify-center px-6 py-12 text-center">
      <div className="relative flex h-16 w-16 items-center justify-center">
        <div className="absolute inset-0 animate-ping rounded-full bg-brand-500/20" />
        <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-navy-800 to-brand-600 text-white shadow-md">
          <Loader2 className="h-7 w-7 animate-spin" />
        </div>
      </div>

      <h3 className="mt-5 text-base font-bold text-slate-900 dark:text-white">
        {isUploading ? `Uploading... ${progress}%` : 'Working on it...'}
      </h3>
      <p className="mt-1 max-w-sm text-xs text-slate-500 dark:text-slate-400">
        {isUploading ? 'Securely transferring your file to the API.' : message}
      </p>

      <div className="mt-5 h-2 w-full max-w-xs overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
        {isUploading ? (
          <div
            className="h-full rounded-full bg-gradient-to-r from-navy-800 to-brand-600 transition-all duration-200"
            style={{ width: `${Math.max(4, progress)}%` }}
          />
        ) : (
          <div className="h-full w-2/3 animate-pulse rounded-full bg-gradient-to-r from-navy-800 via-brand-600 to-purple-500" />
        )}
      </div>
    </div>
  )
}
