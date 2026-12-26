import { useEffect, useRef, useState } from 'react'
import { Crop, RotateCcw } from 'lucide-react'
import ToolPageHeader from '../components/ToolPageHeader'
import FileUploader from '../components/FileUploader'
import FilePreview from '../components/FilePreview'
import ProcessingLoader from '../components/ProcessingLoader'
import DownloadButton from '../components/DownloadButton'
import { postForFile } from '../services/api'
import { useToast } from '../context/ToastContext'

export default function ImageCropperTool({ tool }) {
  const toast = useToast()
  const [files, setFiles] = useState([])
  const [imgUrl, setImgUrl] = useState('')
  const [naturalSize, setNaturalSize] = useState({ w: 0, h: 0 })
  const [crop, setCrop] = useState({ x: 0, y: 0, width: 0, height: 0 })
  const [dragStart, setDragStart] = useState(null)
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState(null)
  const imgRef = useRef(null)

  useEffect(() => {
    if (!files.length) {
      setImgUrl('')
      setNaturalSize({ w: 0, h: 0 })
      return
    }
    const url = URL.createObjectURL(files[0])
    setImgUrl(url)
    setResult((prev) => {
      if (prev?.url) URL.revokeObjectURL(prev.url)
      return null
    })
    return () => URL.revokeObjectURL(url)
  }, [files])

  const handleImageLoad = (e) => {
    const w = e.target.naturalWidth
    const h = e.target.naturalHeight
    setNaturalSize({ w, h })
    const marginX = Math.round(w * 0.1)
    const marginY = Math.round(h * 0.1)
    setCrop({ x: marginX, y: marginY, width: w - marginX * 2, height: h - marginY * 2 })
  }

  const getImageCoords = (e) => {
    const rect = imgRef.current.getBoundingClientRect()
    const scaleX = naturalSize.w / rect.width
    const scaleY = naturalSize.h / rect.height
    const x = Math.max(0, Math.min(naturalSize.w, Math.round((e.clientX - rect.left) * scaleX)))
    const y = Math.max(0, Math.min(naturalSize.h, Math.round((e.clientY - rect.top) * scaleY)))
    return { x, y }
  }

  const handlePointerDown = (e) => {
    if (!naturalSize.w) return
    e.preventDefault()
    const pt = getImageCoords(e)
    setDragStart(pt)
    setCrop({ x: pt.x, y: pt.y, width: 0, height: 0 })
  }

  const handlePointerMove = (e) => {
    if (!dragStart) return
    const pt = getImageCoords(e)
    setCrop({
      x: Math.min(dragStart.x, pt.x),
      y: Math.min(dragStart.y, pt.y),
      width: Math.abs(pt.x - dragStart.x),
      height: Math.abs(pt.y - dragStart.y),
    })
  }

  const handlePointerUp = () => setDragStart(null)

  const handleCrop = async () => {
    if (!files.length) return toast.error('Upload an image first.')
    if (crop.width < 1 || crop.height < 1) return toast.error('Select a crop area first.')

    const fd = new FormData()
    fd.append('file', files[0])
    fd.append('x', String(crop.x))
    fd.append('y', String(crop.y))
    fd.append('width', String(crop.width))
    fd.append('height', String(crop.height))

    setLoading(true)
    try {
      const res = await postForFile('/images/crop', fd)
      setResult(res)
      toast.success('Image cropped successfully!')
    } catch (err) {
      toast.error(err.message)
    } finally {
      setLoading(false)
    }
  }

  const pct = (val, max) => (max ? `${(val / max) * 100}%` : '0%')

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <ToolPageHeader tool={tool} />

      <div className="card-surface space-y-6 p-6">
        <FileUploader
          files={files}
          onFilesChange={setFiles}
          accept=".jpg,.jpeg,.png,.webp,.bmp,.tiff,.gif"
          onError={(m) => toast.error(m)}
        />

        {imgUrl && (
          <div className="space-y-4">
            <p className="text-xs font-medium text-slate-500 dark:text-slate-400">
              Drag directly on the image to draw your crop box, or adjust exact pixel coordinates below.
            </p>
            <div className="flex justify-center rounded-2xl border border-slate-200 bg-slate-100/70 p-4 dark:border-slate-700 dark:bg-navy-950/60">
              <div
                className="relative inline-block cursor-crosshair select-none touch-none overflow-hidden rounded-lg"
                onPointerDown={handlePointerDown}
                onPointerMove={handlePointerMove}
                onPointerUp={handlePointerUp}
                onPointerLeave={handlePointerUp}
              >
                <img
                  ref={imgRef}
                  src={imgUrl}
                  alt="Crop source"
                  draggable={false}
                  onLoad={handleImageLoad}
                  className="block max-h-[420px] w-auto"
                />
                {naturalSize.w > 0 && crop.width > 0 && crop.height > 0 && (
                  <div
                    className="pointer-events-none absolute border-2 border-brand-400 bg-brand-500/15 shadow-[0_0_0_9999px_rgba(11,16,38,0.45)]"
                    style={{
                      left: pct(crop.x, naturalSize.w),
                      top: pct(crop.y, naturalSize.h),
                      width: pct(crop.width, naturalSize.w),
                      height: pct(crop.height, naturalSize.h),
                    }}
                  />
                )}
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              {[
                { key: 'x', label: 'X Offset (px)', max: naturalSize.w },
                { key: 'y', label: 'Y Offset (px)', max: naturalSize.h },
                { key: 'width', label: 'Width (px)', max: naturalSize.w },
                { key: 'height', label: 'Height (px)', max: naturalSize.h },
              ].map((f) => (
                <div key={f.key}>
                  <label className="label-text">{f.label}</label>
                  <input
                    type="number"
                    min={0}
                    max={f.max}
                    value={crop[f.key]}
                    onChange={(e) => setCrop((p) => ({ ...p, [f.key]: Math.max(0, Number(e.target.value) || 0) }))}
                    className="input-field"
                  />
                </div>
              ))}
            </div>
          </div>
        )}

        <div className="flex flex-wrap items-center justify-between gap-3">
          <button
            type="button"
            onClick={() => {
              setFiles([])
              setResult(null)
            }}
            className="btn-secondary"
            disabled={!files.length}
          >
            <RotateCcw className="h-4 w-4" /> Reset
          </button>
          <button
            type="button"
            onClick={handleCrop}
            disabled={!files.length || loading}
            className="btn-primary min-w-[160px]"
          >
            <Crop className="h-4 w-4" /> Crop Image
          </button>
        </div>
      </div>

      {loading && <ProcessingLoader message="Cropping your image with Pillow..." />}

      {result && !loading && (
        <div className="card-surface space-y-5 p-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-base font-bold text-slate-900 dark:text-white">Cropped Result</h2>
            <DownloadButton url={result.url} filename={result.filename} label="Download Cropped Image" />
          </div>
          <FilePreview
            url={result.url}
            filename={result.filename}
            contentType={result.contentType}
            size={result.size}
            stats={[
              { label: 'Dimensions', value: `${result.headers['x-image-width']} × ${result.headers['x-image-height']} px` },
            ]}
          />
        </div>
      )}
    </div>
  )
}
