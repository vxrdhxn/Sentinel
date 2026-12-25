import type { RepositoryTarget } from '../api/types.ts'
import { parseAwsUrl, parseClusterUrl } from './validation.ts'

export interface TargetLocation {
  /** Where a scan looks: a URL or path, a kubeconfig context, or an AWS profile. */
  place: string
  /** What narrows the scan down, e.g. "branch main". */
  details: string[]
}

function listed(names: string): string {
  return names.split(',').join(', ')
}

/** Reads a target's address in words, since cluster and AWS targets keep theirs in a URL. */
export function locationOf(target: RepositoryTarget): TargetLocation {
  if (target.provider === 'kubernetes') {
    const { context, namespaces } = parseClusterUrl(target.url)
    return {
      place: context,
      details: [namespaces === '' ? 'all listed namespaces' : `namespaces ${listed(namespaces)}`],
    }
  }
  if (target.provider === 'aws') {
    const { profile, regions, buckets } = parseAwsUrl(target.url)
    return {
      place: profile,
      details: [
        regions === '' ? 'the profile’s region' : `regions ${listed(regions)}`,
        buckets === '' ? 'all buckets' : `buckets ${listed(buckets)}`,
      ],
    }
  }
  return {
    place: target.url,
    details: target.default_branch == null ? [] : [`branch ${target.default_branch}`],
  }
}
