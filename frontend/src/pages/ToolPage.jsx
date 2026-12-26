import { useEffect } from 'react'
import { Link, useParams } from 'react-router-dom'
import { TOOL_MAP } from '../data/tools'
import EmptyState from '../components/EmptyState'

import {
  BackgroundRemoverTool,
  ImageCompressorTool,
  ImageConverterTool,
  ImageCropperTool,
  ImageResizerTool,
  ImageRotatorTool,
  ImagesToPdfTool,
} from '../tools/ImageTools'
import {
  CompressPdfTool,
  ExtractPdfPagesTool,
  MergePdfTool,
  PdfToExcelTool,
  PdfToImagesTool,
  PdfToWordTool,
  RotatePdfTool,
  SplitPdfTool,
} from '../tools/PdfTools'
import {
  ExcelToPdfTool,
  PptToPdfTool,
  TxtToPdfTool,
  WordToPdfTool,
} from '../tools/DocumentTools'
import {
  BarcodeTool,
  Base64DecoderTool,
  Base64EncoderTool,
  FileSizeCheckerTool,
  JsonFormatterTool,
  QrCodeTool,
  ZipCreatorTool,
  ZipExtractorTool,
} from '../tools/FileTools'
import {
  CaseConverterTool,
  CharacterCounterTool,
  LoremIpsumTool,
  RemoveDuplicatesTool,
  TextCleanerTool,
  TextComparisonTool,
  WordCounterTool,
} from '../tools/TextTools'
import {
  AgeCalculatorTool,
  DateCalculatorTool,
  GstCalculatorTool,
  PasswordGeneratorTool,
  PercentageCalculatorTool,
  UnitConverterTool,
} from '../tools/ProductivityTools'

const TOOL_COMPONENTS = {
  // Image
  'background-remover': BackgroundRemoverTool,
  'image-compressor': ImageCompressorTool,
  'image-converter': ImageConverterTool,
  'image-resizer': ImageResizerTool,
  'image-cropper': ImageCropperTool,
  'image-rotator': ImageRotatorTool,
  'image-to-pdf': ImagesToPdfTool,

  // PDF
  'merge-pdf': MergePdfTool,
  'split-pdf': SplitPdfTool,
  'compress-pdf': CompressPdfTool,
  'rotate-pdf': RotatePdfTool,
  'pdf-to-images': (props) => <PdfToImagesTool {...props} defaultFormat="png" endpoint="/pdf/to-images" />,
  'images-to-pdf': ImagesToPdfTool,
  'extract-pdf-pages': ExtractPdfPagesTool,
  'pdf-to-word': (props) => <PdfToWordTool {...props} endpoint="/pdf/to-word" />,
  'pdf-to-excel': (props) => <PdfToExcelTool {...props} endpoint="/pdf/to-excel" />,

  // Document
  'word-to-pdf': WordToPdfTool,
  'excel-to-pdf': ExcelToPdfTool,
  'ppt-to-pdf': PptToPdfTool,
  'doc-pdf-to-word': (props) => <PdfToWordTool {...props} endpoint="/documents/pdf-to-word" />,
  'doc-pdf-to-excel': (props) => <PdfToExcelTool {...props} endpoint="/documents/pdf-to-excel" />,
  'txt-to-pdf': TxtToPdfTool,
  'pdf-to-jpg': (props) => <PdfToImagesTool {...props} defaultFormat="jpeg" endpoint="/documents/pdf-to-jpg" />,

  // File
  'zip-creator': ZipCreatorTool,
  'zip-extractor': ZipExtractorTool,
  'file-size-checker': FileSizeCheckerTool,
  'qr-code-generator': QrCodeTool,
  'barcode-generator': BarcodeTool,
  'json-formatter': JsonFormatterTool,
  'base64-encoder': Base64EncoderTool,
  'base64-decoder': Base64DecoderTool,

  // Text
  'word-counter': WordCounterTool,
  'character-counter': CharacterCounterTool,
  'case-converter': CaseConverterTool,
  'text-comparison': TextComparisonTool,
  'remove-duplicate-lines': RemoveDuplicatesTool,
  'text-cleaner': TextCleanerTool,
  'lorem-ipsum': LoremIpsumTool,

  // Productivity
  'password-generator': PasswordGeneratorTool,
  'age-calculator': AgeCalculatorTool,
  'date-calculator': DateCalculatorTool,
  'percentage-calculator': PercentageCalculatorTool,
  'gst-calculator': GstCalculatorTool,
  'unit-converter': UnitConverterTool,
}

export default function ToolPage({ onRecordUse }) {
  const { toolId } = useParams()
  const tool = TOOL_MAP[toolId]
  const Component = TOOL_COMPONENTS[toolId]

  useEffect(() => {
    if (tool) {
      onRecordUse?.(tool.id)
      document.title = `${tool.name} — ToolBox Pro`
    }
    return () => {
      document.title = 'ToolBox Pro — All-in-One Online Utility Platform'
    }
  }, [tool, onRecordUse])

  if (!tool || !Component) {
    return (
      <EmptyState
        title="Tool not found"
        description={`We couldn't find a tool with ID "${toolId}".`}
        action={
          <Link to="/" className="btn-primary">
            Back to Dashboard
          </Link>
        }
      />
    )
  }

  return <Component tool={tool} />
}
