import { useState } from 'react'
import {
  Barcode,
  Binary,
  Braces,
  Check,
  Code2,
  Copy,
  Download,
  FileArchive,
  HardDrive,
  QrCode,
  Sparkles,
} from 'lucide-react'
import GenericFileTool from './GenericFileTool'
import ToolPageHeader from '../components/ToolPageHeader'
import FileUploader from '../components/FileUploader'
import FilePreview from '../components/FilePreview'
import ProcessingLoader from '../components/ProcessingLoader'
import DownloadButton from '../components/DownloadButton'
import { formatBytes, postForFile, postForJson } from '../services/api'
import { useToast } from '../context/ToastContext'

function CopyButton({ text, label = 'Copy' }) {
  const [copied, setCopied] = useState(false)
  const copy = async () => {
    await navigator.clipboard.writeText(text)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }
  return (
    <button type="button" onClick={copy} className="btn-secondary py-1.5 text-xs">
      {copied ? <Check className="h-3.5 w-3.5 text-emerald-500" /> : <Copy className="h-3.5 w-3.5" />}
      {copied ? 'Copied' : label}
    </button>
  )
}

export function ZipCreatorTool({ tool }) {
  return (
    <GenericFileTool
      tool={tool}
      endpoint="/files/zip-create"
      accept="*"
      multiple
      actionLabel="Create ZIP Archive"
      processingMessage="Compressing files into a ZIP archive..."
      defaultOptions={{ archive_name: 'archive.zip', compression_level: 6 }}
      renderOptions={(opts, setOpts) => (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label className="label-text">Archive Filename</label>
            <input
              type="text"
              value={opts.archive_name}
              onChange={(e) => setOpts({ ...opts, archive_name: e.target.value })}
              placeholder="archive.zip"
              className="input-field"
            />
          </div>
          <div>
            <label className="label-text">Compression Level: {opts.compression_level} / 9</label>
            <input
              type="range"
              min={0}
              max={9}
              value={opts.compression_level}
              onChange={(e) => setOpts({ ...opts, compression_level: Number(e.target.value) })}
              className="mt-2 h-2 w-full cursor-pointer appearance-none rounded-lg bg-slate-200 accent-brand-600 dark:bg-slate-700"
            />
          </div>
        </div>
      )}
    />
  )
}

export function ZipExtractorTool({ tool }) {
  const toast = useToast()
  const [files, setFiles] = useState([])
  const [loading, setLoading] = useState(false)
  const [extracting, setExtracting] = useState('')
  const [info, setInfo] = useState(null)

  const handleInspect = async () => {
    if (!files.length) return toast.error('Upload a ZIP file first.')
    const fd = new FormData()
    fd.append('file', files[0])
    setLoading(true)
    try {
      const data = await postForJson('/files/zip-inspect', fd, { isForm: true })
      setInfo(data)
      toast.success(`Found ${data.entry_count} files inside the archive.`)
    } catch (err) {
      toast.error(err.message)
    } finally {
      setLoading(false)
    }
  }

  const handleExtractEntry = async (entryName) => {
    if (!files.length) return
    setExtracting(entryName)
    const fd = new FormData()
    fd.append('file', files[0])
    fd.append('entry_name', entryName)
    try {
      const res = await postForFile('/files/zip-extract-entry', fd)
      const a = document.createElement('a')
      a.href = res.url
      a.download = res.filename
      document.body.appendChild(a)
      a.click()
      a.remove()
      setTimeout(() => URL.revokeObjectURL(res.url), 1000)
      toast.success(`Extracted "${res.filename}"`)
    } catch (err) {
      toast.error(err.message)
    } finally {
      setExtracting('')
    }
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <ToolPageHeader tool={tool} />
      <div className="card-surface space-y-5 p-6">
        <FileUploader
          files={files}
          onFilesChange={(next) => {
            setFiles(next)
            setInfo(null)
          }}
          accept=".zip"
          onError={(m) => toast.error(m)}
        />
        <div className="flex justify-end">
          <button
            type="button"
            onClick={handleInspect}
            disabled={!files.length || loading}
            className="btn-primary"
          >
            <FileArchive className="h-4 w-4" /> Inspect & Open ZIP
          </button>
        </div>
      </div>

      {loading && <ProcessingLoader message="Safely scanning archive contents..." />}

      {info && !loading && (
        <div className="card-surface space-y-4 p-6">
          <div className="grid grid-cols-3 gap-3">
            <div className="rounded-xl bg-slate-50 p-3 dark:bg-navy-950/60">
              <div className="text-[11px] text-slate-400">Files</div>
              <div className="text-lg font-bold text-slate-900 dark:text-white">{info.entry_count}</div>
            </div>
            <div className="rounded-xl bg-slate-50 p-3 dark:bg-navy-950/60">
              <div className="text-[11px] text-slate-400">Uncompressed</div>
              <div className="text-lg font-bold text-slate-900 dark:text-white">{formatBytes(info.total_uncompressed)}</div>
            </div>
            <div className="rounded-xl bg-slate-50 p-3 dark:bg-navy-950/60">
              <div className="text-[11px] text-slate-400">Compressed</div>
              <div className="text-lg font-bold text-emerald-600 dark:text-emerald-400">{formatBytes(info.total_compressed)}</div>
            </div>
          </div>

          <div className="overflow-x-auto rounded-xl border border-slate-200 dark:border-slate-700/80">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-[11px] uppercase tracking-wider text-slate-500 dark:bg-navy-950 dark:text-slate-400">
                <tr>
                  <th className="px-4 py-3">File Path</th>
                  <th className="px-4 py-3">Size</th>
                  <th className="px-4 py-3">Modified</th>
                  <th className="px-4 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {info.entries.filter((e) => !e.is_dir).map((entry) => (
                  <tr key={entry.name} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                    <td className="px-4 py-2.5 font-mono text-slate-800 dark:text-slate-200">{entry.name}</td>
                    <td className="whitespace-nowrap px-4 py-2.5 text-slate-500">{formatBytes(entry.size)}</td>
                    <td className="whitespace-nowrap px-4 py-2.5 text-slate-400">{entry.modified}</td>
                    <td className="px-4 py-2.5 text-right">
                      <button
                        type="button"
                        onClick={() => handleExtractEntry(entry.name)}
                        disabled={extracting === entry.name}
                        className="inline-flex items-center gap-1 rounded-lg bg-brand-50 px-3 py-1.5 text-xs font-semibold text-brand-700 transition hover:bg-brand-100 dark:bg-brand-500/20 dark:text-brand-300"
                      >
                        <Download className="h-3.5 w-3.5" />
                        {extracting === entry.name ? 'Extracting...' : 'Extract'}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  )
}

export function FileSizeCheckerTool({ tool }) {
  const toast = useToast()
  const [files, setFiles] = useState([])
  const [loading, setLoading] = useState(false)
  const [report, setReport] = useState(null)

  const handleAnalyze = async () => {
    if (!files.length) return toast.error('Upload a file to inspect.')
    const fd = new FormData()
    fd.append('file', files[0])
    setLoading(true)
    try {
      const data = await postForJson('/files/size-check', fd, { isForm: true })
      setReport(data)
      toast.success('File analysis complete!')
    } catch (err) {
      toast.error(err.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <ToolPageHeader tool={tool} />
      <div className="card-surface space-y-5 p-6">
        <FileUploader
          files={files}
          onFilesChange={(next) => {
            setFiles(next)
            setReport(null)
          }}
          accept="*"
          onError={(m) => toast.error(m)}
        />
        <div className="flex justify-end">
          <button
            type="button"
            onClick={handleAnalyze}
            disabled={!files.length || loading}
            className="btn-primary"
          >
            <HardDrive className="h-4 w-4" /> Analyze File
          </button>
        </div>
      </div>

      {loading && <ProcessingLoader message="Inspecting bytes, MIME signature & checksums..." />}

      {report && !loading && (
        <div className="card-surface space-y-5 p-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-lg font-bold text-slate-900 dark:text-white">{report.filename}</h2>
              <p className="text-xs text-slate-500">{report.format_label} · {report.mime_type}</p>
            </div>
            <span className="rounded-full bg-brand-100 px-3.5 py-1 text-sm font-bold text-brand-700 dark:bg-brand-500/20 dark:text-brand-300">
              {report.human_binary}
            </span>
          </div>

          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            {[
              { label: 'Bytes', value: report.bytes.toLocaleString() },
              { label: 'Bits', value: report.bits.toLocaleString() },
              { label: 'KB (Decimal)', value: `${report.kb_decimal} KB` },
              { label: 'KiB (Binary)', value: `${report.kib_binary} KiB` },
              { label: 'MB (Decimal)', value: `${report.mb_decimal} MB` },
              { label: 'MiB (Binary)', value: `${report.mib_binary} MiB` },
              { label: 'Extension', value: report.extension },
              { label: 'Human (Decimal)', value: report.human_decimal },
            ].map((item) => (
              <div key={item.label} className="rounded-xl border border-slate-200/80 bg-slate-50/60 p-3 dark:border-slate-800 dark:bg-navy-950/50">
                <div className="text-[11px] text-slate-400">{item.label}</div>
                <div className="mt-0.5 text-sm font-bold text-slate-900 dark:text-white">{item.value}</div>
              </div>
            ))}
          </div>

          {report.extra && Object.keys(report.extra).length > 0 && (
            <div className="rounded-xl border border-indigo-100 bg-indigo-50/60 p-4 dark:border-indigo-500/20 dark:bg-indigo-500/10">
              <div className="mb-2 text-xs font-bold uppercase tracking-wider text-navy-800 dark:text-indigo-300">
                File Metadata
              </div>
              <div className="flex flex-wrap gap-4 text-sm">
                {Object.entries(report.extra).map(([k, v]) => (
                  <div key={k}>
                    <span className="text-slate-500">{k.replace(/_/g, ' ')}: </span>
                    <strong className="text-slate-900 dark:text-white">{v}</strong>
                  </div>
                ))}
              </div>
            </div>
          )}

          <div className="space-y-2.5">
            {[
              { label: 'SHA-256 Checksum', value: report.sha256 },
              { label: 'MD5 Checksum', value: report.md5 },
            ].map((h) => (
              <div key={h.label} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 p-3 dark:border-slate-700">
                <div className="min-w-0">
                  <div className="text-[11px] font-semibold uppercase text-slate-400">{h.label}</div>
                  <div className="truncate font-mono text-xs text-slate-700 dark:text-slate-200">{h.value}</div>
                </div>
                <CopyButton text={h.value} />
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}

export function QrCodeTool({ tool }) {
  const toast = useToast()
  const [data, setData] = useState('https://toolbox-pro.local')
  const [fillColor, setFillColor] = useState('#1e2a5e')
  const [backColor, setBackColor] = useState('#ffffff')
  const [boxSize, setBoxSize] = useState(10)
  const [border, setBorder] = useState(4)
  const [errorCorrection, setErrorCorrection] = useState('M')
  const [outputFormat, setOutputFormat] = useState('png')
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState(null)

  const handleGenerate = async () => {
    if (!data.trim()) return toast.error('Enter text or URL for the QR code.')
    setLoading(true)
    try {
      const res = await postForFile(
        '/files/qr-code',
        {
          data,
          fill_color: fillColor,
          back_color: backColor,
          box_size: boxSize,
          border,
          error_correction: errorCorrection,
          output_format: outputFormat,
        },
        { isJson: true }
      )
      setResult(res)
      toast.success('QR Code generated!')
    } catch (err) {
      toast.error(err.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <ToolPageHeader tool={tool} />
      <div className="card-surface space-y-5 p-6">
        <div>
          <label className="label-text">URL, Text, or Payload</label>
          <textarea
            rows={3}
            value={data}
            onChange={(e) => setData(e.target.value)}
            placeholder="https://example.com or any text"
            className="input-field"
          />
        </div>

        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-5">
          <div>
            <label className="label-text">Foreground</label>
            <input type="color" value={fillColor} onChange={(e) => setFillColor(e.target.value)} className="h-10 w-full cursor-pointer rounded-lg border border-slate-200 p-0.5 dark:border-slate-700" />
          </div>
          <div>
            <label className="label-text">Background</label>
            <input type="color" value={backColor} onChange={(e) => setBackColor(e.target.value)} className="h-10 w-full cursor-pointer rounded-lg border border-slate-200 p-0.5 dark:border-slate-700" />
          </div>
          <div>
            <label className="label-text">Format</label>
            <select value={outputFormat} onChange={(e) => setOutputFormat(e.target.value)} className="input-field">
              <option value="png">PNG</option>
              <option value="svg">SVG (Vector)</option>
            </select>
          </div>
          <div>
            <label className="label-text">Error Correction</label>
            <select value={errorCorrection} onChange={(e) => setErrorCorrection(e.target.value)} className="input-field">
              <option value="L">Low (7%)</option>
              <option value="M">Medium (15%)</option>
              <option value="Q">Quartile (25%)</option>
              <option value="H">High (30%)</option>
            </select>
          </div>
          <div>
            <label className="label-text">Scale ({boxSize}px)</label>
            <input type="range" min={5} max={24} value={boxSize} onChange={(e) => setBoxSize(Number(e.target.value))} className="mt-3 w-full accent-brand-600" />
          </div>
        </div>

        <div className="flex justify-end">
          <button type="button" onClick={handleGenerate} disabled={loading} className="btn-primary">
            <QrCode className="h-4 w-4" /> Generate QR Code
          </button>
        </div>
      </div>

      {result && (
        <div className="card-surface space-y-4 p-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-base font-bold text-slate-900 dark:text-white">Your QR Code</h2>
            <DownloadButton url={result.url} filename={result.filename} label={`Download ${outputFormat.toUpperCase()}`} />
          </div>
          <FilePreview url={result.url} filename={result.filename} contentType={result.contentType} size={result.size} />
        </div>
      )}
    </div>
  )
}

export function BarcodeTool({ tool }) {
  const toast = useToast()
  const [data, setData] = useState('123456789012')
  const [barcodeType, setBarcodeType] = useState('code128')
  const [outputFormat, setOutputFormat] = useState('png')
  const [showText, setShowText] = useState(true)
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState(null)

  const handleGenerate = async () => {
    if (!data.trim()) return toast.error('Enter barcode value.')
    setLoading(true)
    try {
      const res = await postForFile(
        '/files/barcode',
        { data, barcode_type: barcodeType, output_format: outputFormat, show_text: showText },
        { isJson: true }
      )
      setResult(res)
      toast.success('Barcode generated!')
    } catch (err) {
      toast.error(err.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <ToolPageHeader tool={tool} />
      <div className="card-surface space-y-5 p-6">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="sm:col-span-2">
            <label className="label-text">Barcode Value</label>
            <input
              type="text"
              value={data}
              onChange={(e) => setData(e.target.value)}
              placeholder="e.g. TOOLBOX-2025 or 123456789012"
              className="input-field font-mono"
            />
          </div>
          <div>
            <label className="label-text">Symbology</label>
            <select value={barcodeType} onChange={(e) => setBarcodeType(e.target.value)} className="input-field">
              <option value="code128">Code 128</option>
              <option value="code39">Code 39</option>
              <option value="ean13">EAN-13 (12 digits)</option>
              <option value="ean8">EAN-8 (7 digits)</option>
              <option value="upca">UPC-A (11 digits)</option>
            </select>
          </div>
          <div>
            <label className="label-text">Format</label>
            <select value={outputFormat} onChange={(e) => setOutputFormat(e.target.value)} className="input-field">
              <option value="png">PNG</option>
              <option value="svg">SVG</option>
            </select>
          </div>
        </div>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <label className="flex cursor-pointer items-center gap-2 text-sm text-slate-700 dark:text-slate-300">
            <input type="checkbox" checked={showText} onChange={(e) => setShowText(e.target.checked)} className="h-4 w-4 rounded text-brand-600" />
            Display human-readable text below bars
          </label>
          <button type="button" onClick={handleGenerate} disabled={loading} className="btn-primary">
            <Barcode className="h-4 w-4" /> Generate Barcode
          </button>
        </div>
      </div>

      {result && (
        <div className="card-surface space-y-4 p-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-base font-bold text-slate-900 dark:text-white">Generated Barcode</h2>
            <DownloadButton url={result.url} filename={result.filename} label={`Download ${outputFormat.toUpperCase()}`} />
          </div>
          <FilePreview url={result.url} filename={result.filename} contentType={result.contentType} size={result.size} />
        </div>
      )}
    </div>
  )
}

export function JsonFormatterTool({ tool }) {
  const toast = useToast()
  const [input, setInput] = useState('{"platform":"ToolBox Pro","version":1,"features":["images","pdf","documents","files"],"active":true}')
  const [output, setOutput] = useState('')
  const [indent, setIndent] = useState(2)
  const [sortKeys, setSortKeys] = useState(false)
  const [stats, setStats] = useState(null)

  const run = async (minify = false) => {
    try {
      const data = await postForJson('/files/json-format', {
        raw_json: input,
        indent,
        sort_keys: sortKeys,
        minify,
      })
      setOutput(data.formatted)
      setStats(data)
      toast.success(minify ? 'JSON minified & validated!' : 'JSON formatted & validated!')
    } catch (err) {
      setStats(null)
      toast.error(err.message)
    }
  }

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <ToolPageHeader tool={tool} />
      <div className="card-surface space-y-5 p-6">
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <div>
            <label className="label-text">Input JSON</label>
            <textarea
              rows={13}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder='Paste raw JSON here...'
              className="input-field font-mono text-xs"
            />
          </div>
          <div>
            <div className="mb-1.5 flex items-center justify-between">
              <label className="label-text mb-0">Formatted Output</label>
              {output && <CopyButton text={output} />}
            </div>
            <textarea
              rows={13}
              readOnly
              value={output}
              placeholder="Formatted JSON will appear here..."
              className="input-field bg-slate-50 font-mono text-xs dark:bg-navy-950"
            />
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex flex-wrap items-center gap-4">
            <select value={indent} onChange={(e) => setIndent(Number(e.target.value))} className="input-field w-auto py-2 text-xs">
              <option value={2}>2 Spaces</option>
              <option value={4}>4 Spaces</option>
              <option value={8}>8 Spaces</option>
            </select>
            <label className="flex cursor-pointer items-center gap-2 text-xs font-medium text-slate-600 dark:text-slate-300">
              <input type="checkbox" checked={sortKeys} onChange={(e) => setSortKeys(e.target.checked)} className="h-4 w-4 rounded text-brand-600" />
              Sort keys alphabetically
            </label>
          </div>
          <div className="flex gap-2">
            <button type="button" onClick={() => run(true)} className="btn-secondary">
              Minify
            </button>
            <button type="button" onClick={() => run(false)} className="btn-primary">
              <Braces className="h-4 w-4" /> Format & Validate
            </button>
          </div>
        </div>

        {stats && (
          <div className="flex flex-wrap gap-4 rounded-xl bg-emerald-50 px-4 py-3 text-xs font-medium text-emerald-800 dark:bg-emerald-500/10 dark:text-emerald-300">
            <span>✓ Valid JSON</span>
            <span>Root: <strong>{stats.root_type}</strong></span>
            <span>Nodes: <strong>{stats.node_count}</strong></span>
            <span>Size: <strong>{formatBytes(stats.byte_size)}</strong></span>
          </div>
        )}
      </div>
    </div>
  )
}

export function Base64EncoderTool({ tool }) {
  const toast = useToast()
  const [mode, setMode] = useState('text')
  const [text, setText] = useState('')
  const [files, setFiles] = useState([])
  const [urlSafe, setUrlSafe] = useState(false)
  const [includeDataUri, setIncludeDataUri] = useState(true)
  const [output, setOutput] = useState('')
  const [loading, setLoading] = useState(false)

  const handleEncode = async () => {
    setLoading(true)
    try {
      if (mode === 'text') {
        if (!text) return toast.error('Enter text to encode.')
        const data = await postForJson('/files/base64-encode-text', { text, url_safe: urlSafe })
        setOutput(data.encoded)
      } else {
        if (!files.length) return toast.error('Upload a file to encode.')
        const fd = new FormData()
        fd.append('file', files[0])
        fd.append('include_data_uri', String(includeDataUri))
        const data = await postForJson('/files/base64-encode-file', fd, { isForm: true })
        setOutput(data.encoded)
      }
      toast.success('Encoded to Base64!')
    } catch (err) {
      toast.error(err.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <ToolPageHeader tool={tool} />
      <div className="card-surface space-y-5 p-6">
        <div className="flex gap-2">
          {['text', 'file'].map((m) => (
            <button
              key={m}
              type="button"
              onClick={() => {
                setMode(m)
                setOutput('')
              }}
              className={`rounded-xl px-4 py-2 text-xs font-semibold transition ${
                mode === m
                  ? 'bg-navy-800 text-white dark:bg-brand-600'
                  : 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300'
              }`}
            >
              {m === 'text' ? 'Encode Text' : 'Encode File'}
            </button>
          ))}
        </div>

        {mode === 'text' ? (
          <div>
            <label className="label-text">Plain Text</label>
            <textarea rows={6} value={text} onChange={(e) => setText(e.target.value)} placeholder="Type or paste text to encode..." className="input-field font-mono text-xs" />
            <label className="mt-2 inline-flex cursor-pointer items-center gap-2 text-xs text-slate-600 dark:text-slate-300">
              <input type="checkbox" checked={urlSafe} onChange={(e) => setUrlSafe(e.target.checked)} className="h-4 w-4 rounded text-brand-600" />
              URL-safe Base64 alphabet
            </label>
          </div>
        ) : (
          <div className="space-y-3">
            <FileUploader files={files} onFilesChange={setFiles} accept="*" maxSizeMB={15} onError={(m) => toast.error(m)} />
            <label className="inline-flex cursor-pointer items-center gap-2 text-xs text-slate-600 dark:text-slate-300">
              <input type="checkbox" checked={includeDataUri} onChange={(e) => setIncludeDataUri(e.target.checked)} className="h-4 w-4 rounded text-brand-600" />
              Include Data URI prefix (data:mime;base64,...)
            </label>
          </div>
        )}

        <div className="flex justify-end">
          <button type="button" onClick={handleEncode} disabled={loading} className="btn-primary">
            <Binary className="h-4 w-4" /> Encode to Base64
          </button>
        </div>

        {output && (
          <div>
            <div className="mb-1.5 flex items-center justify-between">
              <label className="label-text mb-0">Base64 Output ({output.length.toLocaleString()} chars)</label>
              <CopyButton text={output} />
            </div>
            <textarea rows={7} readOnly value={output} className="input-field bg-slate-50 font-mono text-xs dark:bg-navy-950" />
          </div>
        )}
      </div>
    </div>
  )
}

export function Base64DecoderTool({ tool }) {
  const toast = useToast()
  const [input, setInput] = useState('')
  const [urlSafe, setUrlSafe] = useState(false)
  const [filename, setFilename] = useState('decoded_file')
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)

  const handleDecodeText = async () => {
    if (!input.trim()) return toast.error('Paste Base64 content first.')
    setLoading(true)
    try {
      const data = await postForJson('/files/base64-decode-text', { text: input, url_safe: urlSafe })
      setResult(data)
      toast.success('Decoded successfully!')
    } catch (err) {
      toast.error(err.message)
    } finally {
      setLoading(false)
    }
  }

  const handleDownloadBinary = async () => {
    if (!input.trim()) return toast.error('Paste Base64 content first.')
    setLoading(true)
    try {
      const res = await postForFile(
        '/files/base64-decode-file',
        { data: input, filename },
        { isJson: true }
      )
      const a = document.createElement('a')
      a.href = res.url
      a.download = res.filename
      document.body.appendChild(a)
      a.click()
      a.remove()
      setTimeout(() => URL.revokeObjectURL(res.url), 1000)
      toast.success(`Downloaded ${res.filename}!`)
    } catch (err) {
      toast.error(err.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <ToolPageHeader tool={tool} />
      <div className="card-surface space-y-5 p-6">
        <div>
          <label className="label-text">Base64 Input (supports Data URIs)</label>
          <textarea
            rows={7}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="SGVsbG8gVG9vbEJveCBQcm8h"
            className="input-field font-mono text-xs"
          />
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label className="label-text">Download Filename (for binary output)</label>
            <input type="text" value={filename} onChange={(e) => setFilename(e.target.value)} className="input-field" />
          </div>
          <div className="flex items-end pb-2">
            <label className="flex cursor-pointer items-center gap-2 text-xs text-slate-600 dark:text-slate-300">
              <input type="checkbox" checked={urlSafe} onChange={(e) => setUrlSafe(e.target.checked)} className="h-4 w-4 rounded text-brand-600" />
              URL-safe Base64 decoding
            </label>
          </div>
        </div>

        <div className="flex flex-wrap justify-end gap-2">
          <button type="button" onClick={handleDownloadBinary} disabled={loading} className="btn-secondary">
            <Sparkles className="h-4 w-4" /> Decode & Download File
          </button>
          <button type="button" onClick={handleDecodeText} disabled={loading} className="btn-primary">
            <Code2 className="h-4 w-4" /> Decode to Text
          </button>
        </div>

        {result && (
          <div className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500">
              <span>
                Detected: <strong className="text-slate-800 dark:text-white">{result.detected_label}</strong> ({formatBytes(result.byte_size)})
              </span>
              {result.is_text && <CopyButton text={result.decoded_text} />}
            </div>
            {result.is_text ? (
              <textarea rows={7} readOnly value={result.decoded_text} className="input-field bg-slate-50 font-mono text-xs dark:bg-navy-950" />
            ) : (
              <div className="rounded-xl bg-amber-50 p-4 text-xs text-amber-800 dark:bg-amber-500/10 dark:text-amber-300">
                This Base64 payload contains binary data ({result.detected_mime}). Click <strong>Decode & Download File</strong> above to save it.
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  )
}
