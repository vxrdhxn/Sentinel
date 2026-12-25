import { useEffect } from 'react'

import { useCheckAws, useCheckCluster } from '../api/queries.ts'
import type { AwsCheck, ClusterCheck, RepositoryTarget } from '../api/types.ts'
import { Button } from '../components/Button.tsx'

function ClusterResult({ check }: { check: ClusterCheck }) {
  const more = check.namespace_count - check.namespaces.length
  return (
    <>
      Connected to Kubernetes {check.server_version}. A scan covers {check.namespace_count}{' '}
      namespace{check.namespace_count === 1 ? '' : 's'}:{' '}
      <span className="font-mono">{check.namespaces.join(', ')}</span>
      {more > 0 && ` and ${String(more)} more`}.
    </>
  )
}

function AwsResult({ check }: { check: AwsCheck }) {
  const { account, arn, bucket_count: buckets, services } = check
  const readable = services.filter((service) => service.ok).map((service) => service.name)
  const denied = services.filter((service) => !service.ok).map((service) => service.name)
  return (
    <>
      Connected to AWS account {account} as <span className="font-mono break-all">{arn}</span>.{' '}
      {readable.length > 0 && `A scan reads ${readable.join(', ')}`}
      {readable.includes('S3') && ` (${String(buckets)} bucket${buckets === 1 ? '' : 's'})`}
      {readable.length > 0 && '. '}
      {denied.length > 0 && (
        <span className="text-danger">No permission to read {denied.join(', ')}.</span>
      )}
    </>
  )
}

/** Connects to a cluster or AWS target and shows what a scan could read. */
export function ConnectionCheck({ target }: { target: RepositoryTarget }) {
  const cluster = useCheckCluster()
  const aws = useCheckAws()
  const check = target.provider === 'aws' ? aws : cluster
  const { mutate } = check
  useEffect(() => {
    mutate(target.id)
  }, [mutate, target.id])

  const failure = check.isError
    ? check.error.message
    : check.data?.ok === false
      ? `Could not connect: ${check.data.error ?? 'no reason given'}`
      : null
  const connecting = failure === null && check.data === undefined

  return (
    <div className="flex flex-wrap items-center justify-between gap-3">
      <p role="status" className="max-w-prose min-w-0 [overflow-wrap:anywhere]">
        {connecting && 'Connecting…'}
        {failure !== null && <span className="text-danger">{failure}</span>}
        {cluster.data?.ok === true && <ClusterResult check={cluster.data} />}
        {aws.data?.ok === true && <AwsResult check={aws.data} />}
      </p>
      <Button
        loading={connecting}
        onClick={() => {
          mutate(target.id)
        }}
      >
        Check again
      </Button>
    </div>
  )
}
