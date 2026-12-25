import { useState, type SyntheticEvent } from 'react'

import type { ApiKeyCreated } from '../api/types.ts'
import { Button } from '../components/Button.tsx'

type CopyResult = 'copied' | 'failed' | null

const COPY_MESSAGES = {
  copied: 'Copied to the clipboard.',
  failed: 'Could not copy; select the key and copy it yourself.',
} as const

interface NewKeyPanelProps {
  created: ApiKeyCreated
  onClose: () => void
}

/** The new key, shown once. It cannot be retrieved after this panel is closed. */
export function NewKeyPanel({ created, onClose }: NewKeyPanelProps) {
  const [result, setResult] = useState<CopyResult>(null)
  const copied = result === 'copied'

  async function copy() {
    try {
      await navigator.clipboard.writeText(created.key)
      setResult('copied')
    } catch {
      setResult('failed')
    }
  }

  /** Copying the selected key by hand counts too, if all of it was selected. */
  function noticeManualCopy(event: SyntheticEvent<HTMLTextAreaElement>) {
    const { selectionStart, selectionEnd, value } = event.currentTarget
    if (selectionStart === 0 && selectionEnd === value.length) setResult('copied')
  }

  return (
    <section
      aria-label="New API key"
      className="new-key unrolls mb-8 space-y-4 border-y border-fg bg-surface p-5 text-sm"
    >
      <h2 className="text-lg font-semibold tracking-tight [overflow-wrap:anywhere]">
        Copy your new key for “{created.name}”
      </h2>
      <p className="max-w-prose text-muted">
        This is the only time it is shown. Store it somewhere safe, such as your CI secret store.
      </p>
      <textarea
        readOnly
        aria-label="API key"
        value={created.key}
        spellCheck={false}
        className="new-key-value"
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
          {result !== null && COPY_MESSAGES[result]}
        </p>
      </div>
      <p className="text-muted">
        Send it with each request as{' '}
        <code className="font-mono text-fg">Authorization: Bearer &lt;key&gt;</code>
      </p>
    </section>
  )
}
