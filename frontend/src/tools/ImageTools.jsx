import GenericFileTool from './GenericFileTool'
import ImageCropperTool from './ImageCropperTool'
import BackgroundRemoverTool from './BackgroundRemoverTool'

const IMG_ACCEPT = '.jpg,.jpeg,.png,.webp,.bmp,.tiff,.gif'

export { BackgroundRemoverTool }

export function ImageCompressorTool({ tool }) {
  return (
    <GenericFileTool
      tool={tool}
      endpoint="/images/compress"
      accept={IMG_ACCEPT}
      actionLabel="Compress Image"
      processingMessage="Optimizing and compressing image..."
      defaultOptions={{ quality: 72, output_format: '', max_width: '', max_height: '' }}
      renderOptions={(opts, setOpts) => (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="sm:col-span-2">
            <label className="label-text">Quality: {opts.quality}%</label>
            <input
              type="range"
              min={10}
              max={95}
              value={opts.quality}
              onChange={(e) => setOpts({ ...opts, quality: Number(e.target.value) })}
              className="mt-2 h-2 w-full cursor-pointer appearance-none rounded-lg bg-slate-200 accent-brand-600 dark:bg-slate-700"
            />
            <div className="mt-1 flex justify-between text-[10px] text-slate-400">
              <span>Smaller file</span>
              <span>Higher quality</span>
            </div>
          </div>
          <div>
            <label className="label-text">Output Format</label>
            <select
              value={opts.output_format}
              onChange={(e) => setOpts({ ...opts, output_format: e.target.value })}
              className="input-field"
            >
              <option value="">Keep original</option>
              <option value="jpeg">JPG</option>
              <option value="webp">WEBP (Smallest)</option>
              <option value="png">PNG</option>
            </select>
          </div>
          <div>
            <label className="label-text">Max Width (optional)</label>
            <input
              type="number"
              min={16}
              max={10000}
              placeholder="e.g. 1920"
              value={opts.max_width}
              onChange={(e) => setOpts({ ...opts, max_width: e.target.value })}
              className="input-field"
            />
          </div>
        </div>
      )}
    />
  )
}

export function ImageConverterTool({ tool }) {
  return (
    <GenericFileTool
      tool={tool}
      endpoint="/images/convert"
      accept={IMG_ACCEPT}
      actionLabel="Convert Image"
      defaultOptions={{ target_format: 'webp', quality: 90, bg_color: '#ffffff' }}
      renderOptions={(opts, setOpts) => (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <div>
            <label className="label-text">Target Format</label>
            <select
              value={opts.target_format}
              onChange={(e) => setOpts({ ...opts, target_format: e.target.value })}
              className="input-field"
            >
              <option value="jpg">JPG (JPEG)</option>
              <option value="png">PNG (Lossless)</option>
              <option value="webp">WEBP (Modern)</option>
            </select>
          </div>
          <div>
            <label className="label-text">Quality: {opts.quality}%</label>
            <input
              type="range"
              min={10}
              max={100}
              value={opts.quality}
              onChange={(e) => setOpts({ ...opts, quality: Number(e.target.value) })}
              className="mt-2 h-2 w-full cursor-pointer appearance-none rounded-lg bg-slate-200 accent-brand-600 dark:bg-slate-700"
            />
          </div>
          <div>
            <label className="label-text">Alpha Background (JPG)</label>
            <div className="flex items-center gap-2">
              <input
                type="color"
                value={opts.bg_color}
                onChange={(e) => setOpts({ ...opts, bg_color: e.target.value })}
                className="h-10 w-12 cursor-pointer rounded-lg border border-slate-200 p-0.5 dark:border-slate-700"
              />
              <span className="font-mono text-xs text-slate-500">{opts.bg_color}</span>
            </div>
          </div>
        </div>
      )}
    />
  )
}

export function ImageResizerTool({ tool }) {
  return (
    <GenericFileTool
      tool={tool}
      endpoint="/images/resize"
      accept={IMG_ACCEPT}
      actionLabel="Resize Image"
      defaultOptions={{ mode: 'pixels', width: 800, height: '', percentage: 50, maintain_aspect: true }}
      renderOptions={(opts, setOpts) => (
        <div className="space-y-4">
          <div className="flex gap-2">
            {['pixels', 'percent'].map((m) => (
              <button
                key={m}
                type="button"
                onClick={() => setOpts({ ...opts, mode: m })}
                className={`rounded-lg px-3.5 py-1.5 text-xs font-semibold transition ${
                  opts.mode === m
                    ? 'bg-navy-800 text-white dark:bg-brand-600'
                    : 'bg-white text-slate-600 ring-1 ring-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:ring-slate-700'
                }`}
              >
                {m === 'pixels' ? 'By Dimensions (px)' : 'By Percentage (%)'}
              </button>
            ))}
          </div>
          {opts.mode === 'pixels' ? (
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              <div>
                <label className="label-text">Width (px)</label>
                <input
                  type="number"
                  min={1}
                  max={16000}
                  value={opts.width}
                  onChange={(e) => setOpts({ ...opts, width: e.target.value })}
                  className="input-field"
                  placeholder="Auto"
                />
              </div>
              <div>
                <label className="label-text">Height (px)</label>
                <input
                  type="number"
                  min={1}
                  max={16000}
                  value={opts.height}
                  onChange={(e) => setOpts({ ...opts, height: e.target.value })}
                  className="input-field"
                  placeholder="Auto"
                />
              </div>
              <div className="flex items-end pb-2">
                <label className="flex cursor-pointer items-center gap-2 text-sm text-slate-700 dark:text-slate-300">
                  <input
                    type="checkbox"
                    checked={opts.maintain_aspect}
                    onChange={(e) => setOpts({ ...opts, maintain_aspect: e.target.checked })}
                    className="h-4 w-4 rounded border-slate-300 text-brand-600"
                  />
                  Maintain aspect ratio
                </label>
              </div>
            </div>
          ) : (
            <div className="max-w-xs">
              <label className="label-text">Scale: {opts.percentage}%</label>
              <input
                type="range"
                min={5}
                max={300}
                value={opts.percentage}
                onChange={(e) => setOpts({ ...opts, percentage: Number(e.target.value) })}
                className="mt-2 h-2 w-full cursor-pointer appearance-none rounded-lg bg-slate-200 accent-brand-600 dark:bg-slate-700"
              />
            </div>
          )}
        </div>
      )}
      validateOptions={(opts) => {
        if (opts.mode === 'pixels' && !opts.width && !opts.height) {
          return 'Enter at least a target width or height.'
        }
        return null
      }}
    />
  )
}

export function ImageRotatorTool({ tool }) {
  return (
    <GenericFileTool
      tool={tool}
      endpoint="/images/rotate"
      accept={IMG_ACCEPT}
      actionLabel="Apply Rotation"
      defaultOptions={{ angle: 90, flip_horizontal: false, flip_vertical: false, expand: true }}
      renderOptions={(opts, setOpts) => (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label className="label-text">Angle (clockwise degrees): {opts.angle}°</label>
            <div className="flex flex-wrap gap-2">
              {[0, 90, 180, 270].map((a) => (
                <button
                  key={a}
                  type="button"
                  onClick={() => setOpts({ ...opts, angle: a })}
                  className={`rounded-lg px-3 py-1.5 text-xs font-semibold ${
                    opts.angle === a
                      ? 'bg-brand-600 text-white'
                      : 'bg-white text-slate-600 ring-1 ring-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:ring-slate-700'
                  }`}
                >
                  {a}°
                </button>
              ))}
            </div>
            <input
              type="range"
              min={0}
              max={360}
              value={opts.angle}
              onChange={(e) => setOpts({ ...opts, angle: Number(e.target.value) })}
              className="mt-3 h-2 w-full cursor-pointer appearance-none rounded-lg bg-slate-200 accent-brand-600 dark:bg-slate-700"
            />
          </div>
          <div className="flex flex-col justify-center gap-2.5">
            <label className="flex cursor-pointer items-center gap-2 text-sm text-slate-700 dark:text-slate-300">
              <input
                type="checkbox"
                checked={opts.flip_horizontal}
                onChange={(e) => setOpts({ ...opts, flip_horizontal: e.target.checked })}
                className="h-4 w-4 rounded border-slate-300 text-brand-600"
              />
              Flip horizontally (mirror)
            </label>
            <label className="flex cursor-pointer items-center gap-2 text-sm text-slate-700 dark:text-slate-300">
              <input
                type="checkbox"
                checked={opts.flip_vertical}
                onChange={(e) => setOpts({ ...opts, flip_vertical: e.target.checked })}
                className="h-4 w-4 rounded border-slate-300 text-brand-600"
              />
              Flip vertically
            </label>
            <label className="flex cursor-pointer items-center gap-2 text-sm text-slate-700 dark:text-slate-300">
              <input
                type="checkbox"
                checked={opts.expand}
                onChange={(e) => setOpts({ ...opts, expand: e.target.checked })}
                className="h-4 w-4 rounded border-slate-300 text-brand-600"
              />
              Expand canvas to avoid cropping corners
            </label>
          </div>
        </div>
      )}
    />
  )
}

export function ImagesToPdfTool({ tool }) {
  return (
    <GenericFileTool
      tool={tool}
      endpoint="/pdf/images-to-pdf"
      accept={IMG_ACCEPT}
      multiple
      reorderable
      actionLabel="Convert to PDF"
      processingMessage="Building your PDF document from images..."
      defaultOptions={{ page_size: 'a4', orientation: 'auto', margin_mm: 10 }}
      renderOptions={(opts, setOpts) => (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <div>
            <label className="label-text">Page Size</label>
            <select
              value={opts.page_size}
              onChange={(e) => setOpts({ ...opts, page_size: e.target.value })}
              className="input-field"
            >
              <option value="a4">A4</option>
              <option value="letter">US Letter</option>
              <option value="legal">Legal</option>
              <option value="fit">Fit to Image</option>
            </select>
          </div>
          <div>
            <label className="label-text">Orientation</label>
            <select
              value={opts.orientation}
              onChange={(e) => setOpts({ ...opts, orientation: e.target.value })}
              className="input-field"
            >
              <option value="auto">Auto (Match Image)</option>
              <option value="portrait">Portrait</option>
              <option value="landscape">Landscape</option>
            </select>
          </div>
          <div>
            <label className="label-text">Margin (mm)</label>
            <input
              type="number"
              min={0}
              max={50}
              value={opts.margin_mm}
              onChange={(e) => setOpts({ ...opts, margin_mm: Number(e.target.value) })}
              className="input-field"
            />
          </div>
        </div>
      )}
    />
  )
}

export { ImageCropperTool }
