import { useState } from 'react'

import { useWebhooks } from '../api/queries.ts'
import type { WebhookCreated } from '../api/types.ts'
import { Button } from '../components/Button.tsx'
import { EmptyState } from '../components/EmptyState.tsx'
import { ErrorState } from '../components/ErrorState.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import { SheetLoading } from '../components/SheetLoading.tsx'
import { AddWebhookForm } from '../webhooks/AddWebhookForm.tsx'
import { SecretPanel } from '../webhooks/SecretPanel.tsx'
import { WebhooksTable } from '../webhooks/WebhooksTable.tsx'

/** Webhooks (#150): send scan results to chat, ticketing or CI. Admins only. */
export function WebhooksPage() {
  const webhooks = useWebhooks()
  const [adding, setAdding] = useState(false)
  /** Holds the signing secret, so it is dropped as soon as its panel is closed. */
  const [created, setCreated] = useState<WebhookCreated | null>(null)
  const [addedId, setAddedId] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  return (
    <>
      <PageHeader
        title="Webhooks"
        description="Tell other systems, such as chat or ticketing, when a scan completes or fails."
        actions={
          adding || created !== null || webhooks.isError ? undefined : (
            <Button
              variant="primary"
              onClick={() => {
                setNotice(null)
                setAdding(true)
              }}
            >
              Add webhook
            </Button>
          )
        }
      />

      {adding && (
        <AddWebhookForm
          onCreated={(result) => {
            setAdding(false)
            setCreated(result)
            setAddedId(result.id)
          }}
          onCancel={() => {
            setAdding(false)
          }}
        />
      )}

      {created !== null && (
        <SecretPanel
          created={created}
          onClose={() => {
            setCreated(null)
          }}
        />
      )}

      <p role="status" aria-live="polite" className="mb-4 text-sm text-muted empty:hidden">
        {notice}
      </p>

      {webhooks.isPending ? (
        <SheetLoading label="Loading webhooks…" />
      ) : webhooks.isError ? (
        <ErrorState
          title="Could not load webhooks"
          message={webhooks.error.message}
          onRetry={() => {
            void webhooks.refetch()
          }}
        />
      ) : webhooks.data.items.length === 0 ? (
        <EmptyState
          title="No webhooks"
          description="Add a webhook to post scan results to another service as they happen."
        />
      ) : (
        <WebhooksTable webhooks={webhooks.data.items} addedId={addedId} onChanged={setNotice} />
      )}
    </>
  )
}
