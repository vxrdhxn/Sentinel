import { useRef } from 'react'
import { useViewTransitionState } from 'react-router'

import type { Finding } from '../api/types.ts'
import { SeverityBadge, StatusBadge } from '../components/Badge.tsx'
import { useRowMotion } from '../motion/useRowMotion.ts'
import { Link } from '../navigation/links.tsx'
import { usePageNavigate } from '../navigation/transitions.ts'
import { riskWidth } from '../story/riskWidth.ts'
import { formatDate, formatLocation, formatRiskScore } from './format.ts'
import { standingOf, verificationNote } from './verification.ts'

const COLUMNS = ['Severity', 'Risk score', 'Location', 'Target', 'Status', 'Discovered']

function FindingRow({ finding }: { finding: Finding }) {
  const navigate = usePageNavigate()
  const path = `/findings/${finding.id}`
  // Only the row being opened, or returned to, shares its name with the detail page's title.
  const carried = useViewTransitionState(path)
  const standing = standingOf(finding)
  const note = verificationNote(finding)

  return (
    <tr
      role="row"
      data-row={finding.id}
      data-standing={standing}
      onClick={(event) => {
        // The link in the row has already handled its own click.
        if (event.defaultPrevented) return
        navigate(path)
      }}
      className="ruled-row finding-row"
    >
      <td role="cell" className="finding-severity">
        <SeverityBadge severity={finding.severity} quiet={standing !== 'exposed'} />
      </td>
      <td
        role="cell"
        className="ruled-figure finding-risk"
        style={{ fontVariationSettings: riskWidth(finding.risk_score ?? 0) }}
      >
        {formatRiskScore(finding.risk_score)}
      </td>
      <td role="cell" className="finding-location">
        {/* The link keeps rows reachable by keyboard and screen readers. */}
        <Link
          to={path}
          className="ruled-link finding-link"
          style={carried ? { viewTransitionName: 'opened-title' } : undefined}
        >
          {formatLocation(finding)}
        </Link>
      </td>
      <td role="cell" className="finding-target">
        {finding.repository}
      </td>
      <td role="cell" className="finding-status">
        <StatusBadge status={finding.status} proven={standing === 'proven'} />
        {note !== null && <span className="finding-note">{note}</span>}
      </td>
      <td role="cell" className="finding-date">
        {formatDate(finding.created_at)}
      </td>
    </tr>
  )
}

interface FindingsTableProps {
  findings: Finding[]
  /** Newer results are on the way; these stay readable meanwhile. */
  updating: boolean
}

/**
 * The findings as lines on a sheet. An orange mark in the margin means still exposed; a green
 * thread means a rescan proved it gone. Small screens stack each row, and the explicit roles
 * keep it a table for screen readers there.
 */
export function FindingsTable({ findings, updating }: FindingsTableProps) {
  const bodyRef = useRef<HTMLTableSectionElement>(null)
  useRowMotion(bodyRef, findings)

  return (
    <div className="ruled-frame">
      <div aria-hidden="true" className={`h-0.5 text-fg ${updating ? 'lamp-track' : ''}`} />
      <table role="table" className="ruled-table">
        <caption className="sr-only">Findings</caption>
        <thead role="rowgroup">
          <tr role="row">
            {COLUMNS.map((column) => (
              <th
                key={column}
                role="columnheader"
                scope="col"
                data-numeric={column === 'Risk score'}
              >
                {column}
              </th>
            ))}
          </tr>
        </thead>
        <tbody ref={bodyRef} role="rowgroup">
          {findings.map((finding) => (
            <FindingRow key={finding.id} finding={finding} />
          ))}
        </tbody>
      </table>
    </div>
  )
}
