export function BrandMark() {
  return (
    <svg width="16" height="16" viewBox="0 0 32 32" fill="none" aria-hidden="true">
      <path d="M8 4h11l7 7v16a1 1 0 0 1-1 1H8a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1z" fill="currentColor" />
      <path d="M19 4v7h7" fill="currentColor" opacity="0.55" />
      <circle cx="15.5" cy="18" r="4" stroke="var(--mark-ink, #fff)" strokeWidth="2.4" />
      <path d="M18.5 21l3 3" stroke="var(--mark-ink, #fff)" strokeWidth="2.4" strokeLinecap="round" />
    </svg>
  )
}

export function BrandLogo() {
  return (
    <span className="brand">
      <span className="brand__mark"><BrandMark /></span>
      <span className="brand__name">AskMyDocs</span>
    </span>
  )
}
