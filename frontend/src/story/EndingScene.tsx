import { Button } from '../components/Button.tsx'

/** The loop never really ends: later scans keep checking. */
export function EndingScene({ onSignIn }: { onSignIn: () => void }) {
  return (
    <section
      aria-labelledby="ending-heading"
      className="flex min-h-dvh flex-col justify-between gap-16 bg-lamp-room px-gutter py-section text-lamp-bright"
    >
      <h2
        id="ending-heading"
        className="font-display text-display font-semibold tracking-tight text-balance"
      >
        If it comes back, so does the finding.
      </h2>
      <div>
        <div aria-hidden="true" className="closing-thread" />
        <div className="mt-10 flex flex-wrap items-end justify-between gap-8">
          <p className="max-w-prose text-lamp-text">
            Every later scan reads the page again. Start one from the dashboard, the command line,
            your CI pipeline, or a push to GitHub, GitLab or Bitbucket.
          </p>
          <Button onClick={onSignIn}>Go to sign in</Button>
        </div>
      </div>
    </section>
  )
}
