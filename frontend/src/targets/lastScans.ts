import type { ScanStatus } from '../api/types.ts'

/** The most scans the API returns at once. */
export const RECENT_SCAN_LIMIT = 200

/** Each target's latest scan, from a list that comes newest first. */
export function lastScanByTarget(scans: ScanStatus[]): Map<string, ScanStatus> {
  const latest = new Map<string, ScanStatus>()
  for (const scan of scans) {
    if (!latest.has(scan.target_id)) latest.set(scan.target_id, scan)
  }
  return latest
}
