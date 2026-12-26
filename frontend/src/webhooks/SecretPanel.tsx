import type { WebhookCreated } from '../api/types.ts'
import { ShownOnce } from '../components/ShownOnce.tsx'

interface SecretPanelProps {
  created: WebhookCreated
  onClose: () => void
}

export function SecretPanel({ created, onClose }: SecretPanelProps) {
  return (
    <ShownOnce
      label="Webhook secret"
      heading={<>Copy the signing secret for “{created.name}”</>}
      valueLabel="Signing secret"
      value={created.secret}
      noun="secret"
      usage={
        <>
          Each delivery is signed with it in the{' '}
          <code className="font-mono text-fg">X-Sentinel-Signature</code> header.
        </>
      }
      onClose={onClose}
    >
      This is the only time it is shown. Give it to the receiving service, so it can check that a
      delivery really came from Sentinel.
    </ShownOnce>
  )
}
