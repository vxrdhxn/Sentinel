/** Shared Tailwind class strings for controls, so every page has the same states. */

const FOCUS =
  'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent-ink'

const MOTION =
  'transition-[color,background-color,border-color,box-shadow,translate,scale] duration-(--motion-quick) ease-(--motion-ease-standard)'

const FIELD = `rounded-md border border-control bg-surface text-sm text-fg ${MOTION} ${FOCUS} hover:border-fg disabled:cursor-not-allowed disabled:opacity-50 aria-invalid:border-danger`

/** Every button gives way a little when pressed. */
const PRESS = `font-medium ${MOTION} active:not-disabled:scale-96 disabled:cursor-not-allowed disabled:not-aria-busy:opacity-50`

const BUTTON = `${PRESS} ${FOCUS} px-4 py-1.5 text-sm`

export const inputClass = `w-full px-3 py-1.5 placeholder:text-muted read-only:bg-surface-muted ${FIELD}`

export const selectClass = `px-2 py-1.5 ${FIELD}`

export const buttonClass = `${BUTTON} rounded-(--button-radius) border border-border bg-surface-muted text-fg enabled:hover:border-control`

export const primaryButtonClass = `${BUTTON} rounded-(--primary-radius) border border-accent bg-accent text-accent-fg hover:bg-accent/85`

export const dangerButtonClass = `${BUTTON} rounded-(--primary-radius) border border-danger bg-danger text-danger-fg hover:bg-danger/85`

/** Links that look like large buttons, on the landing page. */
const CALL = `inline-block px-5 py-3 sm:px-7 text-base ${PRESS}`

export const callClass = `${CALL} ${FOCUS} rounded-full border border-transparent bg-surface-muted text-fg hover:bg-fg hover:text-bg`

export const primaryCallClass = `${CALL} ${FOCUS} rounded-sm border border-accent bg-accent text-accent-fg hover:bg-accent/85`
