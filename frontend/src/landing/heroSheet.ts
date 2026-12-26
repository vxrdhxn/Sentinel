import type { ExampleLine } from '../story/exampleFile.ts'

/**
 * What the lamp reads behind the headline: a made-up repository file, ConfigMap and S3 object,
 * one leaked value in each. On small screens the headline sits below the first lines instead of
 * beside them, so only HERO_LINES_ON_PHONES are shown there.
 */
export const HERO_LINES: readonly ExampleLine[] = [
  { text: '# payments/docker-compose.yml' },
  { text: 'api:' },
  {
    text: '  DB_PASSWORD: plum-anchor-tide',
    secret: {
      id: 'git',
      type: 'database_credential',
      value: 'plum-anchor-tide',
      replacement: '${DB_PASSWORD}',
      risk: 88,
      severity: 'critical',
    },
  },
  { text: '  CACHE_TTL: 300' },
  { text: '  image: payments:2.14' },
  { text: '  restart: unless-stopped' },
  { text: '' },
  { text: '# configmap/checkout' },
  { text: 'data:' },
  { text: '  region: eu-west-1' },
  {
    text: '  api_token: violet-harbor',
    secret: {
      id: 'kubernetes',
      type: 'api_key',
      value: 'violet-harbor',
      replacement: '${API_TOKEN}',
      risk: 57,
      severity: 'high',
    },
  },
  { text: '  retries: "5"' },
  { text: '' },
  { text: '# s3://reports/backup.env' },
  { text: 'LOG_LEVEL=info' },
  {
    text: 'SMTP_PASS=open-sesame-2019',
    secret: {
      id: 'aws',
      type: 'generic_credential',
      value: 'open-sesame-2019',
      replacement: '${SMTP_PASS}',
      risk: 60,
      severity: 'high',
    },
  },
  { text: 'TIMEOUT=30' },
  { text: '' },
]

export const HERO_LINES_ON_PHONES = 4
