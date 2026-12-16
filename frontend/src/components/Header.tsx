export const Header = () => (
  <header className="hero-banner">
    <div className="hero-copy">
      <span className="eyebrow">YOUR PHOTO WORKSPACE</span>
      <h1>Photo Sorter</h1>
      <p>Developed by MVK with <span aria-label="love" role="img">❤️</span></p>
    </div>
    <div className="hero-mark" aria-hidden="true">
      <svg viewBox="0 0 48 48" fill="none">
        <rect x="4" y="7" width="40" height="34" rx="8" />
        <circle cx="17" cy="19" r="4" />
        <path d="m8 35 12-11 8 7 6-5 8 8" />
      </svg>
    </div>
  </header>
)
