import { useCallback, useEffect, useRef, useState } from 'react'
import {
  Check,
  ChevronDown,
  ChevronUp,
  Columns2,
  Download,
  Eraser,
  Eye,
  Hand,
  Layers,
  Loader2,
  Maximize2,
  MousePointerClick,
  Paintbrush,
  Pipette,
  Redo2,
  RotateCcw,
  ScanSearch,
  ShieldCheck,
  SlidersHorizontal,
  Sparkles,
  Trash2,
  Undo2,
  Upload,
  Wand2,
  X,
  ZoomIn,
  ZoomOut,
} from 'lucide-react'
import ToolPageHeader from '../components/ToolPageHeader'
import FileUploader from '../components/FileUploader'
import ProcessingLoader from '../components/ProcessingLoader'
import { formatBytes, postForFile, postForJson } from '../services/api'
import { useToast } from '../context/ToastContext'

const IMG_ACCEPT = '.jpg,.jpeg,.png,.webp,.bmp,.tiff,.gif'
const MAX_HISTORY = 20

const PROCESSING_MODES = [
  {
    id: 'standard',
    title: 'Standard Background Removal',
    subtitle: 'Best for photos, products & portraits',
    description: 'Uses rembg AI segmentation with edge refinement and halo color decontamination.',
    icon: Wand2,
    badge: 'AI',
  },
  {
    id: 'logo_signature',
    title: 'Logo & Signature Precision',
    subtitle: 'Best for seals, stamps, signatures & logos',
    description: 'Protects purple, blue, red & black ink, thin strokes, letter gaps & removes halos.',
    icon: ShieldCheck,
    badge: 'Recommended',
  },
  {
    id: 'precision',
    title: 'Advanced Manual Editing',
    subtitle: 'Hybrid AI + GrabCut + precision studio',
    description: 'Combines rembg, OpenCV GrabCut, LAB ink rescue & full manual editing tools.',
    icon: SlidersHorizontal,
    badge: 'Hybrid',
  },
]

const PREVIEW_BACKDROPS = [
  { id: 'checker', label: 'Transparent Grid' },
  { id: 'white', label: 'White', color: '#ffffff' },
  { id: 'black', label: 'Black', color: '#0f172a' },
  { id: 'navy', label: 'Navy', color: '#1e2a5e' },
]

function loadImage(url) {
  return new Promise((resolve, reject) => {
    const img = new Image()
    img.onload = () => resolve(img)
    img.onerror = reject
    img.src = url
  })
}

function rgbToHex(r, g, b) {
  return `#${[r, g, b].map((v) => Math.max(0, Math.min(255, v)).toString(16).padStart(2, '0')).join('')}`
}

export default function BackgroundRemoverTool({ tool }) {
  const toast = useToast()

  const [files, setFiles] = useState([])
  const [sourceFile, setSourceFile] = useState(null)
  const [sourceUrl, setSourceUrl] = useState('')
  const [sourceImg, setSourceImg] = useState(null)
  const [imgDims, setImgDims] = useState({ w: 0, h: 0 })
  const [settingsOpen, setSettingsOpen] = useState(true)

  const [processingMode, setProcessingMode] = useState('logo_signature')
  const [aiOpts, setAiOpts] = useState({
    model: 'u2netp',
    alpha_matting: false,
    edge_smooth: 1,
    tolerance: 34,
    remove_interior: true,
    decontaminate: true,
    despeckle: 0,
    use_grabcut: true,
    use_custom_color: false,
    target_color: '#ffffff',
    contiguous: false,
  })

  const [processing, setProcessing] = useState(false)
  const [processingMsg, setProcessingMsg] = useState('')
  const [progress, setProgress] = useState(0)
  const [stage, setStage] = useState('uploading')
  const [meta, setMeta] = useState({
    model: 'u2netp',
    engineMode: '',
    interiorHint: 0,
    alphaCoverage: 0,
  })

  const [aiBaseBlob, setAiBaseBlob] = useState(null)
  const [history, setHistory] = useState([])
  const [historyIndex, setHistoryIndex] = useState(-1)
  const [currentUrl, setCurrentUrl] = useState('')
  const currentBlob = historyIndex >= 0 ? history[historyIndex] : null

  const [activeTool, setActiveTool] = useState('eraser')
  const [viewMode, setViewMode] = useState('edit')
  const [splitPos, setSplitPos] = useState(50)
  const [previewBg, setPreviewBg] = useState('checker')
  const [customPreviewColor, setCustomPreviewColor] = useState('#10b981')
  const [exportBg, setExportBg] = useState('transparent')

  const [zoom, setZoom] = useState(1)
  const [pan, setPan] = useState({ x: 0, y: 0 })
  const [spacePressed, setSpacePressed] = useState(false)

  const [eraserTolerance, setEraserTolerance] = useState(28)
  const [edgeFeather, setEdgeFeather] = useState(1)
  const [contiguous, setContiguous] = useState(true)
  const [instantApply, setInstantApply] = useState(false)
  const [pendingPoints, setPendingPoints] = useState([])

  const [detecting, setDetecting] = useState(false)
  const [detectedRegions, setDetectedRegions] = useState([])
  const [showRegionOverlays, setShowRegionOverlays] = useState(true)
  const [detectTolerance, setDetectTolerance] = useState(36)
  const [hoveredRegionId, setHoveredRegionId] = useState(null)
  const [applyingMagic, setApplyingMagic] = useState(false)

  const [brushSize, setBrushSize] = useState(28)
  const [brushHardness, setBrushHardness] = useState(75)
  const [cursorInfo, setCursorInfo] = useState({ visible: false, x: 0, y: 0 })
  const [pickingOnPreview, setPickingOnPreview] = useState(false)

  const viewportRef = useRef(null)
  const canvasRef = useRef(null)
  const overlayRef = useRef(null)
  const sourceCanvasRef = useRef(null)
  const isPanningRef = useRef(false)
  const panStartRef = useRef({ mx: 0, my: 0, px: 0, py: 0 })
  const isBrushingRef = useRef(false)
  const lastBrushPtRef = useRef(null)
  const isSplittingRef = useRef(false)

  useEffect(() => {
    if (!currentBlob) {
      setCurrentUrl('')
      return
    }
    const url = URL.createObjectURL(currentBlob)
    setCurrentUrl(url)
    return () => URL.revokeObjectURL(url)
  }, [currentBlob])

  useEffect(() => {
    if (!sourceImg || !imgDims.w) return
    const off = document.createElement('canvas')
    off.width = imgDims.w
    off.height = imgDims.h
    off.getContext('2d').drawImage(sourceImg, 0, 0, imgDims.w, imgDims.h)
    sourceCanvasRef.current = off
  }, [sourceImg, imgDims])

  useEffect(() => {
    if (!currentUrl || !canvasRef.current || !imgDims.w) return
    let cancelled = false
    loadImage(currentUrl).then((img) => {
      if (cancelled || !canvasRef.current) return
      const c = canvasRef.current
      if (c.width !== imgDims.w || c.height !== imgDims.h) {
        c.width = imgDims.w
        c.height = imgDims.h
      }
      const ctx = c.getContext('2d')
      ctx.clearRect(0, 0, c.width, c.height)
      ctx.drawImage(img, 0, 0, imgDims.w, imgDims.h)
    })
    return () => {
      cancelled = true
    }
  }, [currentUrl, imgDims])

  useEffect(() => {
    return () => {
      if (sourceUrl) URL.revokeObjectURL(sourceUrl)
    }
  }, [sourceUrl])

  const pushHistory = useCallback((blob) => {
    setHistory((prev) => {
      const sliced = prev.slice(0, historyIndex + 1)
      const next = [...sliced, blob]
      if (next.length > MAX_HISTORY) {
        next.shift()
        setHistoryIndex(next.length - 1)
      } else {
        setHistoryIndex(next.length - 1)
      }
      return next
    })
  }, [historyIndex])

  const fitToViewport = useCallback((w = imgDims.w, h = imgDims.h) => {
    if (!viewportRef.current || !w || !h) return
    const rect = viewportRef.current.getBoundingClientRect()
    const pad = 48
    const availW = Math.max(100, rect.width - pad)
    const availH = Math.max(100, rect.height - pad)
    const scale = Math.min(availW / w, availH / h, 1.5)
    setZoom(Number(scale.toFixed(3)))
    setPan({ x: 0, y: 0 })
  }, [imgDims.w, imgDims.h])

  useEffect(() => {
    const onKeyDown = (e) => {
      if (e.target.tagName === 'INPUT' || e.target.tagName === 'SELECT' || e.target.tagName === 'TEXTAREA') return
      if (e.code === 'Space' && currentBlob) {
        e.preventDefault()
        setSpacePressed(true)
      }
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z' && !e.shiftKey) {
        if (historyIndex > 0) {
          e.preventDefault()
          setHistoryIndex((i) => Math.max(0, i - 1))
        }
      } else if (
        (e.ctrlKey || e.metaKey) &&
        (e.key.toLowerCase() === 'y' || (e.shiftKey && e.key.toLowerCase() === 'z'))
      ) {
        if (historyIndex < history.length - 1) {
          e.preventDefault()
          setHistoryIndex((i) => Math.min(history.length - 1, i + 1))
        }
      }
    }
    const onKeyUp = (e) => {
      if (e.code === 'Space') setSpacePressed(false)
    }
    window.addEventListener('keydown', onKeyDown)
    window.addEventListener('keyup', onKeyUp)
    return () => {
      window.removeEventListener('keydown', onKeyDown)
      window.removeEventListener('keyup', onKeyUp)
    }
  }, [currentBlob, historyIndex, history.length])

  const sampleSourceColor = (x, y) => {
    const off = sourceCanvasRef.current
    if (!off) return null
    const px = Math.max(0, Math.min(off.width - 1, x))
    const py = Math.max(0, Math.min(off.height - 1, y))
    const [r, g, b] = off.getContext('2d').getImageData(px, py, 1, 1).data
    return rgbToHex(r, g, b)
  }

  const handleFilesChange = async (next) => {
    setFiles(next)
    setPendingPoints([])
    setDetectedRegions([])
    setHistory([])
    setHistoryIndex(-1)
    setAiBaseBlob(null)
    setPickingOnPreview(false)
    if (!next.length) {
      setSourceFile(null)
      setSourceUrl('')
      setSourceImg(null)
      setImgDims({ w: 0, h: 0 })
      setSettingsOpen(true)
      return
    }
    const file = next[0]
    const url = URL.createObjectURL(file)
    setSourceFile(file)
    setSourceUrl(url)
    try {
      const img = await loadImage(url)
      setSourceImg(img)
      setImgDims({ w: img.naturalWidth, h: img.naturalHeight })
    } catch {
      toast.error('Could not read the uploaded image.')
    }
  }

  const handleRunRemoval = async (overrideColor = null) => {
    if (!sourceFile) {
      toast.error('Please upload an image first.')
      return
    }
    const usingCustomColor =
      Boolean(overrideColor) || (processingMode === 'logo_signature' && aiOpts.use_custom_color)
    const apiContentType = usingCustomColor ? 'color_remove' : processingMode

    const fd = new FormData()
    fd.append('file', sourceFile)
    fd.append('bg_color', 'transparent')
    fd.append('model', aiOpts.model)
    fd.append('content_type', apiContentType)
    fd.append('alpha_matting', String(aiOpts.alpha_matting))
    fd.append('edge_smooth', String(aiOpts.edge_smooth))
    fd.append('tolerance', String(aiOpts.tolerance))
    fd.append('remove_interior', String(aiOpts.remove_interior))
    fd.append('decontaminate', String(aiOpts.decontaminate))
    fd.append('despeckle', String(aiOpts.despeckle))
    fd.append('use_grabcut', String(aiOpts.use_grabcut))
    if (usingCustomColor) {
      fd.append('target_color', overrideColor || aiOpts.target_color)
      fd.append('contiguous', String(aiOpts.contiguous))
    }

    setProcessing(true)
    setProcessingMsg(
      processingMode === 'logo_signature'
        ? 'Extracting crisp ink & logo strokes with perceptual LAB matting and color decontamination...'
        : processingMode === 'precision'
        ? 'Running hybrid rembg AI + OpenCV GrabCut + thin-stroke rescue pipeline...'
        : 'Running rembg AI segmentation & edge-preserving decontamination...'
    )
    setProgress(0)
    setStage('uploading')
    setPendingPoints([])
    setDetectedRegions([])
    setPickingOnPreview(false)

    try {
      const res = await postForFile('/images/remove-background', fd, {
        onUploadProgress: (pct) => setProgress(pct),
        onProcessingStart: () => setStage('processing'),
      })
      const w = Number(res.headers['x-image-width']) || imgDims.w
      const h = Number(res.headers['x-image-height']) || imgDims.h
      const interiorHint = Number(res.headers['x-interior-regions']) || 0
      const engineMode = res.headers['x-engine-mode'] || apiContentType
      const alphaCoverage = Number(res.headers['x-alpha-coverage']) || 0

      setImgDims({ w, h })
      setAiBaseBlob(res.blob)
      setHistory([res.blob])
      setHistoryIndex(0)
      setMeta({
        model: res.headers['x-model-used'] || aiOpts.model,
        engineMode,
        interiorHint,
        alphaCoverage,
      })
      setSettingsOpen(false)
      setViewMode('edit')
      setActiveTool('eraser')
      requestAnimationFrame(() => fitToViewport(w, h))

      if (!aiOpts.remove_interior && interiorHint > 0) {
        toast.info(
          `Outer background removed! ${interiorHint} enclosed region${interiorHint === 1 ? '' : 's'} detected — click "Detect Enclosed Regions" or use Magic Eraser.`
        )
      } else {
        toast.success(`Processed cleanly (${alphaCoverage}% transparent). Use Magic Eraser/Restore for fine touch-ups!`)
      }
    } catch (err) {
      toast.error(err.message)
    } finally {
      setProcessing(false)
    }
  }

  const handleDetectInterior = async () => {
    if (!currentBlob) return
    setDetecting(true)
    const fd = new FormData()
    fd.append('file', currentBlob, 'current.png')
    if (sourceFile) fd.append('original_file', sourceFile)
    fd.append('tolerance', String(detectTolerance))
    fd.append('min_area', '60')

    try {
      const data = await postForJson('/images/detect-interior-regions', fd, { isForm: true })
      setDetectedRegions(data.regions || [])
      setShowRegionOverlays(true)
      if (!data.regions?.length) {
        toast.info('No remaining enclosed background regions found at this sensitivity.')
      } else {
        toast.success(`Found ${data.regions.length} enclosed region${data.regions.length === 1 ? '' : 's'}. Click any to toggle removal.`)
      }
    } catch (err) {
      toast.error(err.message)
    } finally {
      setDetecting(false)
    }
  }

  const applyMagicPoints = async (pointsToApply) => {
    if (!currentBlob || !pointsToApply.length) return
    setApplyingMagic(true)

    const fd = new FormData()
    fd.append('file', currentBlob, 'current.png')
    if (sourceFile) fd.append('original_file', sourceFile)
    fd.append(
      'regions',
      JSON.stringify(
        pointsToApply.map((p) => ({
          x: p.x,
          y: p.y,
          tolerance: p.tolerance,
          contiguous: p.contiguous ?? contiguous,
          mode: p.mode || 'erase',
        }))
      )
    )
    fd.append('default_tolerance', String(eraserTolerance))
    fd.append('edge_feather', String(edgeFeather))
    fd.append('filename', sourceFile?.name || 'image.png')

    try {
      const res = await postForFile('/images/magic-erase', fd)
      const removedPx = Number(res.headers['x-pixels-removed']) || 0
      const coverage = Number(res.headers['x-alpha-coverage']) || 0

      const appliedRegionIds = new Set(pointsToApply.map((p) => p.regionId).filter(Boolean))
      if (appliedRegionIds.size > 0) {
        setDetectedRegions((prev) => prev.filter((r) => !appliedRegionIds.has(r.id)))
      }
      setPendingPoints([])
      setMeta((m) => ({ ...m, alphaCoverage: coverage }))
      pushHistory(res.blob)

      const hadRestore = pointsToApply.some((p) => p.mode === 'restore')
      if (hadRestore) {
        toast.success(`Applied ${pointsToApply.length} precision edit${pointsToApply.length === 1 ? '' : 's'}!`)
      } else if (removedPx > 0) {
        toast.success(`Removed ${removedPx.toLocaleString()} background pixels cleanly.`)
      } else {
        toast.info('Selection applied (area was already transparent or outside tolerance).')
      }
    } catch (err) {
      toast.error(err.message)
    } finally {
      setApplyingMagic(false)
    }
  }

  const clientToImageCoords = (clientX, clientY, targetEl = null) => {
    const el = targetEl || (viewMode === 'edit' ? canvasRef.current : overlayRef.current)
    if (!el || !imgDims.w || !imgDims.h) return null
    const rect = el.getBoundingClientRect()
    if (rect.width === 0 || rect.height === 0) return null
    const x = Math.floor(((clientX - rect.left) / rect.width) * imgDims.w)
    const y = Math.floor(((clientY - rect.top) / rect.height) * imgDims.h)
    if (x < 0 || x >= imgDims.w || y < 0 || y >= imgDims.h) return null
    return { x, y }
  }

  const paintBrushDab = (x, y, prevX, prevY, mode) => {
    const canvas = canvasRef.current
    if (!canvas) return
    const ctx = canvas.getContext('2d')
    const r = Math.max(1, brushSize / 2)
    const hardness = brushHardness / 100
    const dist = prevX !== null ? Math.hypot(x - prevX, y - prevY) : 0
    const steps = Math.max(1, Math.ceil(dist / Math.max(1, r * 0.3)))

    for (let i = 0; i <= steps; i++) {
      const t = steps === 0 ? 1 : i / steps
      const cx = prevX !== null ? prevX + (x - prevX) * t : x
      const cy = prevY !== null ? prevY + (y - prevY) * t : y

      ctx.save()
      if (mode === 'brush-erase') {
        ctx.globalCompositeOperation = 'destination-out'
        const grad = ctx.createRadialGradient(cx, cy, r * hardness * 0.85, cx, cy, r)
        grad.addColorStop(0, 'rgba(0,0,0,1)')
        grad.addColorStop(1, 'rgba(0,0,0,0)')
        ctx.fillStyle = grad
        ctx.beginPath()
        ctx.arc(cx, cy, r, 0, Math.PI * 2)
        ctx.fill()
      } else if (mode === 'brush-restore' && sourceImg) {
        ctx.globalCompositeOperation = 'source-over'
        ctx.beginPath()
        ctx.arc(cx, cy, r, 0, Math.PI * 2)
        ctx.clip()
        ctx.drawImage(sourceImg, 0, 0, imgDims.w, imgDims.h)
      }
      ctx.restore()
    }
  }

  const handleViewportWheel = (e) => {
    if (!currentBlob) return
    e.preventDefault()
    const delta = e.deltaY < 0 ? 1.15 : 1 / 1.15
    setZoom((z) => Number(Math.max(0.1, Math.min(8, z * delta)).toFixed(3)))
  }

  const handleViewportPointerDown = (e) => {
    if (!currentBlob || viewMode !== 'edit') return
    if (e.button === 1 || activeTool === 'pan' || spacePressed) {
      e.preventDefault()
      isPanningRef.current = true
      panStartRef.current = { mx: e.clientX, my: e.clientY, px: pan.x, py: pan.y }
      return
    }

    const pt = clientToImageCoords(e.clientX, e.clientY)
    if (!pt) return

    if (activeTool === 'eyedropper') {
      const hex = sampleSourceColor(pt.x, pt.y)
      if (hex) {
        setAiOpts((prev) => ({ ...prev, use_custom_color: true, target_color: hex }))
        setProcessingMode('logo_signature')
        toast.success(`Picked background color ${hex} — running color removal!`)
        handleRunRemoval(hex)
      }
      return
    }

    if (activeTool === 'eraser' || activeTool === 'magic-restore') {
      const mode = activeTool === 'magic-restore' ? 'restore' : 'erase'
      const newPoint = {
        id: `${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
        x: pt.x,
        y: pt.y,
        tolerance: eraserTolerance,
        contiguous,
        mode,
        source: 'click',
      }
      if (instantApply) {
        applyMagicPoints([newPoint])
      } else {
        setPendingPoints((prev) => [...prev, newPoint])
      }
    } else if (activeTool === 'brush-erase' || activeTool === 'brush-restore') {
      e.preventDefault()
      isBrushingRef.current = true
      lastBrushPtRef.current = pt
      paintBrushDab(pt.x, pt.y, null, null, activeTool)
    }
  }

  const handleViewportPointerMove = (e) => {
    if (isPanningRef.current) {
      setPan({
        x: panStartRef.current.px + (e.clientX - panStartRef.current.mx),
        y: panStartRef.current.py + (e.clientY - panStartRef.current.my),
      })
      return
    }
    if (viewportRef.current) {
      const vRect = viewportRef.current.getBoundingClientRect()
      setCursorInfo({ visible: true, x: e.clientX - vRect.left, y: e.clientY - vRect.top })
    }
    if (isBrushingRef.current && (activeTool === 'brush-erase' || activeTool === 'brush-restore')) {
      const pt = clientToImageCoords(e.clientX, e.clientY)
      if (pt) {
        paintBrushDab(pt.x, pt.y, lastBrushPtRef.current?.x ?? null, lastBrushPtRef.current?.y ?? null, activeTool)
        lastBrushPtRef.current = pt
      }
    }
  }

  const handleViewportPointerUp = () => {
    isPanningRef.current = false
    if (isBrushingRef.current) {
      isBrushingRef.current = false
      lastBrushPtRef.current = null
      if (canvasRef.current) {
        canvasRef.current.toBlob((blob) => {
          if (blob) pushHistory(blob)
        }, 'image/png')
      }
    }
  }

  const toggleInteriorRegion = (region) => {
    setPendingPoints((prev) => {
      const exists = prev.some((p) => p.regionId === region.id)
      if (exists) return prev.filter((p) => p.regionId !== region.id)
      return [
        ...prev,
        {
          id: `reg_${region.id}`,
          regionId: region.id,
          x: region.seed_x,
          y: region.seed_y,
          tolerance: Math.max(eraserTolerance, Math.min(detectTolerance, 60)),
          contiguous: true,
          mode: 'erase',
          source: 'interior',
        },
      ]
    })
  }

  const handleSelectAllRegions = () => {
    const newPts = detectedRegions
      .filter((r) => !pendingPoints.some((p) => p.regionId === r.id))
      .map((r) => ({
        id: `reg_${r.id}`,
        regionId: r.id,
        x: r.seed_x,
        y: r.seed_y,
        tolerance: Math.max(eraserTolerance, Math.min(detectTolerance, 60)),
        contiguous: true,
        mode: 'erase',
        source: 'interior',
      }))
    setPendingPoints((prev) => [...prev, ...newPts])
  }

  const handleResetToAi = () => {
    if (!aiBaseBlob) return
    setPendingPoints([])
    setDetectedRegions([])
    setHistory([aiBaseBlob])
    setHistoryIndex(0)
    fitToViewport()
    toast.info('Reset to initial processed output.')
  }

  const handleFullReset = () => {
    setFiles([])
    setSourceFile(null)
    setSourceUrl('')
    setSourceImg(null)
    setImgDims({ w: 0, h: 0 })
    setHistory([])
    setHistoryIndex(-1)
    setAiBaseBlob(null)
    setPendingPoints([])
    setDetectedRegions([])
    setSettingsOpen(true)
    setPickingOnPreview(false)
  }

  const handleDownload = async () => {
    if (!currentBlob) return
    const stem = (sourceFile?.name || 'image').replace(/\.[^.]+$/, '')
    const filename = `${stem}_no_bg.png`

    let outBlob = currentBlob
    if (exportBg !== 'transparent') {
      const img = await loadImage(currentUrl)
      const c = document.createElement('canvas')
      c.width = imgDims.w
      c.height = imgDims.h
      const ctx = c.getContext('2d')
      ctx.fillStyle = exportBg
      ctx.fillRect(0, 0, c.width, c.height)
      ctx.drawImage(img, 0, 0, imgDims.w, imgDims.h)
      outBlob = await new Promise((res) => c.toBlob(res, 'image/png'))
    }

    const url = URL.createObjectURL(outBlob)
    const a = document.createElement('a')
    a.href = url
    a.download = filename
    document.body.appendChild(a)
    a.click()
    a.remove()
    setTimeout(() => URL.revokeObjectURL(url), 1500)
    toast.success(`Downloaded ${filename} (${imgDims.w}×${imgDims.h} px)`)
  }

  const handleSplitPointer = (e) => {
    const rect = e.currentTarget.getBoundingClientRect()
    const pct = Math.max(0, Math.min(100, ((e.clientX - rect.left) / rect.width) * 100))
    setSplitPos(pct)
  }

  const getBackdropStyle = () => {
    if (previewBg === 'checker') return { className: 'checker-bg', style: {} }
    if (previewBg === 'custom') return { className: '', style: { backgroundColor: customPreviewColor } }
    const found = PREVIEW_BACKDROPS.find((b) => b.id === previewBg)
    return { className: '', style: { backgroundColor: found?.color || '#ffffff' } }
  }

  const backdrop = getBackdropStyle()
  const isBrushTool = activeTool === 'brush-erase' || activeTool === 'brush-restore'
  const cursorClass =
    spacePressed || activeTool === 'pan'
      ? 'cursor-grab active:cursor-grabbing'
      : isBrushTool
      ? 'cursor-none'
      : 'cursor-crosshair'

  const canUndo = historyIndex > 0
  const canRedo = historyIndex < history.length - 1
  const selectedRegionIds = new Set(pendingPoints.map((p) => p.regionId).filter(Boolean))

  return (
    <div className="mx-auto max-w-7xl space-y-5">
      <ToolPageHeader tool={tool} />

      <div className="card-surface overflow-hidden">
        {currentBlob && (
          <button
            type="button"
            onClick={() => setSettingsOpen((o) => !o)}
            className="flex w-full items-center justify-between px-5 py-3.5 text-left transition hover:bg-slate-50 dark:hover:bg-slate-800/40"
          >
            <div className="flex items-center gap-2.5 text-sm font-semibold text-slate-800 dark:text-slate-100">
              <Upload className="h-4 w-4 text-brand-600" />
              <span>
                Source: <span className="text-navy-800 dark:text-brand-300">{sourceFile?.name}</span>{' '}
                <span className="font-normal text-slate-400">
                  ({imgDims.w}×{imgDims.h} px · {meta.engineMode})
                </span>
              </span>
            </div>
            <span className="inline-flex items-center gap-1 text-xs font-semibold text-brand-600 dark:text-brand-400">
              {settingsOpen ? 'Hide settings' : 'Mode / Re-process / New Image'}
              {settingsOpen ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
            </span>
          </button>
        )}

        {settingsOpen && (
          <div className={`space-y-5 p-6 ${currentBlob ? 'border-t border-slate-200/80 dark:border-slate-800' : ''}`}>
            <div>
              <label className="label-text mb-2.5">Processing Mode</label>
              <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
                {PROCESSING_MODES.map((m) => {
                  const Icon = m.icon
                  const active = processingMode === m.id
                  return (
                    <button
                      key={m.id}
                      type="button"
                      onClick={() => setProcessingMode(m.id)}
                      className={`flex flex-col rounded-2xl border p-4 text-left transition ${
                        active
                          ? 'border-brand-500 bg-brand-50/70 ring-1 ring-brand-500 dark:border-brand-400 dark:bg-brand-500/15'
                          : 'border-slate-200 bg-white hover:border-brand-300 dark:border-slate-700 dark:bg-navy-950/40'
                      }`}
                    >
                      <div className="flex w-full items-center justify-between gap-2">
                        <div className={`flex h-9 w-9 items-center justify-center rounded-xl ${active ? 'bg-gradient-to-br from-navy-800 to-brand-600 text-white' : 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300'}`}>
                          <Icon className="h-4.5 w-4.5" />
                        </div>
                        <span className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase ${active ? 'bg-brand-600 text-white' : 'bg-slate-100 text-slate-500 dark:bg-slate-800 dark:text-slate-400'}`}>
                          {m.badge}
                        </span>
                      </div>
                      <div className="mt-3 text-sm font-bold text-slate-900 dark:text-white">{m.title}</div>
                      <div className="mt-0.5 text-[11px] font-semibold text-brand-700 dark:text-brand-300">{m.subtitle}</div>
                      <p className="mt-1 text-[11px] leading-relaxed text-slate-500 dark:text-slate-400">{m.description}</p>
                    </button>
                  )
                })}
              </div>
            </div>

            <FileUploader
              files={files}
              onFilesChange={handleFilesChange}
              accept={IMG_ACCEPT}
              label="Drop a company logo, circular seal, rubber stamp, signature, or photo"
              sublabel="Supports PNG, JPG, WEBP, BMP, TIFF, GIF — full resolution & ink colors preserved"
              onError={(m) => toast.error(m)}
            />

            {sourceUrl && pickingOnPreview && (
              <div className="space-y-2 rounded-2xl border border-brand-300 bg-brand-50/40 p-4 dark:border-brand-500/40 dark:bg-brand-500/10">
                <div className="flex items-center justify-between text-xs font-semibold text-brand-800 dark:text-brand-200">
                  <span className="flex items-center gap-1.5">
                    <Pipette className="h-4 w-4" /> Click any background pixel on the original image to sample its exact color
                  </span>
                  <button type="button" onClick={() => setPickingOnPreview(false)} className="text-slate-500 hover:text-slate-800">
                    Cancel
                  </button>
                </div>
                <div className="flex justify-center overflow-hidden rounded-xl bg-white p-2 dark:bg-navy-950">
                  <img
                    src={sourceUrl}
                    alt="Pick background color"
                    className="max-h-72 cursor-crosshair object-contain"
                    onClick={(e) => {
                      const pt = clientToImageCoords(e.clientX, e.clientY, e.currentTarget)
                      if (!pt) return
                      const hex = sampleSourceColor(pt.x, pt.y)
                      if (hex) {
                        setAiOpts((prev) => ({ ...prev, use_custom_color: true, target_color: hex }))
                        setPickingOnPreview(false)
                        toast.success(`Background color set to ${hex}`)
                      }
                    }}
                  />
                </div>
              </div>
            )}

            <div className="grid grid-cols-1 gap-4 rounded-2xl border border-slate-200/80 bg-slate-50/70 p-4 dark:border-slate-800 dark:bg-navy-950/40 sm:grid-cols-2 lg:grid-cols-4">
              {processingMode !== 'logo_signature' && (
                <div>
                  <label className="label-text">AI Model (rembg)</label>
                  <select
                    value={aiOpts.model}
                    onChange={(e) => setAiOpts({ ...aiOpts, model: e.target.value })}
                    className="input-field"
                  >
                    <option value="u2netp">u2netp (Fast & Lightweight)</option>
                    <option value="u2net">u2net (High Accuracy)</option>
                    <option value="isnet-general-use">isnet-general-use (Fine Edges)</option>
                    <option value="u2net_human_seg">u2net_human_seg (Portraits)</option>
                  </select>
                </div>
              )}

              <div>
                <label className="label-text">Edge Refinement: {aiOpts.edge_smooth}px</label>
                <input
                  type="range"
                  min={0}
                  max={3}
                  value={aiOpts.edge_smooth}
                  onChange={(e) => setAiOpts({ ...aiOpts, edge_smooth: Number(e.target.value) })}
                  className="mt-2 h-2 w-full cursor-pointer appearance-none rounded-lg bg-slate-200 accent-brand-600 dark:bg-slate-700"
                />
                {processingMode !== 'standard' && (
                  <div className="mt-3">
                    <label className="flex justify-between text-[10px] font-semibold uppercase text-slate-500">
                      <span>Color Tolerance</span>
                      <span className="font-mono">{aiOpts.tolerance}</span>
                    </label>
                    <input
                      type="range"
                      min={5}
                      max={85}
                      value={aiOpts.tolerance}
                      onChange={(e) => setAiOpts({ ...aiOpts, tolerance: Number(e.target.value) })}
                      className="mt-1 h-1.5 w-full cursor-pointer appearance-none rounded-lg bg-slate-200 accent-navy-700 dark:bg-slate-700"
                    />
                  </div>
                )}
              </div>

              {processingMode === 'logo_signature' && (
                <div>
                  <label className="label-text">Background Color Removal</label>
                  <label className="mb-2 flex cursor-pointer items-center gap-2 text-xs font-medium text-slate-700 dark:text-slate-300">
                    <input
                      type="checkbox"
                      checked={aiOpts.use_custom_color}
                      onChange={(e) => setAiOpts({ ...aiOpts, use_custom_color: e.target.checked })}
                      className="h-4 w-4 rounded text-brand-600"
                    />
                    Target specific color (Eyedropper)
                  </label>
                  {aiOpts.use_custom_color && (
                    <div className="flex items-center gap-2">
                      <input
                        type="color"
                        value={aiOpts.target_color}
                        onChange={(e) => setAiOpts({ ...aiOpts, target_color: e.target.value })}
                        className="h-9 w-11 cursor-pointer rounded-lg border border-slate-200 p-0.5 dark:border-slate-700"
                      />
                      <button
                        type="button"
                        disabled={!sourceUrl}
                        onClick={() => setPickingOnPreview(true)}
                        className="btn-secondary py-1.5 text-xs"
                      >
                        <Pipette className="h-3.5 w-3.5" /> Pick
                      </button>
                      <span className="font-mono text-[11px] text-slate-500">{aiOpts.target_color}</span>
                    </div>
                  )}
                </div>
              )}

              <div className="space-y-2.5 text-xs text-slate-700 dark:text-slate-300">
                <label className="flex cursor-pointer items-center gap-2 font-medium">
                  <input
                    type="checkbox"
                    checked={aiOpts.decontaminate}
                    onChange={(e) => setAiOpts({ ...aiOpts, decontaminate: e.target.checked })}
                    className="h-4 w-4 rounded text-brand-600"
                  />
                  Remove white/grey edge halos
                </label>

                {processingMode !== 'standard' && (
                  <label className="flex cursor-pointer items-center gap-2 font-medium">
                    <input
                      type="checkbox"
                      checked={aiOpts.remove_interior}
                      onChange={(e) => setAiOpts({ ...aiOpts, remove_interior: e.target.checked })}
                      className="h-4 w-4 rounded text-brand-600"
                    />
                    Remove inner seal/letter gaps
                  </label>
                )}

                {processingMode === 'precision' && (
                  <label className="flex cursor-pointer items-center gap-2 font-medium">
                    <input
                      type="checkbox"
                      checked={aiOpts.use_grabcut}
                      onChange={(e) => setAiOpts({ ...aiOpts, use_grabcut: e.target.checked })}
                      className="h-4 w-4 rounded text-brand-600"
                    />
                    OpenCV GrabCut refinement
                  </label>
                )}

                {processingMode === 'standard' && (
                  <label className="flex cursor-pointer items-center gap-2 font-medium">
                    <input
                      type="checkbox"
                      checked={aiOpts.alpha_matting}
                      onChange={(e) => setAiOpts({ ...aiOpts, alpha_matting: e.target.checked })}
                      className="h-4 w-4 rounded text-brand-600"
                    />
                    Alpha matting (soft hair/edges)
                  </label>
                )}
              </div>

              <div className="flex flex-col justify-end gap-2">
                {processingMode === 'logo_signature' && (
                  <div>
                    <label className="flex justify-between text-[10px] font-semibold uppercase text-slate-500">
                      <span>Dust Speckle Cleanup</span>
                      <span className="font-mono">{aiOpts.despeckle} px</span>
                    </label>
                    <input
                      type="range"
                      min={0}
                      max={15}
                      value={aiOpts.despeckle}
                      onChange={(e) => setAiOpts({ ...aiOpts, despeckle: Number(e.target.value) })}
                      className="mt-1 h-1.5 w-full cursor-pointer appearance-none rounded-lg bg-slate-200 accent-purple-600 dark:bg-slate-700"
                    />
                  </div>
                )}
                <button
                  type="button"
                  onClick={() => handleRunRemoval()}
                  disabled={!sourceFile || processing}
                  className="btn-primary w-full"
                >
                  <Sparkles className="h-4 w-4" />
                  {currentBlob ? 'Re-run Removal' : 'Remove Background'}
                </button>
              </div>
            </div>
          </div>
        )}
      </div>

      {processing && (
        <ProcessingLoader progress={progress} stage={stage} message={processingMsg} />
      )}

      {currentBlob && !processing && (
        <div className="grid grid-cols-1 gap-5 xl:grid-cols-[1fr_325px]">
          <div className="card-surface flex flex-col overflow-hidden">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200/80 bg-slate-50/70 px-3 py-2.5 dark:border-slate-800 dark:bg-navy-950/60">
              <div className="flex flex-wrap items-center gap-1 rounded-xl border border-slate-200 bg-white p-1 dark:border-slate-700 dark:bg-slate-900">
                {[
                  { id: 'eraser', label: 'Magic Eraser', icon: MousePointerClick },
                  { id: 'magic-restore', label: 'Magic Restore', icon: Sparkles },
                  { id: 'eyedropper', label: 'Color Picker', icon: Pipette },
                  { id: 'brush-erase', label: 'Erase', icon: Eraser },
                  { id: 'brush-restore', label: 'Restore', icon: Paintbrush },
                  { id: 'pan', label: 'Pan', icon: Hand },
                ].map((t) => {
                  const Icon = t.icon
                  const active = activeTool === t.id
                  return (
                    <button
                      key={t.id}
                      type="button"
                      onClick={() => {
                        setActiveTool(t.id)
                        setViewMode('edit')
                      }}
                      title={t.label}
                      className={`inline-flex items-center gap-1 rounded-lg px-2 py-1.5 text-xs font-semibold transition ${
                        active
                          ? 'bg-gradient-to-r from-navy-800 to-brand-600 text-white shadow-sm'
                          : 'text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800'
                      }`}
                    >
                      <Icon className="h-3.5 w-3.5" />
                      <span className="hidden md:inline">{t.label}</span>
                    </button>
                  )
                })}
              </div>

              <div className="flex flex-wrap items-center gap-1.5">
                <div className="flex items-center gap-0.5 rounded-xl border border-slate-200 bg-white p-1 dark:border-slate-700 dark:bg-slate-900">
                  {[
                    { id: 'edit', icon: Layers, title: 'Edit Canvas' },
                    { id: 'split', icon: Columns2, title: 'Before / After Slider' },
                    { id: 'original', icon: Eye, title: 'View Original' },
                  ].map((v) => {
                    const Icon = v.icon
                    return (
                      <button
                        key={v.id}
                        type="button"
                        onClick={() => setViewMode(v.id)}
                        title={v.title}
                        className={`rounded-lg p-1.5 transition ${
                          viewMode === v.id
                            ? 'bg-brand-100 text-brand-700 dark:bg-brand-500/25 dark:text-brand-300'
                            : 'text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800'
                        }`}
                      >
                        <Icon className="h-4 w-4" />
                      </button>
                    )
                  })}
                </div>

                <div className="flex items-center gap-0.5 rounded-xl border border-slate-200 bg-white p-1 dark:border-slate-700 dark:bg-slate-900">
                  <button
                    type="button"
                    onClick={() => setHistoryIndex((i) => Math.max(0, i - 1))}
                    disabled={!canUndo}
                    title="Undo (Ctrl+Z)"
                    className="rounded-lg p-1.5 text-slate-600 hover:bg-slate-100 disabled:opacity-30 dark:text-slate-300 dark:hover:bg-slate-800"
                  >
                    <Undo2 className="h-4 w-4" />
                  </button>
                  <button
                    type="button"
                    onClick={() => setHistoryIndex((i) => Math.min(history.length - 1, i + 1))}
                    disabled={!canRedo}
                    title="Redo (Ctrl+Y)"
                    className="rounded-lg p-1.5 text-slate-600 hover:bg-slate-100 disabled:opacity-30 dark:text-slate-300 dark:hover:bg-slate-800"
                  >
                    <Redo2 className="h-4 w-4" />
                  </button>
                </div>

                <div className="flex items-center gap-0.5 rounded-xl border border-slate-200 bg-white p-1 dark:border-slate-700 dark:bg-slate-900">
                  <button
                    type="button"
                    onClick={() => setZoom((z) => Number(Math.max(0.1, z / 1.25).toFixed(3)))}
                    title="Zoom Out"
                    className="rounded-lg p-1.5 text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
                  >
                    <ZoomOut className="h-4 w-4" />
                  </button>
                  <span className="min-w-[42px] text-center font-mono text-[11px] font-semibold text-slate-600 dark:text-slate-300">
                    {Math.round(zoom * 100)}%
                  </span>
                  <button
                    type="button"
                    onClick={() => setZoom((z) => Number(Math.min(8, z * 1.25).toFixed(3)))}
                    title="Zoom In"
                    className="rounded-lg p-1.5 text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
                  >
                    <ZoomIn className="h-4 w-4" />
                  </button>
                  <button
                    type="button"
                    onClick={() => fitToViewport()}
                    title="Fit to View"
                    className="rounded-lg p-1.5 text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
                  >
                    <Maximize2 className="h-4 w-4" />
                  </button>
                </div>
              </div>
            </div>

            <div
              ref={viewportRef}
              onWheel={handleViewportWheel}
              onPointerDown={handleViewportPointerDown}
              onPointerMove={handleViewportPointerMove}
              onPointerUp={handleViewportPointerUp}
              onPointerLeave={() => {
                handleViewportPointerUp()
                setCursorInfo((c) => ({ ...c, visible: false }))
              }}
              className={`relative flex h-[480px] w-full select-none items-center justify-center overflow-hidden sm:h-[560px] ${backdrop.className} ${
                viewMode === 'edit' ? cursorClass : ''
              }`}
              style={backdrop.style}
            >
              {viewMode === 'edit' && (
                <div
                  className="relative shrink-0 shadow-xl ring-1 ring-black/10"
                  style={{
                    width: `${imgDims.w}px`,
                    height: `${imgDims.h}px`,
                    transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom})`,
                    transformOrigin: 'center center',
                  }}
                >
                  <canvas
                    ref={canvasRef}
                    width={imgDims.w}
                    height={imgDims.h}
                    className="block h-full w-full"
                    style={{ imageRendering: zoom > 2.5 ? 'pixelated' : 'auto' }}
                  />

                  {showRegionOverlays && detectedRegions.length > 0 && (
                    <div ref={overlayRef} className="pointer-events-none absolute inset-0">
                      {detectedRegions.map((r) => {
                        const isSelected = selectedRegionIds.has(r.id)
                        const isHovered = hoveredRegionId === r.id
                        return (
                          <div
                            key={r.id}
                            className={`pointer-events-auto absolute cursor-pointer rounded-sm border-2 transition ${
                              isSelected
                                ? 'border-rose-500 bg-rose-500/25'
                                : isHovered
                                ? 'border-brand-500 bg-brand-500/25'
                                : 'border-purple-500/80 bg-purple-500/10 hover:bg-purple-500/25'
                            }`}
                            style={{
                              left: `${r.bbox.x}px`,
                              top: `${r.bbox.y}px`,
                              width: `${r.bbox.width}px`,
                              height: `${r.bbox.height}px`,
                            }}
                            onPointerDown={(e) => {
                              e.stopPropagation()
                              toggleInteriorRegion(r)
                            }}
                            onMouseEnter={() => setHoveredRegionId(r.id)}
                            onMouseLeave={() => setHoveredRegionId(null)}
                            title={`Region #${r.id} (${r.area_percent}% area, ${r.color_match_score}% match)`}
                          >
                            <span
                              className={`absolute -left-2 -top-2 flex items-center justify-center rounded-full px-1 font-bold text-white shadow ${
                                isSelected ? 'bg-rose-600' : 'bg-brand-600'
                              }`}
                              style={{
                                fontSize: `${Math.max(10, Math.round(11 / Math.max(zoom, 0.25)))}px`,
                                minWidth: `${Math.max(18, Math.round(18 / Math.max(zoom, 0.25)))}px`,
                                height: `${Math.max(18, Math.round(18 / Math.max(zoom, 0.25)))}px`,
                              }}
                            >
                              {isSelected ? '✓' : r.id}
                            </span>
                          </div>
                        )
                      })}
                    </div>
                  )}

                  {pendingPoints
                    .filter((p) => p.source === 'click')
                    .map((p, idx) => (
                      <div
                        key={p.id}
                        className="pointer-events-none absolute -translate-x-1/2 -translate-y-1/2"
                        style={{ left: `${p.x}px`, top: `${p.y}px` }}
                      >
                        <div
                          className={`flex items-center justify-center rounded-full border-2 border-white font-bold text-white shadow-lg ${
                            p.mode === 'restore' ? 'bg-emerald-600' : 'bg-rose-600'
                          }`}
                          style={{
                            width: `${Math.max(16, Math.round(22 / Math.max(zoom, 0.2)))}px`,
                            height: `${Math.max(16, Math.round(22 / Math.max(zoom, 0.2)))}px`,
                            fontSize: `${Math.max(9, Math.round(11 / Math.max(zoom, 0.2)))}px`,
                          }}
                        >
                          {p.mode === 'restore' ? `+${idx + 1}` : idx + 1}
                        </div>
                      </div>
                    ))}
                </div>
              )}

              {viewMode === 'split' && sourceUrl && currentUrl && (
                <div
                  className="relative max-h-[90%] max-w-[92%] cursor-ew-resize overflow-hidden rounded-xl shadow-2xl ring-1 ring-black/10"
                  onPointerDown={(e) => {
                    isSplittingRef.current = true
                    handleSplitPointer(e)
                  }}
                  onPointerMove={(e) => {
                    if (isSplittingRef.current) handleSplitPointer(e)
                  }}
                  onPointerUp={() => {
                    isSplittingRef.current = false
                  }}
                  onPointerLeave={() => {
                    isSplittingRef.current = false
                  }}
                >
                  <img
                    src={currentUrl}
                    alt="After removal"
                    draggable={false}
                    className="block max-h-[430px] w-auto sm:max-h-[500px]"
                  />
                  <div className="absolute inset-y-0 left-0 overflow-hidden" style={{ width: `${splitPos}%` }}>
                    <img
                      src={sourceUrl}
                      alt="Original"
                      draggable={false}
                      className="block h-full max-h-[430px] max-w-none sm:max-h-[500px]"
                    />
                  </div>
                  <div
                    className="pointer-events-none absolute inset-y-0 w-0.5 bg-white shadow-[0_0_8px_rgba(0,0,0,0.6)]"
                    style={{ left: `${splitPos}%` }}
                  >
                    <div className="absolute left-1/2 top-1/2 flex h-8 w-8 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full bg-white text-xs font-bold text-navy-800 shadow-lg">
                      ⇆
                    </div>
                  </div>
                  <span className="pointer-events-none absolute left-3 top-3 rounded-full bg-black/60 px-2.5 py-1 text-[10px] font-bold uppercase text-white">
                    Before
                  </span>
                  <span className="pointer-events-none absolute right-3 top-3 rounded-full bg-brand-600/90 px-2.5 py-1 text-[10px] font-bold uppercase text-white">
                    After
                  </span>
                </div>
              )}

              {viewMode === 'original' && sourceUrl && (
                <img
                  src={sourceUrl}
                  alt="Original upload"
                  className="max-h-[90%] max-w-[92%] rounded-xl object-contain shadow-xl"
                />
              )}

              {viewMode === 'edit' && isBrushTool && !spacePressed && cursorInfo.visible && (
                <div
                  className={`pointer-events-none absolute rounded-full border-2 shadow ${
                    activeTool === 'brush-erase'
                      ? 'border-rose-500 bg-rose-500/15'
                      : 'border-emerald-500 bg-emerald-500/15'
                  }`}
                  style={{
                    left: `${cursorInfo.x}px`,
                    top: `${cursorInfo.y}px`,
                    width: `${Math.max(6, brushSize * zoom)}px`,
                    height: `${Math.max(6, brushSize * zoom)}px`,
                    transform: 'translate(-50%, -50%)',
                  }}
                />
              )}

              {applyingMagic && (
                <div className="absolute inset-0 z-30 flex items-center justify-center bg-slate-900/40 backdrop-blur-[2px]">
                  <div className="flex items-center gap-3 rounded-2xl bg-white px-5 py-3.5 text-sm font-semibold text-navy-900 shadow-xl dark:bg-navy-900 dark:text-white">
                    <Loader2 className="h-5 w-5 animate-spin text-brand-600" />
                    Applying precision OpenCV edit...
                  </div>
                </div>
              )}

              <div className="pointer-events-none absolute bottom-3 left-1/2 -translate-x-1/2 whitespace-nowrap rounded-full bg-navy-950/75 px-3.5 py-1 text-[11px] font-medium text-white backdrop-blur">
                {viewMode === 'split'
                  ? 'Drag divider to compare Before & After'
                  : viewMode === 'original'
                  ? 'Original image preview'
                  : activeTool === 'eyedropper'
                  ? 'Click any background color pixel to remove matching regions'
                  : activeTool === 'magic-restore'
                  ? 'Click accidentally removed strokes to restore original pixels'
                  : activeTool === 'eraser'
                  ? instantApply
                    ? 'Click unwanted background to erase instantly'
                    : 'Click regions to queue pins, then Apply'
                  : activeTool === 'brush-erase'
                  ? 'Drag to erase · Scroll to zoom · Space+drag to pan'
                  : activeTool === 'brush-restore'
                  ? 'Drag to restore original ink & pixels · Scroll to zoom'
                  : 'Drag to pan · Scroll to zoom'}
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-200/80 bg-slate-50/70 px-4 py-3 text-xs dark:border-slate-800 dark:bg-navy-950/60">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-semibold text-slate-500 dark:text-slate-400">Preview BG:</span>
                {PREVIEW_BACKDROPS.map((b) => (
                  <button
                    key={b.id}
                    type="button"
                    onClick={() => setPreviewBg(b.id)}
                    title={b.label}
                    className={`h-6 w-6 rounded-md border transition ${
                      b.id === 'checker' ? 'checker-bg' : ''
                    } ${
                      previewBg === b.id
                        ? 'scale-110 border-brand-600 ring-2 ring-brand-500/40'
                        : 'border-slate-300 dark:border-slate-600'
                    }`}
                    style={b.color ? { backgroundColor: b.color } : undefined}
                  />
                ))}
                <input
                  type="color"
                  value={customPreviewColor}
                  onChange={(e) => {
                    setCustomPreviewColor(e.target.value)
                    setPreviewBg('custom')
                  }}
                  title="Custom preview backdrop color"
                  className="h-6 w-7 cursor-pointer rounded border border-slate-300 p-0 dark:border-slate-600"
                />
              </div>

              <div className="flex flex-wrap items-center gap-3 text-[11px] text-slate-500 dark:text-slate-400">
                <span>
                  <strong className="text-slate-800 dark:text-slate-100">{imgDims.w}×{imgDims.h}</strong> px
                </span>
                <span>
                  Transparent: <strong className="text-emerald-600 dark:text-emerald-400">{meta.alphaCoverage}%</strong>
                </span>
                {currentBlob && <span>{formatBytes(currentBlob.size)}</span>}
              </div>
            </div>
          </div>

          <div className="space-y-4">
            <div className="card-surface space-y-4 p-4">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2 text-sm font-bold text-slate-900 dark:text-white">
                  {activeTool === 'magic-restore' ? (
                    <Sparkles className="h-4 w-4 text-emerald-600" />
                  ) : (
                    <MousePointerClick className="h-4 w-4 text-brand-600" />
                  )}
                  {activeTool === 'magic-restore' ? 'Magic Restore' : 'Magic Eraser'}
                </div>
                <span className="rounded-full bg-brand-50 px-2 py-0.5 text-[10px] font-bold text-brand-700 dark:bg-brand-500/20 dark:text-brand-300">
                  LAB FloodFill
                </span>
              </div>

              <div className="space-y-3">
                <div>
                  <div className="flex justify-between text-[11px] font-semibold text-slate-600 dark:text-slate-300">
                    <span>Color Tolerance</span>
                    <span className="font-mono">{eraserTolerance}</span>
                  </div>
                  <input
                    type="range"
                    min={1}
                    max={100}
                    value={eraserTolerance}
                    onChange={(e) => setEraserTolerance(Number(e.target.value))}
                    className="mt-1 h-2 w-full cursor-pointer appearance-none rounded-lg bg-slate-200 accent-brand-600 dark:bg-slate-700"
                  />
                </div>

                <div>
                  <div className="flex justify-between text-[11px] font-semibold text-slate-600 dark:text-slate-300">
                    <span>Edge Refinement / Feather</span>
                    <span className="font-mono">{edgeFeather} px</span>
                  </div>
                  <input
                    type="range"
                    min={0}
                    max={4}
                    value={edgeFeather}
                    onChange={(e) => setEdgeFeather(Number(e.target.value))}
                    className="mt-1 h-2 w-full cursor-pointer appearance-none rounded-lg bg-slate-200 accent-brand-600 dark:bg-slate-700"
                  />
                </div>

                <label className="flex cursor-pointer items-center gap-2 text-xs text-slate-600 dark:text-slate-300">
                  <input
                    type="checkbox"
                    checked={contiguous}
                    onChange={(e) => setContiguous(e.target.checked)}
                    className="h-4 w-4 rounded text-brand-600"
                  />
                  Connected region only
                </label>

                <label className="flex cursor-pointer items-center gap-2 text-xs text-slate-600 dark:text-slate-300">
                  <input
                    type="checkbox"
                    checked={instantApply}
                    onChange={(e) => setInstantApply(e.target.checked)}
                    className="h-4 w-4 rounded text-brand-600"
                  />
                  Instant apply on click
                </label>
              </div>

              {pendingPoints.length > 0 && (
                <div className="space-y-2 rounded-xl border border-rose-200 bg-rose-50/70 p-3 dark:border-rose-500/30 dark:bg-rose-500/10">
                  <div className="flex items-center justify-between text-xs font-bold text-rose-700 dark:text-rose-300">
                    <span>{pendingPoints.length} Selection{pendingPoints.length === 1 ? '' : 's'} Queued</span>
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() => setPendingPoints((p) => p.slice(0, -1))}
                        className="text-[11px] font-semibold hover:underline"
                      >
                        Undo
                      </button>
                      <button
                        type="button"
                        onClick={() => setPendingPoints([])}
                        className="text-[11px] font-semibold hover:underline"
                      >
                        Clear
                      </button>
                    </div>
                  </div>
                  <div className="max-h-24 space-y-1 overflow-y-auto">
                    {pendingPoints.map((p) => (
                      <div key={p.id} className="flex items-center justify-between text-[11px] text-slate-700 dark:text-slate-200">
                        <span className="font-mono">
                          <span className={p.mode === 'restore' ? 'font-bold text-emerald-600' : 'font-bold text-rose-600'}>
                            {p.mode === 'restore' ? 'RESTORE' : 'ERASE'}
                          </span>{' '}
                          {p.source === 'interior' ? `#${p.regionId}` : `(${p.x},${p.y})`}
                        </span>
                        <button
                          type="button"
                          onClick={() => setPendingPoints((prev) => prev.filter((item) => item.id !== p.id))}
                          className="text-slate-400 hover:text-rose-600"
                        >
                          <X className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    ))}
                  </div>
                  <button
                    type="button"
                    onClick={() => applyMagicPoints(pendingPoints)}
                    disabled={applyingMagic}
                    className="btn-primary w-full py-2 text-xs"
                  >
                    <Sparkles className="h-3.5 w-3.5" />
                    Apply Edits ({pendingPoints.length})
                  </button>
                </div>
              )}
            </div>

            <div className="card-surface space-y-3 p-4">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2 text-sm font-bold text-slate-900 dark:text-white">
                  <ScanSearch className="h-4 w-4 text-purple-600" />
                  Enclosed Regions
                </div>
                {detectedRegions.length > 0 && (
                  <button
                    type="button"
                    onClick={() => setShowRegionOverlays((s) => !s)}
                    className="text-[11px] font-semibold text-brand-600 hover:underline dark:text-brand-400"
                  >
                    {showRegionOverlays ? 'Hide' : 'Show'}
                  </button>
                )}
              </div>

              <p className="text-[11px] leading-relaxed text-slate-500 dark:text-slate-400">
                Inspect trapped white/paper areas inside circular seals, stamps & letters and choose which to remove.
              </p>

              <div>
                <div className="flex justify-between text-[11px] font-semibold text-slate-600 dark:text-slate-300">
                  <span>Sensitivity</span>
                  <span className="font-mono">{detectTolerance}</span>
                </div>
                <input
                  type="range"
                  min={10}
                  max={85}
                  value={detectTolerance}
                  onChange={(e) => setDetectTolerance(Number(e.target.value))}
                  className="mt-1 h-2 w-full cursor-pointer appearance-none rounded-lg bg-slate-200 accent-purple-600 dark:bg-slate-700"
                />
              </div>

              <button
                type="button"
                onClick={handleDetectInterior}
                disabled={detecting}
                className="btn-secondary w-full py-2 text-xs font-semibold"
              >
                {detecting ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <ScanSearch className="h-3.5 w-3.5" />}
                {detecting ? 'Scanning...' : 'Detect Enclosed Regions'}
              </button>

              {detectedRegions.length > 0 && (
                <div className="space-y-2">
                  <div className="flex items-center justify-between text-[11px]">
                    <span className="font-semibold text-slate-500">
                      {detectedRegions.length} candidate{detectedRegions.length === 1 ? '' : 's'}
                    </span>
                    <button
                      type="button"
                      onClick={handleSelectAllRegions}
                      className="font-semibold text-brand-600 hover:underline dark:text-brand-400"
                    >
                      Select all
                    </button>
                  </div>
                  <div className="max-h-44 space-y-1.5 overflow-y-auto pr-1">
                    {detectedRegions.map((r) => {
                      const selected = selectedRegionIds.has(r.id)
                      return (
                        <button
                          key={r.id}
                          type="button"
                          onClick={() => toggleInteriorRegion(r)}
                          onMouseEnter={() => setHoveredRegionId(r.id)}
                          onMouseLeave={() => setHoveredRegionId(null)}
                          className={`flex w-full items-center justify-between gap-2 rounded-xl border px-2.5 py-2 text-left text-[11px] transition ${
                            selected
                              ? 'border-rose-400 bg-rose-50 dark:border-rose-500/50 dark:bg-rose-500/15'
                              : 'border-slate-200 hover:border-brand-300 dark:border-slate-700 dark:hover:border-brand-500/50'
                          }`}
                        >
                          <div className="flex items-center gap-2">
                            <span
                              className="h-4 w-4 shrink-0 rounded border border-slate-300"
                              style={{ backgroundColor: r.mean_color }}
                            />
                            <div>
                              <div className="font-bold text-slate-800 dark:text-slate-100">Region #{r.id}</div>
                              <div className="text-[10px] text-slate-400">
                                {r.area_percent}% area · {r.color_match_score}% match
                              </div>
                            </div>
                          </div>
                          {selected && <Check className="h-4 w-4 shrink-0 text-rose-600" />}
                        </button>
                      )
                    })}
                  </div>
                </div>
              )}
            </div>

            {isBrushTool && (
              <div className="card-surface space-y-3 p-4">
                <div className="flex items-center gap-2 text-sm font-bold text-slate-900 dark:text-white">
                  {activeTool === 'brush-erase' ? (
                    <Eraser className="h-4 w-4 text-rose-500" />
                  ) : (
                    <Paintbrush className="h-4 w-4 text-emerald-500" />
                  )}
                  {activeTool === 'brush-erase' ? 'Erase Brush' : 'Restore Brush'}
                </div>
                <div>
                  <div className="flex justify-between text-[11px] font-semibold text-slate-600 dark:text-slate-300">
                    <span>Brush Size</span>
                    <span className="font-mono">{brushSize} px</span>
                  </div>
                  <input
                    type="range"
                    min={4}
                    max={140}
                    value={brushSize}
                    onChange={(e) => setBrushSize(Number(e.target.value))}
                    className="mt-1 h-2 w-full cursor-pointer appearance-none rounded-lg bg-slate-200 accent-brand-600 dark:bg-slate-700"
                  />
                </div>
                {activeTool === 'brush-erase' && (
                  <div>
                    <div className="flex justify-between text-[11px] font-semibold text-slate-600 dark:text-slate-300">
                      <span>Hardness</span>
                      <span className="font-mono">{brushHardness}%</span>
                    </div>
                    <input
                      type="range"
                      min={10}
                      max={100}
                      value={brushHardness}
                      onChange={(e) => setBrushHardness(Number(e.target.value))}
                      className="mt-1 h-2 w-full cursor-pointer appearance-none rounded-lg bg-slate-200 accent-brand-600 dark:bg-slate-700"
                    />
                  </div>
                )}
              </div>
            )}

            <div className="card-surface space-y-3 p-4">
              <div>
                <label className="label-text">Export Background</label>
                <div className="flex items-center gap-2">
                  <select
                    value={exportBg === 'transparent' ? 'transparent' : 'solid'}
                    onChange={(e) => setExportBg(e.target.value === 'transparent' ? 'transparent' : '#ffffff')}
                    className="input-field py-2 text-xs"
                  >
                    <option value="transparent">Transparent PNG</option>
                    <option value="solid">Solid Color Fill</option>
                  </select>
                  {exportBg !== 'transparent' && (
                    <input
                      type="color"
                      value={exportBg}
                      onChange={(e) => setExportBg(e.target.value)}
                      className="h-9 w-10 shrink-0 cursor-pointer rounded-lg border border-slate-200 p-0.5 dark:border-slate-700"
                    />
                  )}
                </div>
              </div>

              <button type="button" onClick={handleDownload} className="btn-primary w-full">
                <Download className="h-4 w-4" />
                Download {exportBg === 'transparent' ? 'Transparent PNG' : 'PNG'}
              </button>

              <div className="grid grid-cols-2 gap-2">
                <button
                  type="button"
                  onClick={handleResetToAi}
                  disabled={!aiBaseBlob || historyIndex === 0}
                  className="btn-secondary py-2 text-xs"
                >
                  <RotateCcw className="h-3.5 w-3.5" />
                  Reset Edits
                </button>
                <button
                  type="button"
                  onClick={handleFullReset}
                  className="btn-secondary py-2 text-xs text-rose-600 hover:border-rose-300 dark:text-rose-400"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  New Image
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
