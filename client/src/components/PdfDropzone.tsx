import { useCallback, useState } from "react"
import { useDropzone } from "react-dropzone"
import { uploadPdf } from "../services/api"
import type { Document } from "../types"

interface Props {
  onUploadSuccess: (doc: Document) => void
  variant?: "compact" | "hero"
}

function UploadIcon({ size }: { size: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
      <polyline points="17 8 12 3 7 8" />
      <line x1="12" y1="3" x2="12" y2="15" />
    </svg>
  )
}

export function PdfDropzone({ onUploadSuccess, variant = "compact" }: Props) {
  const [uploading, setUploading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const onDrop = useCallback(
    async (acceptedFiles: File[]) => {
      const file = acceptedFiles[0]
      if (!file) return
      setUploading(true)
      setError(null)
      try {
        const doc = await uploadPdf(file)
        onUploadSuccess(doc)
      } catch (err) {
        setError(err instanceof Error ? err.message : "Upload failed")
      } finally {
        setUploading(false)
      }
    },
    [onUploadSuccess]
  )

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: { "application/pdf": [".pdf"] },
    multiple: false,
    disabled: uploading,
  })

  const icon = uploading
    ? <span className="spinner" aria-hidden="true" />
    : <UploadIcon size={variant === "hero" ? 22 : 16} />

  return (
    <div
      {...getRootProps()}
      className={`dropzone dropzone--${variant} ${isDragActive ? "dropzone--active" : ""} ${uploading ? "dropzone--uploading" : ""}`}
    >
      <input {...getInputProps()} />
      {variant === "hero" ? (
        <>
          <span className="dropzone__icon">{icon}</span>
          <span className="dropzone__title">
            {uploading ? "Uploading and indexing…" : isDragActive ? "Drop your PDF here" : "Drop a PDF here, or click to browse"}
          </span>
          <span className="dropzone__hint">PDF files only</span>
        </>
      ) : (
        <>
          {icon}
          <span className="dropzone__label">
            {uploading ? "Uploading…" : isDragActive ? "Drop PDF" : "Upload PDF"}
          </span>
        </>
      )}
      {error && <span className="dropzone__error" role="alert">{error}</span>}
    </div>
  )
}
