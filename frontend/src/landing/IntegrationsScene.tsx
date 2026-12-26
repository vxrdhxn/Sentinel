import { useState, type CSSProperties } from 'react'

import { Choice } from '../story/Choice.tsx'

type Way = 'push' | 'ci' | 'webhook' | 'python'

interface Example {
  label: string
  text: string
  code: string
}

/** Real commands and payloads, from README.md. The project and its finding are made up. */
const EXAMPLES: Record<Way, Example> = {
  push: {
    label: 'Pull request',
    text: 'Pushes and pull requests on GitHub, GitLab and Bitbucket start a scan. The result is a status on the commit, which you can require before merging.',
    code: `sentinel/secrets   pending
Scanning for secrets…

sentinel/secrets   failure
1 open secret of high severity or above

After the fix:

sentinel/secrets   success
No secrets found`,
  },
  ci: {
    label: 'CI job',
    text: 'One Python file with no dependencies starts a scan, waits, and fails the job. There are ready-made steps for GitHub Actions, GitLab CI and Jenkins.',
    code: `$ python sentinel.py scan payments-service --fail-on high

Open findings at or above high: 1 (1 critical, 0 high)
Failing: 1 open finding(s) at or above high`,
  },
  webhook: {
    label: 'Webhook',
    text: 'Tell chat, tickets or anything else that a scan has finished. Each call is signed, and never carries a secret.',
    code: `POST /hooks/sentinel
X-Sentinel-Event: scan.completed

{
  "event": "scan.completed",
  "scan": {
    "target_id": "payments-service",
    "status": "completed",
    "finding_count": 1
  }
}`,
  },
  python: {
    label: 'Python',
    text: 'The SDK covers targets, scans, findings and governance. For other languages, the REST API is described with OpenAPI.',
    code: `with SentinelClient.from_env() as sentinel:
    scan = sentinel.scans.start("payments-service")
    sentinel.scans.wait(scan.id)
    for finding in sentinel.findings.iter():
        print(finding.severity, finding.location)`,
  },
}

const WAYS = (Object.keys(EXAMPLES) as Way[]).map((value) => ({
  value,
  label: EXAMPLES[value].label,
}))

/** Code whose long lines wrap, and carry on a little further in than they started. */
function CodeLines({ code }: { code: string }) {
  return code.split('\n').map((line, index) => {
    const indent = line.length - line.trimStart().length
    return (
      <span key={index} className="snippet-line" style={{ '--indent': indent } as CSSProperties}>
        {`${line}\n`}
      </span>
    )
  })
}

/** The ways into Sentinel that are not its own screens. */
export function IntegrationsScene() {
  const [way, setWay] = useState<Way>('push')
  const example = EXAMPLES[way]

  return (
    <section
      aria-labelledby="integrations-heading"
      className="@container border-t border-border px-gutter py-section"
    >
      <div className="grid gap-10 @3xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <div className="min-w-0 @3xl:order-last">
          <h2 id="integrations-heading" className="text-headline font-semibold tracking-tight">
            It speaks up where you work.
          </h2>
          <div className="mt-6">
            <Choice legend="Connect it through" options={WAYS} value={way} onChange={setWay} />
          </div>
          <p aria-live="polite" className="mt-6 max-w-prose text-muted @3xl:min-h-28">
            {example.text}
          </p>
        </div>
        <pre
          key={way}
          aria-label={`${example.label} example`}
          className="snippet min-w-0 bg-lamp-room text-sm text-lamp-bright"
        >
          <code>
            <CodeLines code={example.code} />
          </code>
        </pre>
      </div>
    </section>
  )
}
