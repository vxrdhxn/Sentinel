import { useId } from 'react'

import { useAwsProfiles, useKubernetesContexts } from '../api/queries.ts'
import { TextField } from '../components/Field.tsx'
import type { TargetField, TargetFormValues } from './validation.ts'

export interface SourceFieldsProps {
  /** Whether folders on the server and its repository token may be used. */
  serverAccess: boolean
  values: TargetFormValues
  errorFor: (field: TargetField) => string | undefined
  onChange: (changes: Partial<TargetFormValues>) => void
}

function RepositoryFields({ serverAccess, values, errorFor, onChange }: SourceFieldsProps) {
  return (
    <>
      <TextField
        label={serverAccess ? 'Repository URL or path' : 'Repository URL'}
        hint={
          serverAccess
            ? 'https://…, git@host:org/repo.git, or an absolute local path. Never include tokens.'
            : 'The https:// address of a public repository. Never include tokens.'
        }
        error={errorFor('url')}
        value={values.url}
        placeholder="https://github.com/acme/payments-service.git"
        autoComplete="off"
        spellCheck={false}
        onChange={(event) => {
          onChange({ url: event.target.value })
        }}
      />
      <TextField
        label="Default branch (optional)"
        error={errorFor('default_branch')}
        value={values.defaultBranch}
        placeholder="main"
        autoComplete="off"
        spellCheck={false}
        onChange={(event) => {
          onChange({ defaultBranch: event.target.value })
        }}
      />
    </>
  )
}

function ClusterFields({ values, errorFor, onChange }: SourceFieldsProps) {
  const contexts = useKubernetesContexts(true)
  const listId = useId()
  return (
    <>
      <TextField
        label="Kubeconfig context"
        hint={
          contexts.data?.enabled === false
            ? 'Kubernetes targets are off on this server (KUBERNETES_ENABLED).'
            : 'A context in the server’s kubeconfig, or in-cluster. Credentials stay on the server.'
        }
        error={errorFor('context') ?? errorFor('url')}
        value={values.context}
        list={listId}
        placeholder="prod-cluster"
        autoComplete="off"
        spellCheck={false}
        onChange={(event) => {
          onChange({ context: event.target.value })
        }}
      />
      <datalist id={listId}>
        <option value="in-cluster" />
        {(contexts.data?.contexts ?? []).map((name) => (
          <option key={name} value={name} />
        ))}
      </datalist>
      <TextField
        label="Namespaces (optional)"
        hint="Comma-separated. Empty: every namespace the context may list."
        error={errorFor('namespaces')}
        value={values.namespaces}
        placeholder="payments, web"
        autoComplete="off"
        spellCheck={false}
        onChange={(event) => {
          onChange({ namespaces: event.target.value })
        }}
      />
    </>
  )
}

function AwsFields({ values, errorFor, onChange }: SourceFieldsProps) {
  const profiles = useAwsProfiles(true)
  const listId = useId()
  const names = [...new Set(['default', ...(profiles.data?.profiles ?? [])])]
  return (
    <>
      <TextField
        label="AWS profile"
        hint={
          profiles.data?.enabled === false
            ? 'AWS targets are off on this server (AWS_ENABLED).'
            : 'A profile in the server’s AWS configuration, or default. Credentials stay on the server.'
        }
        error={errorFor('profile') ?? errorFor('url')}
        value={values.profile}
        list={listId}
        placeholder="default"
        autoComplete="off"
        spellCheck={false}
        onChange={(event) => {
          onChange({ profile: event.target.value })
        }}
      />
      <datalist id={listId}>
        {names.map((name) => (
          <option key={name} value={name} />
        ))}
      </datalist>
      <TextField
        label="Regions (optional)"
        hint="Comma-separated, for Secrets Manager. Empty: the profile’s region."
        error={errorFor('regions')}
        value={values.regions}
        placeholder="us-east-1, eu-west-1"
        autoComplete="off"
        spellCheck={false}
        onChange={(event) => {
          onChange({ regions: event.target.value })
        }}
      />
      <TextField
        label="S3 buckets (optional)"
        hint="Comma-separated. Empty: every bucket in the account."
        error={errorFor('buckets')}
        value={values.buckets}
        placeholder="app-config, backups"
        autoComplete="off"
        spellCheck={false}
        onChange={(event) => {
          onChange({ buckets: event.target.value })
        }}
      />
    </>
  )
}

/** Where the target is: the fields depend on its provider. */
export function TargetSourceFields(props: SourceFieldsProps) {
  if (props.values.provider === 'kubernetes') return <ClusterFields {...props} />
  if (props.values.provider === 'aws') return <AwsFields {...props} />
  return <RepositoryFields {...props} />
}
