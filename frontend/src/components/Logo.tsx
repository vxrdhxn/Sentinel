/** The name, with a mark: a stack of layers with one line that stands out. */
export function Logo() {
  return (
    <span className="inline-flex items-center gap-2 font-display text-lg font-semibold tracking-tight">
      <svg viewBox="0 0 24 24" aria-hidden="true" className="size-5" fill="currentColor">
        <path d="M12 1.5 22 7l-10 5.5L2 7Z" />
        <path d="m4.6 10.6 7.4 4 7.4-4L22 12l-10 5.5L2 12Z" opacity="0.65" />
        <path d="m4.6 15.6 7.4 4 7.4-4L22 17l-10 5.5L2 17Z" opacity="0.35" />
      </svg>
      Sentinel
    </span>
  )
}
