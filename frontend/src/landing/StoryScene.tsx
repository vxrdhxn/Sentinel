/**
 * The problem, then the turn: a purple disc grows out of the middle until it fills the screen.
 * Without scroll-driven animation it is a purple panel.
 */
export function StoryScene() {
  return (
    <>
      <section aria-label="In short" className="px-gutter py-section">
        <p className="lights-up mx-auto max-w-3xl text-center font-display text-title font-normal tracking-tight text-balance">
          Someone commits a password. Someone else deletes the line. The password still works, and
          the history still has it.
        </p>
      </section>
      <section aria-label="What Sentinel does about it" className="bloom">
        <div className="bloom-stage">
          <p aria-hidden="true" className="bloom-words font-display text-headline tracking-tighter">
            <span>Leaked</span>
            <span>Proven</span>
          </p>
          <div data-theme="purple" className="bloom-disc text-fg">
            <p className="bloom-text px-gutter font-display text-headline font-normal tracking-tighter text-balance">
              Sentinel stays on it until the password is really gone
            </p>
          </div>
        </div>
      </section>
    </>
  )
}
