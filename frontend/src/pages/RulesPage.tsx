import { useState } from 'react'

import { useRules } from '../api/queries.ts'
import { useSession } from '../auth/session-context.ts'
import { Button } from '../components/Button.tsx'
import { EmptyState } from '../components/EmptyState.tsx'
import { ErrorState } from '../components/ErrorState.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import { SheetLoading } from '../components/SheetLoading.tsx'
import { AddRuleForm } from '../rules/AddRuleForm.tsx'
import { RulesTable } from '../rules/RulesTable.tsx'

/** Custom detection rules (#136): run in every scan next to Gitleaks' built-in rules. */
export function RulesPage() {
  const { user } = useSession()
  const canManage = user?.role === 'admin'
  const rules = useRules()
  const [adding, setAdding] = useState(false)
  const [addedId, setAddedId] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  return (
    <>
      <PageHeader
        title="Detection rules"
        description="Your own patterns, checked in every scan alongside Gitleaks' built-in rules."
        actions={
          canManage && !adding ? (
            <Button
              variant="primary"
              onClick={() => {
                setNotice(null)
                setAdding(true)
              }}
            >
              Add rule
            </Button>
          ) : undefined
        }
      />

      {adding && (
        <AddRuleForm
          onAdded={(ruleId) => {
            setAdding(false)
            setAddedId(ruleId)
            setNotice(`Added ${ruleId}. It applies to scans started from now on.`)
          }}
          onCancel={() => {
            setAdding(false)
          }}
        />
      )}

      <p role="status" aria-live="polite" className="mb-4 text-sm text-muted empty:hidden">
        {notice}
      </p>

      {rules.isPending ? (
        <SheetLoading label="Loading rules…" />
      ) : rules.isError ? (
        <ErrorState
          title="Could not load rules"
          message={rules.error.message}
          onRetry={() => {
            void rules.refetch()
          }}
        />
      ) : rules.data.items.length === 0 ? (
        <EmptyState
          title="No custom rules"
          description={
            canManage
              ? "Scans use Gitleaks' built-in rules. Add a rule for secrets they do not know, such as internal token formats."
              : "Scans use Gitleaks' built-in rules. Rules that admins add will appear here."
          }
        />
      ) : (
        <RulesTable
          rules={rules.data.items}
          addedId={addedId}
          canManage={canManage}
          onChanged={setNotice}
        />
      )}
    </>
  )
}
