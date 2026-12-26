import GenericFileTool from './GenericFileTool'

export function MergePdfTool({ tool }) {
  return (
    <GenericFileTool
      tool={tool}
      endpoint="/pdf/merge"
      accept=".pdf"
      multiple
      minFiles={2}
      reorderable
      actionLabel="Merge PDFs"
      processingMessage="Combining PDF pages in your specified order..."
    />
  )
}

export function SplitPdfTool({ tool }) {
  return (
    <GenericFileTool
      tool={tool}
      endpoint="/pdf/split"
      accept=".pdf"
      actionLabel="Split PDF"
      processingMessage="Splitting PDF pages..."
      defaultOptions={{ mode: 'all', ranges: '', every_n: 1 }}
      renderOptions={(opts, setOpts) => (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label className="label-text">Split Mode</label>
            <select
              value={opts.mode}
              onChange={(e) => setOpts({ ...opts, mode: e.target.value })}
              className="input-field"
            >
              <option value="all">Extract every page individually (ZIP)</option>
              <option value="every">Split every N pages</option>
              <option value="ranges">Custom page ranges</option>
            </select>
          </div>
          {opts.mode === 'every' && (
            <div>
              <label className="label-text">Pages per file</label>
              <input
                type="number"
                min={1}
                value={opts.every_n}
                onChange={(e) => setOpts({ ...opts, every_n: Number(e.target.value) || 1 })}
                className="input-field"
              />
            </div>
          )}
          {opts.mode === 'ranges' && (
            <div>
              <label className="label-text">Ranges (comma-separated)</label>
              <input
                type="text"
                placeholder="e.g. 1-2, 3-5, 6"
                value={opts.ranges}
                onChange={(e) => setOpts({ ...opts, ranges: e.target.value })}
                className="input-field"
              />
            </div>
          )}
        </div>
      )}
      validateOptions={(opts) => {
        if (opts.mode === 'ranges' && !opts.ranges.trim()) {
          return 'Please enter at least one page range (e.g. 1-2, 3-4).'
        }
        return null
      }}
    />
  )
}

export function CompressPdfTool({ tool }) {
  return (
    <GenericFileTool
      tool={tool}
      endpoint="/pdf/compress"
      accept=".pdf"
      actionLabel="Compress PDF"
      processingMessage="Cleaning streams and optimizing embedded images..."
      defaultOptions={{ level: 'medium' }}
      renderOptions={(opts, setOpts) => (
        <div className="space-y-2">
          <label className="label-text">Compression Level</label>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            {[
              { id: 'low', title: 'Low (Lossless)', desc: 'Deflate & garbage cleanup only.' },
              { id: 'medium', title: 'Medium (Recommended)', desc: 'Balanced quality & size reduction.' },
              { id: 'high', title: 'High (Smallest)', desc: 'Strong image downsampling.' },
            ].map((lvl) => (
              <button
                key={lvl.id}
                type="button"
                onClick={() => setOpts({ ...opts, level: lvl.id })}
                className={`rounded-xl border p-3.5 text-left transition ${
                  opts.level === lvl.id
                    ? 'border-brand-500 bg-brand-50 ring-1 ring-brand-500 dark:bg-brand-500/15'
                    : 'border-slate-200 bg-white hover:border-brand-300 dark:border-slate-700 dark:bg-slate-800/50'
                }`}
              >
                <div className="text-sm font-bold text-slate-900 dark:text-white">{lvl.title}</div>
                <div className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">{lvl.desc}</div>
              </button>
            ))}
          </div>
        </div>
      )}
    />
  )
}

export function RotatePdfTool({ tool }) {
  return (
    <GenericFileTool
      tool={tool}
      endpoint="/pdf/rotate"
      accept=".pdf"
      actionLabel="Rotate PDF"
      defaultOptions={{ angle: 90, pages: '' }}
      renderOptions={(opts, setOpts) => (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label className="label-text">Rotation Angle (Clockwise)</label>
            <div className="flex gap-2">
              {[90, 180, 270].map((a) => (
                <button
                  key={a}
                  type="button"
                  onClick={() => setOpts({ ...opts, angle: a })}
                  className={`flex-1 rounded-xl py-2 text-sm font-semibold transition ${
                    opts.angle === a
                      ? 'bg-brand-600 text-white'
                      : 'bg-white text-slate-600 ring-1 ring-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:ring-slate-700'
                  }`}
                >
                  {a}°
                </button>
              ))}
            </div>
          </div>
          <div>
            <label className="label-text">Pages (leave blank for all)</label>
            <input
              type="text"
              placeholder="e.g. 1, 3-5"
              value={opts.pages}
              onChange={(e) => setOpts({ ...opts, pages: e.target.value })}
              className="input-field"
            />
          </div>
        </div>
      )}
    />
  )
}

export function PdfToImagesTool({ tool, defaultFormat = 'png', endpoint = '/pdf/to-images' }) {
  return (
    <GenericFileTool
      tool={tool}
      endpoint={endpoint}
      accept=".pdf"
      actionLabel={defaultFormat === 'jpeg' ? 'Convert to JPG' : 'Convert to Images'}
      processingMessage="Rendering PDF pages at selected DPI..."
      defaultOptions={
        endpoint === '/documents/pdf-to-jpg'
          ? { dpi: 150, pages: '' }
          : { image_format: defaultFormat, dpi: 150, pages: '' }
      }
      renderOptions={(opts, setOpts) => (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          {endpoint !== '/documents/pdf-to-jpg' && (
            <div>
              <label className="label-text">Image Format</label>
              <select
                value={opts.image_format}
                onChange={(e) => setOpts({ ...opts, image_format: e.target.value })}
                className="input-field"
              >
                <option value="png">PNG (Crisp text)</option>
                <option value="jpeg">JPG (Smaller size)</option>
              </select>
            </div>
          )}
          <div>
            <label className="label-text">Resolution (DPI)</label>
            <select
              value={opts.dpi}
              onChange={(e) => setOpts({ ...opts, dpi: Number(e.target.value) })}
              className="input-field"
            >
              <option value={96}>96 DPI (Web)</option>
              <option value={150}>150 DPI (Standard)</option>
              <option value={200}>200 DPI (High)</option>
              <option value={300}>300 DPI (Print)</option>
            </select>
          </div>
          <div>
            <label className="label-text">Pages (optional)</label>
            <input
              type="text"
              placeholder="All pages"
              value={opts.pages}
              onChange={(e) => setOpts({ ...opts, pages: e.target.value })}
              className="input-field"
            />
          </div>
        </div>
      )}
    />
  )
}

export function ExtractPdfPagesTool({ tool }) {
  return (
    <GenericFileTool
      tool={tool}
      endpoint="/pdf/extract-pages"
      accept=".pdf"
      actionLabel="Extract Pages"
      defaultOptions={{ pages: '' }}
      renderOptions={(opts, setOpts) => (
        <div>
          <label className="label-text">Pages to Extract</label>
          <input
            type="text"
            placeholder="e.g. 1, 3-5, 8"
            value={opts.pages}
            onChange={(e) => setOpts({ ...opts, pages: e.target.value })}
            className="input-field max-w-md"
          />
          <p className="mt-1 text-xs text-slate-400">
            Separate individual pages and ranges with commas.
          </p>
        </div>
      )}
      validateOptions={(opts) => (!opts.pages.trim() ? 'Specify which pages to extract (e.g. 1,3-5).' : null)}
    />
  )
}

export function PdfToWordTool({ tool, endpoint = '/pdf/to-word' }) {
  return (
    <GenericFileTool
      tool={tool}
      endpoint={endpoint}
      accept=".pdf"
      actionLabel="Convert to Word"
      processingMessage="Converting PDF layout to editable DOCX using pdf2docx..."
    />
  )
}

export function PdfToExcelTool({ tool, endpoint = '/pdf/to-excel' }) {
  return (
    <GenericFileTool
      tool={tool}
      endpoint={endpoint}
      accept=".pdf"
      actionLabel="Convert to Excel"
      processingMessage="Detecting tables and building XLSX workbook..."
    />
  )
}
