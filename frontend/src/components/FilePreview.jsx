import { FileArchive, FileSpreadsheet, FileText, FileType2, Image as ImageIcon } from 'lucide-react'
import { formatBytes } from '../services/api'

export default function FilePreview({ url, filename, contentType, size, checker = false, stats = [] }) {
  if (!url) return null

  const isImage = contentType?.startsWith('image/') || /\.(png|jpe?g|webp|gif|svg|bmp)$/i.test(filename || '')
  const isPdf = contentType === 'application/pdf' || /\.pdf$/i.test(filename || '')
  const isZip = contentType === 'application/zip' || /\.zip$/i.test(filename || '')
  const isExcel = /\.(xlsx|xls|csv)$/i.test(filename || '')
  const isWord = /\.(docx|doc)$/i.test(filename || '')

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-slate-50 px-4 py-2.5 dark:border-slate-700/80 dark:bg-navy-950/60">
        <div className="flex min-w-0 items-center gap-2.5">
          {isImage ? (
            <ImageIcon className="h-4 w-4 shrink-0 text-brand-600" />
          ) : isZip ? (
            <FileArchive className="h-4 w-4 shrink-0 text-amber-600" />
          ) : isExcel ? (
            <FileSpreadsheet className="h-4 w-4 shrink-0 text-emerald-600" />
          ) : isWord ? (
            <FileType2 className="h-4 w-4 shrink-0 text-blue-600" />
          ) : (
            <FileText className="h-4 w-4 shrink-0 text-navy-700 dark:text-brand-400" />
          )}
          <span className="truncate text-sm font-semibold text-slate-800 dark:text-slate-100">
            {filename}
          </span>
        </div>
        {size > 0 && (
          <span className="rounded-full bg-white px-2.5 py-0.5 text-xs font-semibold text-slate-600 ring-1 ring-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:ring-slate-700">
            {formatBytes(size)}
          </span>
        )}
      </div>

      {stats.length > 0 && (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
          {stats.map((s) => (
            <div
              key={s.label}
              className="rounded-xl border border-slate-200/80 bg-white p-3 dark:border-slate-800 dark:bg-navy-950/50"
            >
              <div className="text-[11px] font-medium text-slate-400">{s.label}</div>
              <div className={`mt-0.5 text-sm font-bold ${s.accent || 'text-slate-900 dark:text-white'}`}>
                {s.value}
              </div>
            </div>
          ))}
        </div>
      )}

      {isImage && (
        <div
          className={`flex max-h-[460px] items-center justify-center overflow-hidden rounded-2xl border border-slate-200 p-4 dark:border-slate-700 ${
            checker ? 'checker-bg' : 'bg-slate-100/70 dark:bg-navy-950/70'
          }`}
        >
          <img
            src={url}
            alt={filename || 'Processed preview'}
            className="max-h-[420px] max-w-full rounded-lg object-contain shadow-sm"
          />
        </div>
      )}

      {isPdf && (
        <div className="overflow-hidden rounded-2xl border border-slate-200 bg-slate-100 dark:border-slate-700 dark:bg-navy-950">
          <iframe
            src={url}
            title={filename || 'PDF Preview'}
            className="h-[480px] w-full"
          />
        </div>
      )}

      {!isImage && !isPdf && (
        <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-slate-300 bg-slate-50/70 px-6 py-10 text-center dark:border-slate-700 dark:bg-navy-950/40">
          <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-brand-100 text-brand-700 dark:bg-brand-500/20 dark:text-brand-300">
            {isZip ? (
              <FileArchive className="h-7 w-7" />
            ) : isExcel ? (
              <FileSpreadsheet className="h-7 w-7" />
            ) : (
              <FileText className="h-7 w-7" />
            )}
          </div>
          <p className="mt-3 text-sm font-semibold text-slate-800 dark:text-slate-100">
            Ready to download
          </p>
          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
            {filename} ({formatBytes(size)}) has been generated successfully.
          </p>
        </div>
      )}
    </div>
  )
}
