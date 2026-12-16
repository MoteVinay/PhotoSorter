import { useState, type ChangeEvent, type FormEvent } from 'react'
import { isRecord, requestJson } from '../api'

type AddMode = 'device' | 'upload'
type ProcessingState = 'queued' | 'running' | 'completed' | 'failed'

type UploadAccepted = {
  status_url: string
}

type ProcessingStatus = {
  status: ProcessingState
  error?: string | null
}

type AddDatasetFormProps = {
  onDatasetProcessed: () => Promise<void>
  onDrawerOpenChange: (isOpen: boolean) => void
}

const PROCESSING_POLL_INTERVAL_MS = 1500

const isProcessingState = (value: unknown): value is ProcessingState =>
  value === 'queued'
  || value === 'running'
  || value === 'completed'
  || value === 'failed'

const parseUploadAccepted = (value: unknown): UploadAccepted => {
  if (
    !isRecord(value)
    || typeof value.status_url !== 'string'
    || !value.status_url.startsWith('/datasets/')
  ) {
    throw new Error('The upload endpoint returned an invalid response.')
  }

  return { status_url: value.status_url }
}

const parseProcessingStatus = (value: unknown): ProcessingStatus => {
  if (!isRecord(value) || !isProcessingState(value.status)) {
    throw new Error('The status endpoint returned an invalid response.')
  }

  return {
    status: value.status,
    error: typeof value.error === 'string' ? value.error : null,
  }
}

const waitForNextPoll = () =>
  new Promise<void>((resolve) => {
    setTimeout(resolve, PROCESSING_POLL_INTERVAL_MS)
  })

export const AddDatasetForm = ({
  onDatasetProcessed,
  onDrawerOpenChange,
}: AddDatasetFormProps) => {
  const [isOpen, setIsOpen] = useState(false)
  const [mode, setMode] = useState<AddMode>('device')
  const [devicePath, setDevicePath] = useState('')
  const [datasetName, setDatasetName] = useState('')
  const [selectedFile, setSelectedFile] = useState<File | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [submissionMessage, setSubmissionMessage] = useState<string | null>(null)
  const [submissionError, setSubmissionError] = useState(false)

  const isZipSelected = selectedFile?.name.toLowerCase().endsWith('.zip') ?? false
  const canSubmit =
    datasetName.trim().length > 0
    && !isSubmitting
    && (mode === 'device' ? devicePath.trim().length > 0 : isZipSelected)

  const resetForm = () => {
    setMode('device')
    setDevicePath('')
    setDatasetName('')
    setSelectedFile(null)
  }

  const handleToggleDrawer = () => {
    if (isSubmitting) return

    if (isOpen) {
      resetForm()
      setSubmissionMessage(null)
      setSubmissionError(false)
    }

    const nextIsOpen = !isOpen
    setIsOpen(nextIsOpen)
    onDrawerOpenChange(nextIsOpen)
  }

  const handleFileChange = (event: ChangeEvent<HTMLInputElement>) => {
    setSelectedFile(event.currentTarget.files?.[0] ?? null)
  }

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (!canSubmit) return

    const formData = new FormData()
    formData.append('dataset_name', datasetName.trim())
    if (mode === 'device') {
      formData.append('dataset_path', devicePath.trim())
    } else if (selectedFile) {
      formData.append('file', selectedFile)
    }

    setSubmissionError(false)
    setSubmissionMessage('Uploading dataset...')
    setIsSubmitting(true)
    let processingCompleted = false

    try {
      const upload = parseUploadAccepted(
        await requestJson('/upload', {
          method: 'POST',
          body: formData,
        }),
      )

      setSubmissionMessage('Upload received. Waiting for processing...')
      let status = parseProcessingStatus(
        await requestJson(upload.status_url),
      )

      while (status.status !== 'completed') {
        if (status.status === 'failed') {
          throw new Error(status.error || 'Dataset processing failed.')
        }

        setSubmissionMessage(
          status.status === 'running'
            ? 'Dataset is processing...'
            : 'Dataset is queued for processing...',
        )
        await waitForNextPoll()
        status = parseProcessingStatus(
          await requestJson(upload.status_url),
        )
      }

      processingCompleted = true
      setSubmissionMessage('Processing complete. Refreshing datasets...')
      await onDatasetProcessed()
      resetForm()
      setSubmissionMessage('Processing complete. Dataset list updated.')
    } catch (error) {
      const message =
        error instanceof Error ? error.message : 'Dataset submission failed.'
      setSubmissionError(true)
      setSubmissionMessage(
        processingCompleted
          ? `Processing completed, but refreshing datasets failed: ${message}`
          : message,
      )
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <>
      <aside
        className={`drawer-slot${isOpen ? ' drawer-slot--open' : ''}`}
        aria-hidden={!isOpen}
        inert={!isOpen}
      >
        <section className="drawer-panel" aria-labelledby="drawer-title">
          <div className="drawer-heading">
            <div>
              <span className="eyebrow">ADD TO LIBRARY</span>
              <h2 id="drawer-title">New dataset</h2>
            </div>
            <span className="drawer-sparkle" aria-hidden="true">✦</span>
          </div>

          <div className="mode-tabs" role="tablist" aria-label="Dataset source">
            <button
              className={`mode-tab${mode === 'device' ? ' mode-tab--active' : ''}`}
              type="button"
              role="tab"
              aria-selected={mode === 'device'}
              disabled={isSubmitting}
              onClick={() => setMode('device')}
            >
              On device
            </button>
            <span className="tab-divider" aria-hidden="true" />
            <button
              className={`mode-tab${mode === 'upload' ? ' mode-tab--active' : ''}`}
              type="button"
              role="tab"
              aria-selected={mode === 'upload'}
              disabled={isSubmitting}
              onClick={() => setMode('upload')}
            >
              Upload
            </button>
          </div>

          <form className="dataset-form" onSubmit={handleSubmit}>
            {mode === 'device' ? (
              <label className="form-field">
                <span>Path</span>
                <input
                  type="text"
                  value={devicePath}
                  disabled={isSubmitting}
                  onChange={(event) => setDevicePath(event.currentTarget.value)}
                  placeholder="e.g., C:/Photos/Trip"
                  autoComplete="off"
                />
              </label>
            ) : (
              <div className="form-field">
                <span>Upload Zip File</span>
                <label
                  className={`file-picker${selectedFile ? ' file-picker--selected' : ''}`}
                >
                  <input
                    key={isOpen ? 'open' : 'closed'}
                    type="file"
                    accept=".zip,application/zip"
                    disabled={isSubmitting}
                    onChange={handleFileChange}
                    aria-label="Upload a ZIP file"
                  />
                  <span className="file-picker-icon" aria-hidden="true">
                    <svg viewBox="0 0 20 20" fill="none">
                      <path d="M10 13V3m0 0L6.5 6.5M10 3l3.5 3.5M4 12.5v3A1.5 1.5 0 0 0 5.5 17h9a1.5 1.5 0 0 0 1.5-1.5v-3" />
                    </svg>
                  </span>
                  <span className="file-picker-copy">
                    <strong>
                      {selectedFile?.name ?? 'Choose a .zip file'}
                    </strong>
                    <small>
                      {selectedFile ? 'Ready to add' : 'Browse files on your device'}
                    </small>
                  </span>
                  <span className="browse-label">Browse</span>
                </label>
                {selectedFile && !isZipSelected && (
                  <span className="field-hint field-hint--error">
                    Please choose a .zip file.
                  </span>
                )}
              </div>
            )}

            <label className="form-field">
              <span>Dataset Name</span>
              <input
                type="text"
                value={datasetName}
                disabled={isSubmitting}
                onChange={(event) => setDatasetName(event.currentTarget.value)}
                placeholder="Enter dataset name"
                autoComplete="off"
              />
            </label>

            {submissionMessage && (
              <p
                className={`field-hint${submissionError ? ' field-hint--error' : ''}`}
                role={submissionError ? 'alert' : 'status'}
                aria-live={submissionError ? 'assertive' : 'polite'}
              >
                {submissionMessage}
              </p>
            )}

            <button
              className="submit-button"
              type="submit"
              disabled={!canSubmit}
            >
              {isSubmitting ? 'Processing...' : 'Done'}
              <span aria-hidden="true">→</span>
            </button>
          </form>
        </section>
      </aside>

      <button
        className={`fab${isOpen ? ' fab--open' : ''}`}
        type="button"
        disabled={isSubmitting}
        onClick={handleToggleDrawer}
        aria-label={isOpen ? 'Close add dataset form' : 'Add a dataset'}
        aria-expanded={isOpen}
      >
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path d="M12 5v14M5 12h14" />
        </svg>
      </button>
    </>
  )
}
