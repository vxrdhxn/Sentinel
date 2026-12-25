import { useRef, useState } from 'react'

import {
  useAddRecommendedPolicies,
  useGovernancePolicies,
  useGovernanceReport,
} from '../api/queries.ts'
import type { GovernancePolicy, GovernanceReport } from '../api/types.ts'
import { useSession } from '../auth/session-context.ts'
import { Button } from '../components/Button.tsx'
import { EmptyState } from '../components/EmptyState.tsx'
import { ErrorState } from '../components/ErrorState.tsx'
import { PageHeader } from '../components/PageHeader.tsx'
import { PageSection } from '../components/PageSection.tsx'
import { SheetLoading } from '../components/SheetLoading.tsx'
import { AddPolicyForm } from '../governance/AddPolicyForm.tsx'
import { byUrgency } from '../governance/format.ts'
import { GovernanceSummary } from '../governance/GovernanceSummary.tsx'
import { PolicyActions } from '../governance/PolicyActions.tsx'
import { PolicySheet } from '../governance/PolicySheet.tsx'
import { useRowMotion } from '../motion/useRowMotion.ts'

interface PolicyListProps {
  report: GovernanceReport
  canManage: boolean
  onChanged: (message: string) => void
}

function PolicyList({ report, canManage, onChanged }: PolicyListProps) {
  const listRef = useRef<HTMLUListElement>(null)
  const reports = byUrgency(report.policies)
  useRowMotion(listRef, report)
  return (
    <>
      <GovernanceSummary
        reports={reports}
        metCount={report.compliant_count}
        checkedAt={report.generated_at}
      />
      <ul ref={listRef} aria-label="Policies" className="policies">
        {reports.map((item) => (
          <li key={item.policy.id} data-row={item.policy.id}>
            <PolicySheet
              report={item}
              checkedAt={report.generated_at}
              canManage={canManage}
              onChanged={onChanged}
            />
          </li>
        ))}
      </ul>
    </>
  )
}

function NoPolicies({ canManage, anyDisabled }: { canManage: boolean; anyDisabled: boolean }) {
  const recommended = useAddRecommendedPolicies()
  return (
    <>
      <EmptyState
        title={anyDisabled ? 'Every policy is disabled' : 'No policies'}
        description={
          !canManage
            ? 'An admin has not set up any governance policies yet.'
            : anyDisabled
              ? 'Enable one below, add your own, or add the recommended ones that are missing.'
              : 'Start with the recommended policies: remediation deadlines, ownership, no live credentials and no secret reused across sources.'
        }
        action={
          canManage ? (
            <Button
              variant="primary"
              loading={recommended.isPending}
              onClick={() => {
                recommended.mutate(undefined)
              }}
            >
              Add recommended policies
            </Button>
          ) : undefined
        }
      />
      {recommended.error !== null && (
        <p role="alert" className="mt-3 text-center text-sm text-danger">
          {recommended.error.message}
        </p>
      )}
    </>
  )
}

interface DisabledPoliciesProps {
  policies: GovernancePolicy[]
  onChanged: (message: string) => void
}

function DisabledPolicies({ policies, onChanged }: DisabledPoliciesProps) {
  return (
    <div className="mt-12">
      <PageSection title="Disabled policies">
        <ul className="policies-disabled">
          {policies.map((policy) => (
            <li key={policy.id}>
              <div>
                <p className="font-medium">{policy.name}</p>
                <p className="text-muted">{policy.description}</p>
              </div>
              <PolicyActions policy={policy} onChanged={onChanged} />
            </li>
          ))}
        </ul>
      </PageSection>
    </div>
  )
}

/** Governance: policies every source's findings must meet, and where they fall short. */
export function GovernancePage() {
  const { user } = useSession()
  const canManage = user?.role === 'admin'
  const report = useGovernanceReport()
  const policies = useGovernancePolicies()
  const [adding, setAdding] = useState(false)
  const [notice, setNotice] = useState<string | null>(null)
  const disabled = (policies.data?.items ?? []).filter((policy) => !policy.enabled)

  return (
    <>
      <PageHeader
        title="Governance"
        description="Policies that findings from Git, Kubernetes, cloud and CI/CD sources must meet."
        actions={
          canManage && !adding ? (
            <Button
              variant="primary"
              onClick={() => {
                setNotice(null)
                setAdding(true)
              }}
            >
              Add policy
            </Button>
          ) : undefined
        }
      />
      {adding && (
        <AddPolicyForm
          onAdded={(name) => {
            setAdding(false)
            setNotice(`Added ${name}.`)
          }}
          onCancel={() => {
            setAdding(false)
          }}
        />
      )}
      <p role="status" aria-live="polite" className="mb-4 text-sm text-muted empty:hidden">
        {notice}
      </p>
      {report.isPending ? (
        <SheetLoading label="Evaluating policies…" />
      ) : report.isError ? (
        <ErrorState
          title="Could not evaluate the policies"
          message={report.error.message}
          onRetry={() => {
            void report.refetch()
          }}
        />
      ) : report.data.policies.length === 0 ? (
        <NoPolicies canManage={canManage} anyDisabled={disabled.length > 0} />
      ) : (
        <PolicyList report={report.data} canManage={canManage} onChanged={setNotice} />
      )}
      {canManage && disabled.length > 0 && (
        <DisabledPolicies policies={disabled} onChanged={setNotice} />
      )}
    </>
  )
}
