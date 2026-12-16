import { useEffect, useState } from 'react'
import JSZip from 'jszip'
import {
  ChevronLeft,
  ChevronRight,
  ChevronUp,
  Download,
  Star,
} from 'lucide-react'
import { RowsPhotoAlbum } from 'react-photo-album'
import 'react-photo-album/rows.css'
import { apiUrl, isRecord, requestJson } from '../api'
import type { Dataset } from './DatasetCard'

type DatasetDetails = {
  clusters: string[]
  cluster_ids: number[]
  images: string[]
}

type Person = {
  id: number
  name: string
  avatarUrl: string
}

type DatasetPhoto = {
  id: string
  path: string
  src: string
  width: number
  height: number
  alt: string
}

type Toast = {
  kind: 'success' | 'error'
  message: string
}

const parseStringArray = (value: unknown, field: string): string[] => {
  if (
    !Array.isArray(value) ||
    !value.every((item): item is string => typeof item === 'string')
  ) {
    throw new Error(`The dataset details response has invalid ${field}.`)
  }
  return value
}

const parseClusterIds = (value: unknown): number[] => {
  if (
    !Array.isArray(value) ||
    !value.every(
      (item): item is number =>
        typeof item === 'number' && Number.isInteger(item),
    )
  ) {
    throw new Error('The dataset details response has invalid cluster IDs.')
  }
  return value
}

const parseDatasetDetails = (value: unknown): DatasetDetails => {
  if (!isRecord(value)) {
    throw new Error('The dataset details endpoint returned an invalid response.')
  }

  const clusters = parseStringArray(value.clusters, 'clusters')
  const clusterIds = parseClusterIds(value.cluster_ids)
  const images = parseStringArray(value.images, 'images')
  if (clusters.length !== clusterIds.length) {
    throw new Error('The cluster thumbnails do not match their cluster IDs.')
  }

  return {
    clusters,
    cluster_ids: clusterIds,
    images,
  }
}

const getImageUrl = (datasetId: string, imagePath: string) => {
  const query = new URLSearchParams({ path: imagePath })
  return apiUrl(
    `/datasets/${encodeURIComponent(datasetId)}/image?${query.toString()}`,
  )
}

const getImageName = (imagePath: string, index = 0) =>
  imagePath.split(/[\\/]/).pop() || `photo-${index + 1}`

const safeFileName = (value: string) =>
  value.trim().replace(/[^\w.-]+/g, '-').replace(/^-+|-+$/g, '') || 'photos'

const FavoriteButton = ({
  isFavorite,
  label,
  onClick,
  className = '',
}: {
  isFavorite: boolean
  label: string
  onClick: () => void
  className?: string
}) => (
  <button
    type="button"
    className={`favorite-button${isFavorite ? ' favorite-button--active' : ''} ${className}`}
    aria-label={label}
    aria-pressed={isFavorite}
    onClick={onClick}
  >
    <Star size={16} aria-hidden="true" />
  </button>
)

export const DatasetDetailView = ({ dataset }: { dataset: Dataset }) => {
  const [details, setDetails] = useState<DatasetDetails | null>(null)
  const [isLoadingDetails, setIsLoadingDetails] = useState(true)
  const [detailsError, setDetailsError] = useState<string | null>(null)
  const [selectedClusterId, setSelectedClusterId] = useState<number | null>(
    null,
  )
  const [isCarouselOpen, setIsCarouselOpen] = useState(false)
  const [selectedPhotoPaths, setSelectedPhotoPaths] = useState<string[]>([])
  const [isLoadingPersonPhotos, setIsLoadingPersonPhotos] = useState(false)
  const [personPhotosError, setPersonPhotosError] = useState<string | null>(
    null,
  )
  const [activePhotoIndex, setActivePhotoIndex] = useState(0)
  const [favorites, setFavorites] = useState<Record<string, boolean>>({})
  const [isDownloading, setIsDownloading] = useState(false)
  const [toast, setToast] = useState<Toast | null>(null)

  useEffect(() => {
    const controller = new AbortController()

    const loadDetails = async () => {
      try {
        const response = await requestJson(
          `/${encodeURIComponent(dataset.id)}/clusters`,
          { signal: controller.signal },
        )
        if (!controller.signal.aborted) {
          setDetails(parseDatasetDetails(response))
        }
      } catch (error: unknown) {
        if (!controller.signal.aborted) {
          setDetailsError(
            error instanceof Error
              ? error.message
              : 'Unable to load dataset details.',
          )
        }
      } finally {
        if (!controller.signal.aborted) {
          setIsLoadingDetails(false)
        }
      }
    }

    void loadDetails()
    return () => controller.abort()
  }, [dataset.id])

  const people: Person[] =
    details?.clusters.map((avatar, index) => ({
      id: details.cluster_ids[index],
      name: `Person ${index + 1}`,
      avatarUrl: `data:image/jpeg;base64,${avatar}`,
    })) ?? []
  const selectedPerson =
    people.find((person) => person.id === selectedClusterId) ?? null
  const activeClusterId = selectedClusterId
  const selectedPersonIndex = people.findIndex(
    (person) => person.id === selectedClusterId,
  )

  useEffect(() => {
    if (!isCarouselOpen || activeClusterId === null) return

    const controller = new AbortController()

    const loadPersonPhotos = async () => {
      try {
        const response = await requestJson(
          `/${encodeURIComponent(dataset.id)}/${activeClusterId}`,
          { signal: controller.signal },
        )
        const paths = parseStringArray(response, 'cluster image paths')
        if (!controller.signal.aborted) {
          setSelectedPhotoPaths(paths)
        }
      } catch (error: unknown) {
        if (!controller.signal.aborted) {
          setPersonPhotosError(
            error instanceof Error
              ? error.message
              : 'Unable to load this person’s photos.',
          )
        }
      } finally {
        if (!controller.signal.aborted) {
          setIsLoadingPersonPhotos(false)
        }
      }
    }

    void loadPersonPhotos()
    return () => controller.abort()
  }, [dataset.id, isCarouselOpen, activeClusterId])

  useEffect(() => {
    if (!toast) return
    const timer = window.setTimeout(() => setToast(null), 4200)
    return () => window.clearTimeout(timer)
  }, [toast])

  const allImagePaths = details?.images ?? []
  const favoriteImagePaths = allImagePaths.filter(
    (imagePath) => favorites[imagePath],
  )
  const galleryPhotos: DatasetPhoto[] = allImagePaths.map(
    (imagePath, index) => ({
      id: imagePath,
      path: imagePath,
      src: getImageUrl(dataset.id, imagePath),
      width: 4,
      height: 3,
      alt: getImageName(imagePath, index),
    }),
  )
  const activePhotoPath =
    selectedPhotoPaths.length > 0
      ? selectedPhotoPaths[activePhotoIndex % selectedPhotoPaths.length]
      : null
  const previousPhotoPath =
    selectedPhotoPaths.length > 0
      ? selectedPhotoPaths[
          (activePhotoIndex - 1 + selectedPhotoPaths.length) %
            selectedPhotoPaths.length
        ]
      : null
  const nextPhotoPath =
    selectedPhotoPaths.length > 0
      ? selectedPhotoPaths[
          (activePhotoIndex + 1) % selectedPhotoPaths.length
        ]
      : null

  const handlePersonSelect = (clusterId: number) => {
    if (selectedClusterId === clusterId && isCarouselOpen) {
      setIsCarouselOpen(false)
      setIsLoadingPersonPhotos(false)
      return
    }

    setSelectedClusterId(clusterId)
    setActivePhotoIndex(0)
    setSelectedPhotoPaths([])
    setPersonPhotosError(null)
    setIsLoadingPersonPhotos(true)
    setIsCarouselOpen(true)
  }

  const handleCarouselCollapse = () => {
    setIsCarouselOpen(false)
    setIsLoadingPersonPhotos(false)
  }

  const handleMovePhoto = (offset: number) => {
    if (selectedPhotoPaths.length === 0) return
    setActivePhotoIndex(
      (current) =>
        (current + offset + selectedPhotoPaths.length) %
        selectedPhotoPaths.length,
    )
  }

  const handleToggleFavorite = (imagePath: string) => {
    setFavorites((current) => ({
      ...current,
      [imagePath]: !current[imagePath],
    }))
  }

  const downloadImages = async (
    archiveName: string,
    imagePaths: readonly string[],
  ) => {
    if (imagePaths.length === 0) {
      throw new Error('There are no photos available to download.')
    }

    const zip = new JSZip()
    await Promise.all(
      imagePaths.map(async (imagePath, index) => {
        const response = await fetch(getImageUrl(dataset.id, imagePath))
        if (!response.ok) {
          throw new Error(
            `Could not download ${getImageName(imagePath, index)} (${response.status}).`,
          )
        }

        const fileName = getImageName(imagePath, index)
        zip.file(
          `${String(index + 1).padStart(3, '0')}-${fileName}`,
          await response.blob(),
        )
      }),
    )

    const archive = await zip.generateAsync({ type: 'blob' })
    const objectUrl = URL.createObjectURL(archive)
    const link = document.createElement('a')
    link.href = objectUrl
    link.download = `${safeFileName(archiveName)}.zip`
    document.body.append(link)
    link.click()
    link.remove()
    window.setTimeout(() => URL.revokeObjectURL(objectUrl), 1000)
  }

  const handleDownload = async (
    archiveName: string,
    imagePaths: readonly string[],
  ) => {
    setIsDownloading(true)
    setToast(null)
    try {
      await downloadImages(archiveName, imagePaths)
      setToast({ kind: 'success', message: `${archiveName} ZIP downloaded.` })
    } catch (error: unknown) {
      setToast({
        kind: 'error',
        message:
          error instanceof Error
            ? error.message
            : 'Unable to create the ZIP download.',
      })
    } finally {
      setIsDownloading(false)
    }
  }

  return (
    <main className="page-content detail-page">
      <div className="detail-heading">
        <div>
          <span className="eyebrow">DATASET DETAILS</span>
          <h2>{dataset.name}</h2>
        </div>
        <p>
          {details
            ? `${allImagePaths.length} photos · ${people.length} people`
            : 'Loading dataset details'}
        </p>
      </div>

      {isLoadingDetails && (
        <p className="page-feedback" role="status">
          Loading dataset details...
        </p>
      )}
      {detailsError && (
        <p className="page-feedback page-feedback--error" role="alert">
          {detailsError}
        </p>
      )}

      <section
        className="detail-people-panel"
        aria-label="Dataset people and photos"
      >
        <div className="detail-section-heading">
          <div>
            <span className="eyebrow">PEOPLE IN THIS COLLECTION</span>
            <h3>People</h3>
          </div>
          <span className="detail-count">{people.length} people</span>
        </div>

        <div className="people-strip" aria-label="Select a person">
          {people.map((person, index) => {
            const isSelected = selectedClusterId === person.id
            const isAdjacent =
              selectedPersonIndex >= 0 &&
              Math.abs(selectedPersonIndex - index) === 1
            const sizeClass = isSelected
              ? 'person-card-wrap--selected'
              : isAdjacent
                ? 'person-card-wrap--adjacent'
                : ''

            return (
              <div
                className={`person-card-wrap ${sizeClass}`}
                key={person.id}
              >
                <button
                  type="button"
                  className={`person-card${isSelected ? ' person-card--selected' : ''}`}
                  aria-pressed={isSelected && isCarouselOpen}
                  aria-label={`${isSelected && isCarouselOpen ? 'Collapse' : 'View'} photos of ${person.name}`}
                  onClick={() => handlePersonSelect(person.id)}
                >
                  <img
                    className="person-card__image"
                    src={person.avatarUrl}
                    alt=""
                    loading="lazy"
                  />
                  <span className="person-card__name">{person.name}</span>
                </button>
                {isSelected && (
                  <button
                    type="button"
                    className="person-download-button"
                    aria-label={`Download photos of ${person.name}`}
                    title={`Download ${person.name}'s photos`}
                    disabled={isDownloading || selectedPhotoPaths.length === 0}
                    onClick={() =>
                      void handleDownload(
                        `${dataset.name}-${person.name}`,
                        selectedPhotoPaths,
                      )
                    }
                  >
                    <Download size={15} aria-hidden="true" />
                  </button>
                )}
              </div>
            )
          })}
          {!isLoadingDetails && !detailsError && people.length === 0 && (
            <p className="page-feedback">No people were detected.</p>
          )}
        </div>

        <section
          className={`person-photos${isCarouselOpen ? ' person-photos--open' : ''}`}
          aria-label={
            selectedPerson
              ? `Photos of ${selectedPerson.name}`
              : 'Person photos'
          }
          aria-hidden={!isCarouselOpen}
          inert={!isCarouselOpen}
        >
          <div className="person-photos__inner">
            <div className="carousel-heading">
              <div>
                <span className="eyebrow">SELECTED PERSON</span>
                <h3>
                  {selectedPerson
                    ? `${selectedPerson.name}'s photos`
                    : 'Person photos'}
                </h3>
              </div>
              <span className="detail-count">
                {selectedPhotoPaths.length} photos
              </span>
            </div>

            {isLoadingPersonPhotos && (
              <p className="carousel-empty" role="status">
                Loading person photos...
              </p>
            )}
            {personPhotosError && (
              <p className="carousel-empty page-feedback--error" role="alert">
                {personPhotosError}
              </p>
            )}
            {activePhotoPath &&
              previousPhotoPath &&
              nextPhotoPath &&
              !isLoadingPersonPhotos && (
                <div className="carousel-stage">
                  {[previousPhotoPath, activePhotoPath, nextPhotoPath].map(
                    (imagePath, position) => {
                      const isCenter = position === 1
                      const offset =
                        position === 0 ? -1 : position === 2 ? 1 : 0
                      const imageName = getImageName(imagePath, position)
                      const isFavorite = Boolean(favorites[imagePath])

                      return (
                        <div
                          className={`carousel-card${isCenter ? ' carousel-card--center' : ' carousel-card--side'}`}
                          key={`${position}-${imagePath}`}
                        >
                          <button
                            type="button"
                            className="carousel-card__photo"
                            onClick={() => {
                              if (!isCenter) handleMovePhoto(offset)
                            }}
                            aria-label={
                              isCenter
                                ? `Current photo ${imageName}`
                                : `Show photo ${imageName}`
                            }
                          >
                            <img
                              src={getImageUrl(dataset.id, imagePath)}
                              alt={imageName}
                            />
                          </button>
                          <FavoriteButton
                            className="carousel-favorite"
                            isFavorite={isFavorite}
                            label={`${isFavorite ? 'Remove' : 'Add'} ${imageName} ${isFavorite ? 'from' : 'to'} favorites`}
                            onClick={() => handleToggleFavorite(imagePath)}
                          />
                        </div>
                      )
                    },
                  )}
                  <button
                    type="button"
                    className="carousel-nav carousel-nav--left"
                    aria-label="Previous photo"
                    onClick={() => handleMovePhoto(-1)}
                  >
                    <ChevronLeft size={20} aria-hidden="true" />
                  </button>
                  <button
                    type="button"
                    className="carousel-nav carousel-nav--right"
                    aria-label="Next photo"
                    onClick={() => handleMovePhoto(1)}
                  >
                    <ChevronRight size={20} aria-hidden="true" />
                  </button>
                </div>
              )}
            {!isLoadingPersonPhotos &&
              !personPhotosError &&
              selectedPerson !== null &&
              selectedPhotoPaths.length === 0 && (
                <p className="carousel-empty">
                  No photos are available for this person.
                </p>
              )}

            <button
              type="button"
              className="carousel-collapse"
              aria-label="Collapse person photos"
              onClick={handleCarouselCollapse}
            >
              <ChevronUp size={19} aria-hidden="true" />
            </button>
          </div>
        </section>
      </section>

      <section className="detail-gallery-panel" aria-label="All dataset photos">
        <div className="detail-section-heading detail-section-heading--gallery">
          <div>
            <span className="eyebrow">THE COMPLETE COLLECTION</span>
            <h3>All photos</h3>
          </div>
          <div className="detail-gallery-actions">
            <span className="detail-count">{allImagePaths.length} photos</span>
            <button
              type="button"
              className="detail-gallery-download"
              aria-label={`Download all photos from ${dataset.name}`}
              title="Download all"
              disabled={isDownloading || allImagePaths.length === 0}
              onClick={() => void handleDownload(dataset.name, allImagePaths)}
            >
              <Download size={16} aria-hidden="true" />
              <span>Download all</span>
            </button>
          </div>
        </div>

        {!isLoadingDetails && !detailsError && galleryPhotos.length === 0 && (
          <p className="detail-gallery-empty">No photos are available.</p>
        )}
        {galleryPhotos.length > 0 && (
          <RowsPhotoAlbum
            photos={galleryPhotos}
            spacing={12}
            targetRowHeight={190}
            componentsProps={{
              container: { className: 'detail-gallery' },
            }}
            render={{
              extras: (_props, { photo }) => {
                const isFavorite = Boolean(favorites[photo.path])
                return (
                  <FavoriteButton
                    className="gallery-favorite"
                    isFavorite={isFavorite}
                    label={`${isFavorite ? 'Remove' : 'Add'} ${photo.alt} ${isFavorite ? 'from' : 'to'} favorites`}
                    onClick={() => handleToggleFavorite(photo.path)}
                  />
                )
              },
            }}
          />
        )}
      </section>

      <button
        type="button"
        className="detail-download-fab"
        aria-label={`Download favorite photos from ${dataset.name}`}
        title="Download favorites"
        disabled={isDownloading || favoriteImagePaths.length === 0}
        onClick={() =>
          void handleDownload(
            `${dataset.name}-favorites`,
            favoriteImagePaths,
          )
        }
      >
        <Download size={21} aria-hidden="true" />
      </button>

      {toast && (
        <div
          className={`detail-toast detail-toast--${toast.kind}`}
          role={toast.kind === 'error' ? 'alert' : 'status'}
          aria-live={toast.kind === 'error' ? 'assertive' : 'polite'}
        >
          {toast.message}
        </div>
      )}
    </main>
  )
}
