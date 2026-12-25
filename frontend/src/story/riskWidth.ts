/** Archivo's narrowest and widest letterforms, on its variable `wdth` axis. */
const NARROWEST = 62
const WIDEST = 125

/** Wider letters mean a higher risk score (0 to 100). For `font-variation-settings`. */
export function riskWidth(score: number): string {
  const share = Math.min(Math.max(score, 0), 100) / 100
  return `'wdth' ${String(Math.round(NARROWEST + share * (WIDEST - NARROWEST)))}`
}
