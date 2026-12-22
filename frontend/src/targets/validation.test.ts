/** Mirrors the backend RepositoryTarget validation (tests/targets/test_models.py). */
import { describe, expect, it } from 'vitest'

import {
  isLocalLocation,
  parseAwsUrl,
  parseClusterUrl,
  toRepositoryTarget,
  validateBranch,
  validateRepositoryLocation,
  validateTarget,
  validateTargetId,
} from './validation.ts'

describe('validateTargetId', () => {
  it.each(['repo-a', 'Repo_1', 'a', 'org.repo-2', 'x'.repeat(128)])('accepts %s', (id) => {
    expect(validateTargetId(id)).toBeUndefined()
  })

  it.each(['', '-repo', '.hidden', 'repo/a', '../etc', 'repo a', 'repo;drop', 'x'.repeat(129)])(
    'rejects %j',
    (id) => {
      expect(validateTargetId(id)).toBeDefined()
    },
  )
})

describe('validateRepositoryLocation', () => {
  it.each([
    'https://github.com/org/repo.git',
    'https://gitlab.com/group/sub/repo',
    'git@bitbucket.org:team/repo.git',
    'ssh://git@git.example.com:2222/repo.git',
    'git://example.com/repo.git',
    '/srv/git/repo',
    '/home/first last/repo',
    'C:\\repos\\project',
    'C:\\Users\\first last\\repos\\project',
    'file:///srv/git/repo',
  ])('accepts %s', (url) => {
    expect(validateRepositoryLocation(url)).toBeUndefined()
  })

  it.each([
    ['', 'Enter a repository URL or path.'],
    ['not a url', 'A repository URL must not contain spaces.'],
    [
      'relative/path/repo',
      'Enter a URL (https://…), an SSH address (git@host:org/repo) or an absolute path.',
    ],
    ['ftp://example.com/repo.git', 'Use an https, http, ssh or git URL.'],
    ['https://github.com', 'The URL must include a repository path.'],
    ['https://github.com/', 'The URL must include a repository path.'],
    [
      'https://github.com/org/repo?ref=main',
      'The URL must not contain a query string or fragment.',
    ],
    ['https://github.com/org/repo#readme', 'The URL must not contain a query string or fragment.'],
    ['https://github.com/org/my repo', 'A repository URL must not contain spaces.'],
    ['/srv/git/repo\u0000', 'The location must not contain control characters.'],
  ])('rejects %j', (url, message) => {
    expect(validateRepositoryLocation(url)).toBe(message)
  })

  it.each([
    'https://ghp_abcdef123456@github.com/org/repo.git',
    'https://user:password@github.com/org/repo.git',
    'http://oauth2:glpat-token@gitlab.com/group/repo.git',
    'ssh://git:secret@git.example.com/repo.git',
    'user:token@github.com:org/repo.git',
  ])('rejects credentials in %s', (url) => {
    expect(validateRepositoryLocation(url)).toBe('Do not include credentials or tokens in the URL.')
  })

  it('detects local locations', () => {
    expect(isLocalLocation('/srv/repo')).toBe(true)
    expect(isLocalLocation('D:/repo')).toBe(true)
    expect(isLocalLocation('\\\\server\\share\\repo')).toBe(true)
    expect(isLocalLocation('https://github.com/a/b')).toBe(false)
  })
})

describe('validateBranch', () => {
  it.each(['', 'main', 'release/1.0', 'feature/abc-123', 'v2'])('accepts %j', (branch) => {
    expect(validateBranch(branch)).toBeUndefined()
  })

  it.each([
    'has space',
    '-leading',
    'trailing/',
    'a..b',
    'x.lock',
    'a~b',
    'a:b',
    '@',
    'a//b',
    'x'.repeat(256),
  ])('rejects %j', (branch) => {
    expect(validateBranch(branch)).toBeDefined()
  })
})

const NO_AWS = { profile: '', regions: '', buckets: '' }
const NO_CLUSTER = { context: '', namespaces: '', ...NO_AWS }

describe('validateTarget', () => {
  it('returns no errors for valid input, after trimming', () => {
    expect(
      validateTarget({
        id: ' repo ',
        provider: 'github',
        url: ' https://github.com/a/b ',
        defaultBranch: ' main ',
        ...NO_CLUSTER,
      }),
    ).toEqual({})
  })

  it('reports each invalid field', () => {
    expect(
      Object.keys(
        validateTarget({ ...NO_CLUSTER, id: '', provider: '', url: '', defaultBranch: 'a..b' }),
      ),
    ).toEqual(['id', 'provider', 'url', 'default_branch'])
  })

  it('builds the request body', () => {
    expect(
      toRepositoryTarget({
        ...NO_CLUSTER,
        id: ' r ',
        provider: 'gitlab',
        url: ' /srv/r ',
        defaultBranch: ' ',
      }),
    ).toEqual({ id: 'r', provider: 'gitlab', url: '/srv/r', default_branch: null })
  })
})

describe('Kubernetes targets', () => {
  const cluster = {
    id: 'prod',
    provider: 'kubernetes' as const,
    url: '',
    defaultBranch: '',
    context: 'arn:aws:eks:us-east-1:1:cluster/prod',
    namespaces: ' payments, web,payments ',
    ...NO_AWS,
  }

  it('builds a kubernetes:// URL with an encoded context and namespaces', () => {
    expect(toRepositoryTarget(cluster)).toEqual({
      id: 'prod',
      provider: 'kubernetes',
      url: 'kubernetes://arn%3Aaws%3Aeks%3Aus-east-1%3A1%3Acluster%2Fprod?namespaces=payments,web',
      default_branch: null,
    })
  })

  it('reads a URL back into context and namespaces', () => {
    expect(parseClusterUrl(toRepositoryTarget(cluster).url)).toEqual({
      context: 'arn:aws:eks:us-east-1:1:cluster/prod',
      namespaces: 'payments,web',
    })
  })

  it('validates the context and namespaces instead of a URL', () => {
    expect(validateTarget(cluster)).toEqual({})
    expect(validateTarget({ ...cluster, context: '', namespaces: 'Bad_NS' })).toEqual({
      context: 'Enter a kubeconfig context, or in-cluster.',
      namespaces: '"Bad_NS" is not a valid namespace name.',
    })
  })
})

describe('AWS targets', () => {
  const account = {
    ...NO_CLUSTER,
    id: 'prod-aws',
    provider: 'aws' as const,
    url: '',
    defaultBranch: '',
    profile: 'security audit',
    regions: 'us-east-1, eu-west-1',
    buckets: '',
  }

  it('builds an aws:// URL and reads it back', () => {
    const target = toRepositoryTarget(account)
    expect(target).toEqual({
      id: 'prod-aws',
      provider: 'aws',
      url: 'aws://security%20audit?regions=us-east-1,eu-west-1',
      default_branch: null,
    })
    expect(parseAwsUrl(target.url)).toEqual({
      profile: 'security audit',
      regions: 'us-east-1,eu-west-1',
      buckets: '',
    })
  })

  it('validates the profile, regions and buckets instead of a URL', () => {
    expect(validateTarget(account)).toEqual({})
    expect(
      validateTarget({ ...account, profile: '', regions: 'Virginia', buckets: 'Bad_Bucket' }),
    ).toEqual({
      profile: 'Enter an AWS profile, or default.',
      regions: '"Virginia" is not a valid region name.',
      buckets: '"Bad_Bucket" is not a valid bucket name.',
    })
  })
})
