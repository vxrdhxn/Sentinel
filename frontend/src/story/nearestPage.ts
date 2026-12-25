import type { NavItem } from '../layouts/navigation.ts'

/** Typos allowed before two names count as different. */
const MAX_EDITS = 2

/** How many letters must be added, removed or changed to turn one word into the other. */
function editDistance(from: string, to: string): number {
  let previous = Array.from({ length: to.length + 1 }, (_, index) => index)
  for (const [row, letter] of Array.from(from).entries()) {
    const current = [row + 1]
    for (const [column, other] of Array.from(to).entries()) {
      const replaced = (previous[column] ?? 0) + (letter === other ? 0 : 1)
      const removed = (previous[column + 1] ?? 0) + 1
      const added = (current[column] ?? 0) + 1
      current.push(Math.min(replaced, removed, added))
    }
    previous = current
  }
  return previous[to.length] ?? 0
}

/** The page whose address is closest to a wrong one, if any is close enough to suggest. */
export function nearestPage(pathname: string, pages: readonly NavItem[]): NavItem | undefined {
  const section = pathname.split('/')[1]?.toLowerCase() ?? ''
  let nearest: NavItem | undefined
  let fewestEdits = MAX_EDITS + 1
  for (const page of pages) {
    const name = page.to.slice(1)
    const edits = editDistance(section, name)
    // Short words are always a few letters apart, so most of the name has to match too.
    if (edits < fewestEdits && edits < name.length / 2) {
      nearest = page
      fewestEdits = edits
    }
  }
  return nearest
}
