/** An empty ruled sheet with the lamp passing over it, about as tall as the list to come. */
export function SheetLoading({ label }: { label: string }) {
  return (
    <div role="status" aria-live="polite" className="sheet-loading">
      <span className="sr-only">{label}</span>
      <span aria-hidden="true" className="sheet-loading-lamp" />
    </div>
  )
}
