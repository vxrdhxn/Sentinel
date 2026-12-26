import { useState } from 'react'

import { useApiKeys } from '../api/queries.ts'
import type { ApiKeyCreated } from '../api/types.ts'
import { CreateKeyForm } from '../apiKeys/CreateKeyForm.tsx'
import { KeysTable } from '../apiKeys/KeysTable.tsx'
import { NewKeyPanel } from '../apiKeys/NewKeyPanel.tsx'
import { Button } from '../components/Button.tsx'
import { EmptyState } from '../components/EmptyState.tsx'
import { ErrorState } from '../components/ErrorState.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import { SheetLoading } from '../components/SheetLoading.tsx'

/** Personal API keys (#144): let scripts and CI call the API as the signed-in user. */
export function ApiKeysPage() {
  const keys = useApiKeys()
  const [creating, setCreating] = useState(false)
  /** Holds the full key, so it is dropped as soon as its panel is closed. */
  const [created, setCreated] = useState<ApiKeyCreated | null>(null)
  const [addedId, setAddedId] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  return (
    <>
      <PageHeader
        title="API keys"
        description="Let scripts and CI jobs call the Sentinel API as you, with your role's permissions."
        actions={
          creating || created !== null ? undefined : (
            <Button
              variant="primary"
              onClick={() => {
                setNotice(null)
                setCreating(true)
              }}
            >
              Create key
            </Button>
          )
        }
      />

      {creating && (
        <CreateKeyForm
          onCreated={(result) => {
            setCreating(false)
            setCreated(result)
            setAddedId(result.id)
          }}
          onCancel={() => {
            setCreating(false)
          }}
        />
      )}

      {created !== null && (
        <NewKeyPanel
          created={created}
          onClose={() => {
            setCreated(null)
          }}
        />
      )}

      <p role="status" aria-live="polite" className="mb-4 text-sm text-muted empty:hidden">
        {notice}
      </p>

      {keys.isPending ? (
        <SheetLoading label="Loading API keys…" />
      ) : keys.isError ? (
        <ErrorState
          title="Could not load API keys"
          message={keys.error.message}
          onRetry={() => {
            void keys.refetch()
          }}
        />
      ) : keys.data.items.length === 0 ? (
        <EmptyState
          title="No API keys"
          description="Create a key to call the API from a script or a CI pipeline without your password."
        />
      ) : (
        <KeysTable apiKeys={keys.data.items} addedId={addedId} onChanged={setNotice} />
      )}
    </>
  )
}
