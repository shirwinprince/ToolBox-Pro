import { useEffect, useState } from 'react'
import { RotateCcw, Sparkles } from 'lucide-react'
import ToolPageHeader from '../components/ToolPageHeader'
import FileUploader from '../components/FileUploader'
import FilePreview from '../components/FilePreview'
import ProcessingLoader from '../components/ProcessingLoader'
import DownloadButton from '../components/DownloadButton'
import { postForFile, formatBytes } from '../services/api'
import { useToast } from '../context/ToastContext'

export default function GenericFileTool({
  tool,
  endpoint,
  accept,
  multiple = false,
  minFiles = 1,
  reorderable = false,
  fileFieldName,
  actionLabel = 'Process File',
  processingMessage = 'Processing your file on the server...',
  checkerPreview = false,
  renderOptions,
  defaultOptions = {},
  buildStats,
  validateOptions,
}) {
  const toast = useToast()
  const [files, setFiles] = useState([])
  const [options, setOptions] = useState(defaultOptions)
  const [loading, setLoading] = useState(false)
  const [progress, setProgress] = useState(0)
  const [stage, setStage] = useState('uploading')
  const [result, setResult] = useState(null)

  useEffect(() => {
    setFiles([])
    setOptions(defaultOptions)
    setResult((prev) => {
      if (prev?.url) URL.revokeObjectURL(prev.url)
      return null
    })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tool.id])

  useEffect(() => {
    return () => {
      if (result?.url) URL.revokeObjectURL(result.url)
    }
  }, [result])

  const handleProcess = async () => {
    if (files.length < minFiles) {
      toast.error(
        minFiles > 1
          ? `Please select at least ${minFiles} files.`
          : 'Please upload a file first.'
      )
      return
    }
    if (validateOptions) {
      const err = validateOptions(options)
      if (err) {
        toast.error(err)
        return
      }
    }

    const fd = new FormData()
    const field = fileFieldName || (multiple ? 'files' : 'file')
    if (multiple) {
      files.forEach((f) => fd.append(field, f))
    } else {
      fd.append(field, files[0])
    }
    Object.entries(options).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== '') {
        fd.append(k, String(v))
      }
    })

    if (result?.url) URL.revokeObjectURL(result.url)
    setResult(null)
    setLoading(true)
    setProgress(0)
    setStage('uploading')

    try {
      const res = await postForFile(endpoint, fd, {
        onUploadProgress: (pct) => setProgress(pct),
        onProcessingStart: () => setStage('processing'),
      })
      setResult(res)
      toast.success(`${tool.name} completed successfully!`)
    } catch (err) {
      toast.error(err.message)
    } finally {
      setLoading(false)
    }
  }

  const handleReset = () => {
    if (result?.url) URL.revokeObjectURL(result.url)
    setResult(null)
    setFiles([])
    setOptions(defaultOptions)
  }

  const defaultStats = result
    ? (() => {
        const stats = []
        const h = result.headers || {}
        if (h['x-original-size']) stats.push({ label: 'Original Size', value: formatBytes(Number(h['x-original-size'])) })
        if (h['x-output-size']) stats.push({ label: 'Output Size', value: formatBytes(Number(h['x-output-size'])) })
        if (h['x-saved-percent'] !== undefined) {
          const pct = Number(h['x-saved-percent'])
          stats.push({
            label: pct >= 0 ? 'Size Saved' : 'Size Change',
            value: `${pct >= 0 ? '-' : '+'}${Math.abs(pct)}%`,
            accent: pct >= 0 ? 'text-emerald-600 dark:text-emerald-400' : 'text-amber-600',
          })
        }
        if (h['x-image-width'] && h['x-image-height']) {
          stats.push({ label: 'Dimensions', value: `${h['x-image-width']} × ${h['x-image-height']} px` })
        }
        if (h['x-page-count']) stats.push({ label: 'Pages', value: h['x-page-count'] })
        if (h['x-total-pages']) stats.push({ label: 'Total Pages', value: h['x-total-pages'] })
        if (h['x-parts-count']) stats.push({ label: 'Split Parts', value: h['x-parts-count'] })
        if (h['x-extracted-pages']) stats.push({ label: 'Extracted', value: `${h['x-extracted-pages']} pages` })
        if (h['x-rotated-pages']) stats.push({ label: 'Rotated', value: `${h['x-rotated-pages']} pages` })
        if (h['x-merged-files']) stats.push({ label: 'Merged Files', value: h['x-merged-files'] })
        if (h['x-tables-found'] !== undefined) stats.push({ label: 'Tables Found', value: h['x-tables-found'] })
        if (h['x-model-used']) stats.push({ label: 'AI Model', value: h['x-model-used'] })
        if (h['x-conversion-engine']) stats.push({ label: 'Engine', value: h['x-conversion-engine'] })
        if (h['x-file-count']) stats.push({ label: 'Files Archived', value: h['x-file-count'] })
        return buildStats ? buildStats(result, stats) : stats
      })()
    : []

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <ToolPageHeader tool={tool} />

      <div className="card-surface space-y-6 p-6">
        <FileUploader
          files={files}
          onFilesChange={(next) => {
            setFiles(next)
            if (result?.url) {
              URL.revokeObjectURL(result.url)
              setResult(null)
            }
          }}
          accept={accept}
          multiple={multiple}
          reorderable={reorderable}
          onError={(msg) => toast.error(msg)}
          label={multiple ? 'Drop your files here' : 'Drop your file here'}
        />

        {renderOptions && (
          <div className="rounded-2xl border border-slate-200/80 bg-slate-50/60 p-4 dark:border-slate-800 dark:bg-navy-950/40">
            {renderOptions(options, setOptions, files)}
          </div>
        )}

        <div className="flex flex-wrap items-center justify-between gap-3">
          <button
            type="button"
            onClick={handleReset}
            className="btn-secondary"
            disabled={loading || (files.length === 0 && !result)}
          >
            <RotateCcw className="h-4 w-4" />
            Reset
          </button>
          <button
            type="button"
            onClick={handleProcess}
            disabled={loading || files.length < minFiles}
            className="btn-primary min-w-[180px]"
          >
            <Sparkles className="h-4 w-4" />
            {actionLabel}
          </button>
        </div>
      </div>

      {loading && (
        <ProcessingLoader progress={progress} stage={stage} message={processingMessage} />
      )}

      {result && !loading && (
        <div className="card-surface space-y-5 p-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-base font-bold text-slate-900 dark:text-white">Result Preview</h2>
            <DownloadButton url={result.url} filename={result.filename} label="Download Output" />
          </div>
          <FilePreview
            url={result.url}
            filename={result.filename}
            contentType={result.contentType}
            size={result.size}
            checker={checkerPreview}
            stats={defaultStats}
          />
        </div>
      )}
    </div>
  )
}
