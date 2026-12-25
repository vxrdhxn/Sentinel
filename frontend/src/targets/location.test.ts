import { describe, expect, it } from 'vitest'

import type { RepositoryProvider } from '../api/types.ts'
import { locationOf } from './location.ts'

function locate(provider: RepositoryProvider, url: string, branch: string | null = null) {
  return locationOf({ id: 'x', provider, url, default_branch: branch })
}

describe('locationOf', () => {
  it('gives a repository its address and branch', () => {
    expect(locate('github', 'https://github.com/a/b.git', 'main')).toEqual({
      place: 'https://github.com/a/b.git',
      details: ['branch main'],
    })
    expect(locate('generic_git', '/srv/git/b').details).toEqual([])
  })

  it('reads a cluster address', () => {
    expect(locate('kubernetes', 'kubernetes://prod%2Feu?namespaces=payments,web')).toEqual({
      place: 'prod/eu',
      details: ['namespaces payments, web'],
    })
    expect(locate('kubernetes', 'kubernetes://prod').details).toEqual(['all listed namespaces'])
  })

  it('reads an AWS address', () => {
    expect(locate('aws', 'aws://sentinel?regions=us-east-1&buckets=a,b')).toEqual({
      place: 'sentinel',
      details: ['regions us-east-1', 'buckets a, b'],
    })
    expect(locate('aws', 'aws://sentinel').details).toEqual(['the profile’s region', 'all buckets'])
  })
})
