/** Shared Tailwind class strings for controls, so every page has the same states. */

const FOCUS = 'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent'

const MOTION = 'transition-colors duration-(--motion-quick) ease-(--motion-ease-standard)'

const FIELD = `rounded-md border border-control bg-surface text-sm text-fg ${MOTION} ${FOCUS} hover:border-fg disabled:cursor-not-allowed disabled:opacity-50 aria-invalid:border-danger`

/** Pressing moves a button down by a pixel, like a stamp meeting paper. */
const BUTTON = `rounded-md px-3 py-1.5 text-sm font-medium ${MOTION} ${FOCUS} active:translate-y-px disabled:cursor-not-allowed disabled:not-aria-busy:opacity-50 disabled:active:translate-y-0`

export const inputClass = `w-full px-3 py-1.5 placeholder:text-muted read-only:bg-surface-muted ${FIELD}`

export const selectClass = `px-2 py-1.5 ${FIELD}`

export const buttonClass = `${BUTTON} border border-control bg-surface text-fg enabled:hover:border-fg enabled:hover:bg-surface-muted`

export const primaryButtonClass = `${BUTTON} border border-accent bg-accent text-accent-fg hover:bg-accent/85`

export const dangerButtonClass = `${BUTTON} border border-danger bg-danger text-danger-fg hover:bg-danger/85`
