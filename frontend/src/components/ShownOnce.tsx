import { useState, type ReactNode, type SyntheticEvent } from 'react'

import { Button } from './Button.tsx'

type CopyResult = 'copied' | 'failed' | null

interface ShownOnceProps {
  /** Names the panel, e.g. "New API key". */
  label: string
  heading: ReactNode
  /** Where to keep the value. */
  children: ReactNode
  /** Names the value itself, e.g. "API key". */
  valueLabel: string
  value: string
  /** What the value is, in one word, e.g. "key". */
  noun: string
  /** How to use the value, below the buttons. */
  usage?: ReactNode
  onClose: () => void
}

/** A new credential, shown once. It cannot be retrieved after this panel is closed. */
export function ShownOnce({
  label,
  heading,
  children,
  valueLabel,
  value,
  noun,
  usage,
  onClose,
}: ShownOnceProps) {
  const [result, setResult] = useState<CopyResult>(null)
  const copied = result === 'copied'

  async function copy() {
    try {
      await navigator.clipboard.writeText(value)
      setResult('copied')
    } catch {
      setResult('failed')
    }
  }

  /** Copying the selected value by hand counts too, if all of it was selected. */
  function noticeManualCopy(event: SyntheticEvent<HTMLTextAreaElement>) {
    const { selectionStart, selectionEnd, value: shown } = event.currentTarget
    if (selectionStart === 0 && selectionEnd === shown.length) setResult('copied')
  }

  return (
    <section
      aria-label={label}
      className="shown-once unrolls mb-8 space-y-4 border-y border-fg bg-surface p-5 text-sm"
    >
      <h2 className="text-lg font-semibold tracking-tight [overflow-wrap:anywhere]">{heading}</h2>
      <p className="max-w-prose text-muted">{children}</p>
      <textarea
        readOnly
        aria-label={valueLabel}
        value={value}
        spellCheck={false}
        className="shown-once-value"
        onFocus={(event) => {
          event.target.select()
        }}
        onCopy={noticeManualCopy}
      />
      <div className="flex flex-wrap items-center gap-2">
        <Button autoFocus variant={copied ? 'secondary' : 'primary'} onClick={() => void copy()}>
          Copy
        </Button>
        <Button variant={copied ? 'primary' : 'secondary'} onClick={onClose}>
          {copied ? 'Done' : 'Close without copying'}
        </Button>
        <p role="status" aria-live="polite" className="text-muted">
          {result === 'copied' && 'Copied to the clipboard.'}
          {result === 'failed' && `Could not copy; select the ${noun} and copy it yourself.`}
        </p>
      </div>
      {usage !== undefined && <p className="text-muted">{usage}</p>}
    </section>
  )
}
