import { useEffect, useState } from 'react'
import { requestJson, isRecord } from './api'
import { AddDatasetForm } from './components/AddDatasetForm'
import { DatasetCard, type Dataset } from './components/DatasetCard'
import { Header } from './components/Header'
import './App.css'

const placeholderCover =
  'https://images.unsplash.com/photo-1500530855697-b586d89ba3ee?w=600&auto=format&fit=crop'

const parseDatasets = (value: unknown): Dataset[] => {
  if (!Array.isArray(value)) {
    throw new Error('The datasets endpoint returned an invalid response.')
  }

  return value.map((item) => {
    if (!isRecord(item) || typeof item.uid !== 'string') {
      throw new Error('A dataset record is missing its UID.')
    }

    const name =
      typeof item.db_name === 'string'
        ? item.db_name
        : typeof item.name === 'string'
          ? item.name
          : null
    if (!name) {
      throw new Error(`Dataset ${item.uid} is missing its name.`)
    }

    return {
      id: item.uid,
      name,
      coverImage: placeholderCover,
      peopleCount:
        typeof item.faces === 'number' ? item.faces : 0,
      imagesCount: typeof item.images === 'number' ? item.images : 0,
    }
  })
}

const fetchDatasets = async (signal?: AbortSignal) =>
  parseDatasets(await requestJson('/datasets', { signal }))

function App() {
  const [datasets, setDatasets] = useState<Dataset[]>([])
  const [isLoadingDatasets, setIsLoadingDatasets] = useState(true)
  const [pageError, setPageError] = useState<string | null>(null)
  const [isDrawerOpen, setIsDrawerOpen] = useState(false)

  useEffect(() => {
    const controller = new AbortController()

    const loadDatasets = async () => {
      try {
        const data = await fetchDatasets(controller.signal)

        if (controller.signal.aborted) return

        setDatasets(data)
        console.log(data)

      } catch (error: unknown) {
        if (controller.signal.aborted) return

        setPageError(
          error instanceof Error ? error.message : 'Unable to load datasets.',
        )
      } finally {
        if (!controller.signal.aborted) {
          setIsLoadingDatasets(false)
        }
      }
    }

    loadDatasets()

    return () => controller.abort()
  }, [])
  const handleDatasetProcessed = async () => {
    setDatasets(await fetchDatasets())
    setPageError(null)
  }

  return (
    <div className="app-shell">
      <Header />

      <main className="page-content">
        <div className="section-heading">
          <div>
            <span className="eyebrow">YOUR COLLECTIONS</span>
            <h2>
              Datasets <span className="dataset-total">{datasets.length}</span>
            </h2>
          </div>
          <p>All your moments, together in one place.</p>
        </div>

        {isLoadingDatasets && (
          <p className="page-feedback" role="status">
            Loading datasets...
          </p>
        )}
        {pageError && (
          <p className="page-feedback page-feedback--error" role="alert">
            {pageError}
          </p>
        )}

        <div className={`workspace${isDrawerOpen ? ' workspace--drawer-open' : ''}`}>
          <section className="dataset-grid" aria-label="Datasets">
            {datasets.map((dataset) => (
              <DatasetCard key={dataset.id} dataset={dataset} />
            ))}
            {!isLoadingDatasets && !pageError && datasets.length === 0 && (
              <p className="page-feedback">
                No datasets yet. Add one to get started.
              </p>
            )}
          </section>

          <AddDatasetForm
            onDatasetProcessed={handleDatasetProcessed}
            onDrawerOpenChange={setIsDrawerOpen}
          />
        </div>
      </main>
    </div>
  )
}

export default App
