/** Shared Tailwind class strings for controls, so every page has the same states. */

const FOCUS = 'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent'

const MOTION = 'transition-colors duration-(--motion-quick) ease-(--motion-ease-standard)'

const FIELD = `rounded-md border border-control bg-surface text-sm text-fg ${MOTION} ${FOCUS} hover:border-fg disabled:cursor-not-allowed disabled:opacity-50 aria-invalid:border-danger`

/** Pressing moves a button down by a pixel, like a stamp meeting paper. */
const PRESS = `rounded-md font-medium ${MOTION} active:translate-y-px disabled:cursor-not-allowed disabled:not-aria-busy:opacity-50 disabled:active:translate-y-0`

const BUTTON = `${PRESS} ${FOCUS} px-3 py-1.5 text-sm`

export const inputClass = `w-full px-3 py-1.5 placeholder:text-muted read-only:bg-surface-muted ${FIELD}`

export const selectClass = `px-2 py-1.5 ${FIELD}`

export const buttonClass = `${BUTTON} border border-control bg-surface text-fg enabled:hover:border-fg enabled:hover:bg-surface-muted`

export const primaryButtonClass = `${BUTTON} border border-accent bg-accent text-accent-fg hover:bg-accent/85`

export const dangerButtonClass = `${BUTTON} border border-danger bg-danger text-danger-fg hover:bg-danger/85`

/** Links that look like large buttons, on the landing page. */
const CALL = `inline-block px-4 py-3 sm:px-6 text-base ${PRESS}`

export const callClass = `${CALL} ${FOCUS} border border-control bg-surface text-fg hover:border-fg hover:bg-surface-muted`

export const primaryCallClass = `${CALL} ${FOCUS} border border-accent bg-accent text-accent-fg hover:bg-accent/85`

/** The same two in a dark room, where the paper colours would vanish in one of the themes. */
const LIT_CALL = `${CALL} focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-lamp-bright`

export const litCallClass = `${LIT_CALL} border border-lamp-text text-lamp-bright hover:border-lamp-bright`

export const litPrimaryCallClass = `${LIT_CALL} border border-lamp-bright bg-lamp-bright text-lamp-room hover:bg-lamp-bright/85`
