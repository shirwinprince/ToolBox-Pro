import { useRef, useState } from 'react'
import { File, Image as ImageIcon, Trash2, UploadCloud, Plus, ArrowUp, ArrowDown } from 'lucide-react'
import { formatBytes } from '../services/api'

export default function FileUploader({
  files = [],
  onFilesChange,
  accept = '*',
  multiple = false,
  maxSizeMB = 50,
  label = 'Drop your file here',
  sublabel = 'or click to browse from your device',
  reorderable = false,
  onError,
}) {
  const inputRef = useRef(null)
  const [dragging, setDragging] = useState(false)

  const validateAndAdd = (incoming) => {
    const list = Array.from(incoming || [])
    if (!list.length) return

    const maxBytes = maxSizeMB * 1024 * 1024
    const acceptedList = accept === '*' ? null : accept.split(',').map((s) => s.trim().toLowerCase())
    const valid = []

    for (const file of list) {
      if (file.size === 0) {
        onError?.(`"${file.name}" is empty.`)
        continue
      }
      if (file.size > maxBytes) {
        onError?.(`"${file.name}" exceeds the ${maxSizeMB} MB limit.`)
        continue
      }
      if (acceptedList) {
        const ext = `.${file.name.split('.').pop()?.toLowerCase()}`
        const mime = (file.type || '').toLowerCase()
        const ok = acceptedList.some((a) => {
          if (a.endsWith('/*')) return mime.startsWith(a.replace('/*', '/'))
          if (a.startsWith('.')) return ext === a
          return mime === a
        })
        if (!ok) {
          onError?.(`"${file.name}" is not a supported file type (${accept}).`)
          continue
        }
      }
      valid.push(file)
    }

    if (!valid.length) return
    if (multiple) {
      onFilesChange([...files, ...valid])
    } else {
      onFilesChange([valid[0]])
    }
  }

  const handleDrop = (e) => {
    e.preventDefault()
    e.stopPropagation()
    setDragging(false)
    validateAndAdd(e.dataTransfer.files)
  }

  const removeFile = (idx) => {
    onFilesChange(files.filter((_, i) => i !== idx))
  }

  const moveFile = (idx, dir) => {
    const target = idx + dir
    if (target < 0 || target >= files.length) return
    const copy = [...files]
    ;[copy[idx], copy[target]] = [copy[target], copy[idx]]
    onFilesChange(copy)
  }

  return (
    <div className="space-y-3">
      <div
        onDragOver={(e) => {
          e.preventDefault()
          setDragging(true)
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={handleDrop}
        onClick={() => inputRef.current?.click()}
        className={`group relative cursor-pointer rounded-2xl border-2 border-dashed p-8 text-center transition-all duration-150 ${
          dragging
            ? 'border-brand-500 bg-brand-50/80 dark:border-brand-400 dark:bg-brand-500/10'
            : 'border-slate-300 bg-slate-50/60 hover:border-brand-400 hover:bg-brand-50/30 dark:border-slate-700 dark:bg-navy-950/40 dark:hover:border-brand-500/60 dark:hover:bg-brand-500/5'
        }`}
      >
        <input
          ref={inputRef}
          type="file"
          accept={accept === '*' ? undefined : accept}
          multiple={multiple}
          className="hidden"
          onChange={(e) => {
            validateAndAdd(e.target.files)
            e.target.value = ''
          }}
        />
        <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-navy-800 to-brand-600 text-white shadow-md transition-transform group-hover:scale-105">
          <UploadCloud className="h-7 w-7" />
        </div>
        <p className="mt-4 text-sm font-semibold text-slate-900 dark:text-white">{label}</p>
        <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">{sublabel}</p>
        <div className="mt-3 flex flex-wrap items-center justify-center gap-2 text-[11px] text-slate-400">
          {accept !== '*' && (
            <span className="rounded-full bg-white px-2.5 py-0.5 font-medium text-slate-600 ring-1 ring-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:ring-slate-700">
              {accept}
            </span>
          )}
          <span>Max {maxSizeMB} MB</span>
        </div>
      </div>

      {files.length > 0 && (
        <div className="space-y-2">
          <div className="flex items-center justify-between text-xs text-slate-500 dark:text-slate-400">
            <span className="font-medium">
              {files.length} {files.length === 1 ? 'file' : 'files'} selected (
              {formatBytes(files.reduce((acc, f) => acc + f.size, 0))})
            </span>
            <div className="flex items-center gap-3">
              {multiple && (
                <button
                  type="button"
                  onClick={() => inputRef.current?.click()}
                  className="inline-flex items-center gap-1 font-semibold text-brand-600 hover:text-brand-700 dark:text-brand-400"
                >
                  <Plus className="h-3.5 w-3.5" /> Add more
                </button>
              )}
              <button
                type="button"
                onClick={() => onFilesChange([])}
                className="font-medium text-rose-600 hover:underline dark:text-rose-400"
              >
                Clear all
              </button>
            </div>
          </div>

          <ul className="divide-y divide-slate-100 rounded-xl border border-slate-200 bg-white dark:divide-slate-800 dark:border-slate-700/80 dark:bg-navy-950/60">
            {files.map((file, idx) => {
              const isImg = file.type?.startsWith('image/')
              return (
                <li
                  key={`${file.name}_${file.size}_${idx}`}
                  className="flex items-center gap-3 px-3.5 py-2.5"
                >
                  <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-slate-100 text-navy-700 dark:bg-slate-800 dark:text-brand-300">
                    {isImg ? <ImageIcon className="h-4.5 w-4.5" /> : <File className="h-4.5 w-4.5" />}
                  </div>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium text-slate-800 dark:text-slate-100">
                      {file.name}
                    </p>
                    <p className="text-xs text-slate-400">{formatBytes(file.size)}</p>
                  </div>
                  <div className="flex items-center gap-1">
                    {reorderable && files.length > 1 && (
                      <>
                        <button
                          type="button"
                          onClick={() => moveFile(idx, -1)}
                          disabled={idx === 0}
                          className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700 disabled:opacity-30 dark:hover:bg-slate-800"
                          title="Move up"
                        >
                          <ArrowUp className="h-3.5 w-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => moveFile(idx, 1)}
                          disabled={idx === files.length - 1}
                          className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700 disabled:opacity-30 dark:hover:bg-slate-800"
                          title="Move down"
                        >
                          <ArrowDown className="h-3.5 w-3.5" />
                        </button>
                      </>
                    )}
                    <button
                      type="button"
                      onClick={() => removeFile(idx)}
                      className="rounded-lg p-1.5 text-slate-400 transition hover:bg-rose-50 hover:text-rose-600 dark:hover:bg-rose-500/10"
                      aria-label={`Remove ${file.name}`}
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </li>
              )
            })}
          </ul>
        </div>
      )}
    </div>
  )
}
