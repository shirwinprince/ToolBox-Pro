import { useState } from 'react'
import { FileText, RotateCcw } from 'lucide-react'
import GenericFileTool from './GenericFileTool'
import ToolPageHeader from '../components/ToolPageHeader'
import FileUploader from '../components/FileUploader'
import FilePreview from '../components/FilePreview'
import ProcessingLoader from '../components/ProcessingLoader'
import DownloadButton from '../components/DownloadButton'
import { postForFile } from '../services/api'
import { useToast } from '../context/ToastContext'

export function WordToPdfTool({ tool }) {
  return (
    <GenericFileTool
      tool={tool}
      endpoint="/documents/word-to-pdf"
      accept=".docx,.doc"
      actionLabel="Convert to PDF"
      processingMessage="Converting Word document to PDF (LibreOffice / python-docx engine)..."
    />
  )
}

export function ExcelToPdfTool({ tool }) {
  return (
    <GenericFileTool
      tool={tool}
      endpoint="/documents/excel-to-pdf"
      accept=".xlsx,.xls,.csv"
      actionLabel="Convert to PDF"
      processingMessage="Rendering spreadsheet sheets to landscape PDF..."
    />
  )
}

export function PptToPdfTool({ tool }) {
  return (
    <GenericFileTool
      tool={tool}
      endpoint="/documents/ppt-to-pdf"
      accept=".pptx,.ppt"
      actionLabel="Convert to PDF"
      processingMessage="Converting presentation slides to PDF..."
    />
  )
}

export function TxtToPdfTool({ tool }) {
  const toast = useToast()
  const [files, setFiles] = useState([])
  const [text, setText] = useState('')
  const [title, setTitle] = useState('')
  const [fontSize, setFontSize] = useState(11)
  const [pageSize, setPageSize] = useState('a4')
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState(null)

  const handleConvert = async () => {
    if (!files.length && !text.trim()) {
      toast.error('Upload a text file or type some text first.')
      return
    }
    const fd = new FormData()
    if (files.length) fd.append('file', files[0])
    else fd.append('text', text)
    fd.append('title', title)
    fd.append('font_size', String(fontSize))
    fd.append('page_size', pageSize)

    setLoading(true)
    try {
      const res = await postForFile('/documents/txt-to-pdf', fd)
      setResult(res)
      toast.success('PDF generated successfully!')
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
          onFilesChange={setFiles}
          accept=".txt,.md,.log,.csv,.json"
          label="Upload a .txt / .md file (optional)"
          sublabel="Or paste your text directly below"
          onError={(m) => toast.error(m)}
        />

        {!files.length && (
          <div>
            <label className="label-text">Text Content</label>
            <textarea
              rows={8}
              value={text}
              onChange={(e) => setText(e.target.value)}
              placeholder="Paste or type your text here..."
              className="input-field font-mono text-xs"
            />
          </div>
        )}

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <div>
            <label className="label-text">Document Title (optional)</label>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="My Notes"
              className="input-field"
            />
          </div>
          <div>
            <label className="label-text">Font Size (pt)</label>
            <input
              type="number"
              min={8}
              max={20}
              value={fontSize}
              onChange={(e) => setFontSize(Number(e.target.value) || 11)}
              className="input-field"
            />
          </div>
          <div>
            <label className="label-text">Page Size</label>
            <select
              value={pageSize}
              onChange={(e) => setPageSize(e.target.value)}
              className="input-field"
            >
              <option value="a4">A4</option>
              <option value="letter">US Letter</option>
            </select>
          </div>
        </div>

        <div className="flex items-center justify-between gap-3">
          <button
            type="button"
            onClick={() => {
              setFiles([])
              setText('')
              setTitle('')
              setResult(null)
            }}
            className="btn-secondary"
          >
            <RotateCcw className="h-4 w-4" /> Reset
          </button>
          <button type="button" onClick={handleConvert} disabled={loading} className="btn-primary">
            <FileText className="h-4 w-4" /> Convert to PDF
          </button>
        </div>
      </div>

      {loading && <ProcessingLoader message="Generating formatted PDF..." />}

      {result && !loading && (
        <div className="card-surface space-y-5 p-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-base font-bold text-slate-900 dark:text-white">Generated PDF</h2>
            <DownloadButton url={result.url} filename={result.filename} label="Download PDF" />
          </div>
          <FilePreview
            url={result.url}
            filename={result.filename}
            contentType={result.contentType}
            size={result.size}
          />
        </div>
      )}
    </div>
  )
}
