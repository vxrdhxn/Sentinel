import type { SecretType, Severity } from '../api/types.ts'

export interface ExampleSecret {
  id: string
  type: SecretType
  /** Exactly as it appears in its line. */
  value: string
  /** What the line reads after the fix: a reference that is filled in at runtime. */
  replacement: string
  risk: number
  severity: Severity
}

export interface ExampleLine {
  text: string
  secret?: ExampleSecret
}

export const EXAMPLE_FILE_NAME = 'docker-compose.yml'

/**
 * A made-up file for signed-out visitors, who have no findings of their own. The values are
 * fake (the AWS key is the one in Amazon's documentation). The scores are what Sentinel's
 * risk scorer gives these types in a public repository's deployment file; the refund
 * passphrase is scored at 50% confidence, the others at 100%.
 */
export const EXAMPLE_LINES: readonly ExampleLine[] = [
  { text: 'services:' },
  { text: '  payments:' },
  { text: '    image: payments:2.14' },
  { text: '    environment:' },
  { text: '      DB_HOST: db.internal' },
  {
    text: '      DB_PASSWORD: plum-anchor-tide',
    secret: {
      id: 'database',
      type: 'database_credential',
      value: 'plum-anchor-tide',
      replacement: '${DB_PASSWORD}',
      risk: 88,
      severity: 'critical',
    },
  },
  { text: '      CACHE_TTL: 300' },
  {
    text: '      AWS_KEY_ID: AKIAIOSFODNN7EXAMPLE',
    secret: {
      id: 'cloud',
      type: 'cloud_credential',
      value: 'AKIAIOSFODNN7EXAMPLE',
      replacement: '${AWS_KEY_ID}',
      risk: 90,
      severity: 'critical',
    },
  },
  { text: '      REGION: eu-west-1' },
  { text: '      RETRY_LIMIT: 5' },
  {
    text: '      REFUND_PASS: open-sesame-2019',
    secret: {
      id: 'refund',
      type: 'generic_credential',
      value: 'open-sesame-2019',
      replacement: '${REFUND_PASS}',
      risk: 65,
      severity: 'high',
    },
  },
  { text: '    ports:' },
  { text: '      - "8080:8080"' },
  { text: '    restart: unless-stopped' },
]
