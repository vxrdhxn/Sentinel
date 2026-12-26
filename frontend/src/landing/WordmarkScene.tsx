/** Three words that cross the screen while the page goes from day to night. */
export function WordmarkScene() {
  return (
    <section data-theme="light" aria-label="In three words" className="wordmark">
      <div className="wordmark-stage">
        <p className="wordmark-text font-display font-medium">
          Found. Fixed. <span>Proven.</span>
        </p>
      </div>
    </section>
  )
}
