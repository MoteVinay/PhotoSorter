export type Dataset = {
  id: string
  name: string
  coverImage: string
  peopleCount: number
  imagesCount: number
}

export const DatasetCard = ({ dataset }: { dataset: Dataset }) => (
  <article className="dataset-card">
    <div className="dataset-image-wrap">
      <img
        className="dataset-image"
        src={dataset.coverImage}
        alt={`${dataset.name} cover`}
        loading="lazy"
      />
      <span className="image-count">{dataset.imagesCount} images</span>
    </div>
    <div className="dataset-details">
      <h2>{dataset.name}</h2>
      <p>{dataset.peopleCount} people <span aria-hidden="true">·</span> {dataset.imagesCount} images</p>
    </div>
  </article>
)
