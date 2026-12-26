import type { ApiKeyCreated } from '../api/types.ts'
import { ShownOnce } from '../components/ShownOnce.tsx'

interface NewKeyPanelProps {
  created: ApiKeyCreated
  onClose: () => void
}

export function NewKeyPanel({ created, onClose }: NewKeyPanelProps) {
  return (
    <ShownOnce
      label="New API key"
      heading={<>Copy your new key for “{created.name}”</>}
      valueLabel="API key"
      value={created.key}
      noun="key"
      usage={
        <>
          Send it with each request as{' '}
          <code className="font-mono text-fg">Authorization: Bearer &lt;key&gt;</code>
        </>
      }
      onClose={onClose}
    >
      This is the only time it is shown. Store it somewhere safe, such as your CI secret store.
    </ShownOnce>
  )
}
