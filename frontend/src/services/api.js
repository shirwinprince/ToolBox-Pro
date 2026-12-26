import axios from 'axios'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '/api'

export const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 180000, // 3 minutes for heavy tasks like rembg / PDF conversion
})

export function extractErrorMessage(error) {
  if (!error) return 'An unexpected error occurred.'
  const resp = error.response
  if (resp?.data) {
    // When responseType is 'blob', FastAPI JSON errors come back as a Blob
    if (typeof resp.data === 'object' && !(resp.data instanceof Blob) && resp.data.detail) {
      return typeof resp.data.detail === 'string'
        ? resp.data.detail
        : JSON.stringify(resp.data.detail)
    }
    if (typeof resp.data === 'string') {
      try {
        const parsed = JSON.parse(resp.data)
        if (parsed.detail) return parsed.detail
      } catch {
        return resp.data
      }
    }
  }
  if (error.code === 'ECONNABORTED') {
    return 'Request timed out. Try a smaller file or lower quality setting.'
  }
  if (error.message === 'Network Error') {
    return 'Cannot reach the ToolBox Pro backend API. Make sure the FastAPI server is running on port 8000.'
  }
  return error.message || 'Processing failed. Please check your input and try again.'
}

export async function parseBlobError(error) {
  if (error?.response?.data instanceof Blob) {
    try {
      const text = await error.response.data.text()
      const json = JSON.parse(text)
      if (json.detail) return json.detail
    } catch {
      // fall through
    }
  }
  return extractErrorMessage(error)
}

function getFilenameFromHeaders(headers, fallback = 'download') {
  const custom = headers?.['x-filename']
  if (custom) return custom
  const cd = headers?.['content-disposition'] || ''
  const utf8Match = cd.match(/filename\*=UTF-8''([^;]+)/i)
  if (utf8Match?.[1]) {
    try {
      return decodeURIComponent(utf8Match[1])
    } catch {
      return utf8Match[1]
    }
  }
  const simpleMatch = cd.match(/filename="?([^";]+)"?/i)
  if (simpleMatch?.[1]) return simpleMatch[1]
  return fallback
}

export async function postForFile(endpoint, formDataOrJson, options = {}) {
  const {
    onUploadProgress,
    onProcessingStart,
    isJson = false,
    fallbackName = 'output',
  } = options

  try {
    const response = await api.post(endpoint, formDataOrJson, {
      responseType: 'blob',
      headers: isJson ? { 'Content-Type': 'application/json' } : undefined,
      onUploadProgress: (evt) => {
        if (evt.total) {
          const pct = Math.round((evt.loaded * 100) / evt.total)
          onUploadProgress?.(pct)
          if (pct >= 100) onProcessingStart?.()
        }
      },
    })

    const blob = response.data
    const filename = getFilenameFromHeaders(response.headers, fallbackName)
    const contentType = response.headers['content-type'] || blob.type || 'application/octet-stream'
    const typedBlob = new Blob([blob], { type: contentType })
    const url = URL.createObjectURL(typedBlob)

    return {
      blob: typedBlob,
      url,
      filename,
      contentType,
      size: typedBlob.size,
      headers: response.headers,
    }
  } catch (err) {
    const msg = await parseBlobError(err)
    throw new Error(msg)
  }
}

export async function postForJson(endpoint, payload, options = {}) {
  const { onUploadProgress, onProcessingStart, isForm = false } = options
  try {
    const response = await api.post(endpoint, payload, {
      headers: isForm ? undefined : { 'Content-Type': 'application/json' },
      onUploadProgress: (evt) => {
        if (evt.total) {
          const pct = Math.round((evt.loaded * 100) / evt.total)
          onUploadProgress?.(pct)
          if (pct >= 100) onProcessingStart?.()
        }
      },
    })
    return response.data
  } catch (err) {
    throw new Error(extractErrorMessage(err))
  }
}

export async function checkHealth() {
  const { data } = await api.get('/health', { timeout: 5000 })
  return data
}

export function formatBytes(bytes, decimals = 2) {
  if (!bytes || bytes === 0) return '0 B'
  const k = 1024
  const dm = decimals < 0 ? 0 : decimals
  const sizes = ['B', 'KB', 'MB', 'GB', 'TB']
  const i = Math.floor(Math.log(bytes) / Math.log(k))
  return `${parseFloat((bytes / Math.pow(k, i)).toFixed(dm))} ${sizes[i]}`
}
