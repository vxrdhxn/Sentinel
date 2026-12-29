/** Outlines on a grid of 20 by 20. */
const ICONS = {
  dashboard: 'M3 3h6v8H3zM11 3h6v4h-6zM11 9h6v8h-6zM3 13h6v4H3z',
  targets: 'M10 3a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM10 7a3 3 0 1 0 0 6 3 3 0 0 0 0-6z',
  scans: 'M3 7V3h4M13 3h4v4M17 13v4h-4M7 17H3v-4M3 10h14',
  findings: 'M10 3l7.5 13.5h-15zM10 8v4M10 14v.5',
  governance: 'M10 2.5l6 2.3V9.5c0 4-2.6 6.5-6 8-3.4-1.5-6-4-6-8V4.8z',
  rules: 'M4 5h12M4 10h12M4 15h7',
  keys: 'M6.5 10.5a3 3 0 1 0 0 6 3 3 0 0 0 0-6zM8.7 11.3L16 4M13 7l2.5 2.5',
  webhooks: 'M7.5 5.5L3 10l4.5 4.5M12.5 5.5L17 10l-4.5 4.5',
  team: 'M7.5 4a2.75 2.75 0 1 0 0 5.5 2.75 2.75 0 0 0 0-5.5zM2.5 16.5c0-3 2.2-4.75 5-4.75s5 1.75 5 4.75M13 4.5a2.5 2.5 0 0 1 0 4.75M14.5 12c1.9.6 3 2.2 3 4.5',
  settings: 'M3 6h7M14 6h3M12 4v4M3 14h3M10 14h7M8 12v4',
} as const

export type IconName = keyof typeof ICONS

/** The picture of a page in the rail, on a tile that is green where one is. */
export function NavIcon({ name }: { name: IconName }) {
  return (
    <span aria-hidden="true" className="rail-tile">
      <svg viewBox="0 0 20 20">
        <path d={ICONS[name]} />
      </svg>
    </span>
  )
}
