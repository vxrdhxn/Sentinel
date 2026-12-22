/**
 * Client-side checks for repository targets, mirroring the backend rules in
 * backend/app/targets/models.py so most mistakes are caught before submitting. The backend
 * remains the authority: its 422 field errors are shown as well.
 */
import type { RepositoryProvider, RepositoryTarget } from '../api/types.ts'

export const PROVIDERS = [
  'github',
  'gitlab',
  'bitbucket',
  'generic_git',
  'kubernetes',
  'aws',
] as const satisfies RepositoryProvider[]

export const PROVIDER_LABELS: Record<RepositoryProvider, string> = {
  github: 'GitHub',
  gitlab: 'GitLab',
  bitbucket: 'Bitbucket',
  generic_git: 'Generic Git',
  kubernetes: 'Kubernetes cluster',
  aws: 'AWS account',
}

const NAMESPACE_PATTERN = /^[a-z0-9]([-a-z0-9]{0,61}[a-z0-9])?$/
const KUBERNETES_PREFIX = 'kubernetes://'

/** Split a kubernetes://<context>?namespaces=a,b URL into its parts. */
export function parseClusterUrl(url: string): { context: string; namespaces: string } {
  if (!url.startsWith(KUBERNETES_PREFIX)) return { context: '', namespaces: '' }
  const [context = '', query = ''] = url.slice(KUBERNETES_PREFIX.length).split('?', 2)
  const namespaces = new URLSearchParams(query).get('namespaces') ?? ''
  let decoded = context
  try {
    decoded = decodeURIComponent(context)
  } catch {
    // keep it as typed
  }
  return { context: decoded, namespaces }
}

export function clusterUrl(context: string, namespaces: string): string {
  const names = splitNames(namespaces)
  const query = names.length > 0 ? `?namespaces=${names.join(',')}` : ''
  return `${KUBERNETES_PREFIX}${encodeURIComponent(context)}${query}`
}

const AWS_PREFIX = 'aws://'
const REGION_PATTERN = /^[a-z]{2,4}(-[a-z]{2,12}){1,2}-\d{1,2}$/
const BUCKET_PATTERN = /^[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]$/

/** Split an aws://<profile>?regions=a,b&buckets=c,d URL into its parts. */
export function parseAwsUrl(url: string): { profile: string; regions: string; buckets: string } {
  if (!url.startsWith(AWS_PREFIX)) return { profile: '', regions: '', buckets: '' }
  const [profile = '', query = ''] = url.slice(AWS_PREFIX.length).split('?', 2)
  const params = new URLSearchParams(query)
  let decoded = profile
  try {
    decoded = decodeURIComponent(profile)
  } catch {
    // keep it as typed
  }
  return {
    profile: decoded,
    regions: params.get('regions') ?? '',
    buckets: params.get('buckets') ?? '',
  }
}

export function awsUrl(profile: string, regions: string, buckets: string): string {
  const query = [
    ['regions', splitNames(regions)] as const,
    ['buckets', splitNames(buckets)] as const,
  ]
    .filter(([, names]) => names.length > 0)
    .map(([key, names]) => `${key}=${names.join(',')}`)
    .join('&')
  return `${AWS_PREFIX}${encodeURIComponent(profile)}${query === '' ? '' : `?${query}`}`
}

function splitNames(value: string): string[] {
  return [
    ...new Set(
      value
        .split(',')
        .map((item) => item.trim())
        .filter(Boolean),
    ),
  ]
}

const TARGET_ID_PATTERN = /^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$/
const REMOTE_SCHEMES = new Set(['https', 'http', 'ssh', 'git'])
const SCP_LIKE_PATTERN = /^(?:[A-Za-z0-9._-]+@)?[A-Za-z0-9.-]+:(?<path>.+)$/
// eslint-disable-next-line no-control-regex -- control characters are exactly what is rejected
const CONTROL_CHARS = /[\x00-\x1f\x7f]/
// eslint-disable-next-line no-control-regex -- control characters are exactly what is rejected
const INVALID_BRANCH_CHARS = /[\x00-\x20\x7f~^:?*[\\]/

export interface TargetFormValues {
  id: string
  provider: RepositoryProvider | ''
  url: string
  defaultBranch: string
  /** Kubernetes targets: kubeconfig context and optional namespaces. */
  context: string
  namespaces: string
  /** AWS targets: profile, and optional Secrets Manager regions and S3 buckets. */
  profile: string
  regions: string
  buckets: string
}

export type TargetField =
  | 'id'
  | 'provider'
  | 'url'
  | 'default_branch'
  | 'context'
  | 'namespaces'
  | 'profile'
  | 'regions'
  | 'buckets'
export type TargetErrors = Partial<Record<TargetField, string>>

export function isLocalLocation(value: string): boolean {
  return (
    value.toLowerCase().startsWith('file://') ||
    value.startsWith('/') ||
    /^[A-Za-z]:[\\/]/.test(value) ||
    value.startsWith('\\\\')
  )
}

export function validateTargetId(value: string): string | undefined {
  if (value === '') return 'Enter an ID.'
  if (!TARGET_ID_PATTERN.test(value)) {
    return 'Use up to 128 letters, digits, ".", "_" or "-", starting with a letter or digit.'
  }
  return undefined
}

export function validateRepositoryLocation(value: string): string | undefined {
  if (value === '') return 'Enter a repository URL or path.'
  if (CONTROL_CHARS.test(value)) return 'The location must not contain control characters.'

  if (isLocalLocation(value)) {
    if (value.toLowerCase().startsWith('file://') && value.length <= 'file://'.length) {
      return 'A file URL must include a path.'
    }
    return undefined
  }

  if (/\s/.test(value)) return 'A repository URL must not contain spaces.'

  if (value.includes('://')) {
    let url: URL
    try {
      url = new URL(value)
    } catch {
      return 'Enter a valid repository URL.'
    }
    const scheme = url.protocol.replace(/:$/, '').toLowerCase()
    if (!REMOTE_SCHEMES.has(scheme)) return 'Use an https, http, ssh or git URL.'
    if (url.hostname === '') return 'The URL must include a host.'
    if (url.password !== '' || ((scheme === 'https' || scheme === 'http') && url.username !== '')) {
      return 'Do not include credentials or tokens in the URL.'
    }
    if (url.pathname.replace(/\//g, '') === '') return 'The URL must include a repository path.'
    if (url.search !== '' || url.hash !== '') {
      return 'The URL must not contain a query string or fragment.'
    }
    return undefined
  }

  const match = SCP_LIKE_PATTERN.exec(value)
  if (match === null) {
    return 'Enter a URL (https://…), an SSH address (git@host:org/repo) or an absolute path.'
  }
  if (match.groups?.path?.includes('@')) return 'Do not include credentials or tokens in the URL.'
  return undefined
}

export function validateBranch(value: string): string | undefined {
  if (value === '') return undefined // optional
  if (value.length > 255) return 'A branch name must be at most 255 characters.'
  if (INVALID_BRANCH_CHARS.test(value)) return 'The branch name contains invalid characters.'
  if (
    /^[-/.]/.test(value) ||
    /[/.]$/.test(value) ||
    value.endsWith('.lock') ||
    value.includes('..') ||
    value.includes('//') ||
    value.includes('@{') ||
    value === '@'
  ) {
    return 'Enter a valid Git branch name.'
  }
  return undefined
}

export function validateContext(value: string): string | undefined {
  if (value === '') return 'Enter a kubeconfig context, or in-cluster.'
  if (value.length > 253) return 'A context name must be at most 253 characters.'
  if (/[\s]/.test(value) || CONTROL_CHARS.test(value)) return 'A context name has no spaces.'
  return undefined
}

export function validateNamespaces(value: string): string | undefined {
  const names = splitNames(value)
  if (names.length > 100) return 'List at most 100 namespaces.'
  const bad = names.find((name) => !NAMESPACE_PATTERN.test(name))
  if (bad !== undefined) return `"${bad}" is not a valid namespace name.`
  return undefined
}

export function validateProfile(value: string): string | undefined {
  if (value === '') return 'Enter an AWS profile, or default.'
  if (value.length > 128) return 'A profile name must be at most 128 characters.'
  if (CONTROL_CHARS.test(value)) return 'A profile name has no control characters.'
  return undefined
}

function validateNames(
  value: string,
  pattern: RegExp,
  limit: number,
  noun: string,
): string | undefined {
  const names = splitNames(value)
  if (names.length > limit) return `List at most ${String(limit)} ${noun}s.`
  const bad = names.find((name) => !pattern.test(name))
  if (bad !== undefined) return `"${bad}" is not a valid ${noun} name.`
  return undefined
}

/** Validate the form; values are trimmed like the backend does. */
export function validateTarget(values: TargetFormValues): TargetErrors {
  const errors: TargetErrors = {}
  if (values.provider === 'kubernetes') {
    const id = validateTargetId(values.id.trim())
    const context = validateContext(values.context.trim())
    const namespaces = validateNamespaces(values.namespaces)
    if (id !== undefined) errors.id = id
    if (context !== undefined) errors.context = context
    if (namespaces !== undefined) errors.namespaces = namespaces
    return errors
  }
  if (values.provider === 'aws') {
    const id = validateTargetId(values.id.trim())
    const profile = validateProfile(values.profile.trim())
    const regions = validateNames(values.regions, REGION_PATTERN, 40, 'region')
    const buckets = validateNames(values.buckets, BUCKET_PATTERN, 100, 'bucket')
    if (id !== undefined) errors.id = id
    if (profile !== undefined) errors.profile = profile
    if (regions !== undefined) errors.regions = regions
    if (buckets !== undefined) errors.buckets = buckets
    return errors
  }
  const id = validateTargetId(values.id.trim())
  const url = validateRepositoryLocation(values.url.trim())
  const branch = validateBranch(values.defaultBranch.trim())
  if (id !== undefined) errors.id = id
  if (values.provider === '') errors.provider = 'Choose a provider.'
  if (url !== undefined) errors.url = url
  if (branch !== undefined) errors.default_branch = branch
  return errors
}

export function hasErrors(errors: TargetErrors): boolean {
  return Object.keys(errors).length > 0
}

/** Request body for a valid form. A blank branch is sent as null (it is optional). */
export function toRepositoryTarget(values: TargetFormValues): RepositoryTarget {
  if (values.provider === 'kubernetes') {
    return {
      id: values.id.trim(),
      provider: 'kubernetes',
      url: clusterUrl(values.context.trim(), values.namespaces),
      default_branch: null,
    }
  }
  if (values.provider === 'aws') {
    return {
      id: values.id.trim(),
      provider: 'aws',
      url: awsUrl(values.profile.trim(), values.regions, values.buckets),
      default_branch: null,
    }
  }
  const branch = values.defaultBranch.trim()
  return {
    id: values.id.trim(),
    provider: values.provider as RepositoryProvider,
    url: values.url.trim(),
    default_branch: branch === '' ? null : branch,
  }
}
