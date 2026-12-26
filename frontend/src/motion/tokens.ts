/**
 * Every duration, easing and stagger in the app. Components never use their own numbers:
 * JavaScript imports these, and CSS reads the --motion-* properties written from them.
 */

/** Milliseconds. */
export const DURATION = {
  /** Press feedback and leaving content. */
  press: 100,
  /** Hover, focus and colour changes. */
  quick: 160,
  /** Items moving or changing value. */
  base: 220,
  /** Page changes in tools. */
  slow: 280,
  /** An element carried from one page into the next. */
  carry: 480,
  /** The loading screen opening into the first page. */
  reveal: 700,
  /** The first screen of the landing page taking its place. */
  enter: 1100,
  /** One pass of the lamp. Story screens and progress only. */
  sweep: 900,
} as const

export const EASING = {
  /** Leaves at once and settles exactly: the default. */
  standard: 'cubic-bezier(0.2, 0, 0, 1)',
  exit: 'cubic-bezier(0.4, 0, 1, 1)',
  /** Eases off slowly, for whole pages and wheels of cards. */
  glide: 'cubic-bezier(0.62, 0.05, 0.01, 0.99)',
} as const

/** Milliseconds between neighbouring items that move together. */
export const STAGGER = {
  rows: 24,
  lines: 70,
} as const

/**
 * How closely something follows its goal: the milliseconds it takes to close about two
 * thirds of the gap. Smaller is tighter.
 */
export const FOLLOW = {
  /** Held by the user. */
  held: 45,
  /** Travelling on its own. */
  gliding: 240,
} as const

/** Make the tokens available to CSS, as --motion-<duration> and --motion-ease-<easing>. */
export function applyMotionTokens(root: HTMLElement): void {
  for (const [name, milliseconds] of Object.entries(DURATION)) {
    root.style.setProperty(`--motion-${name}`, `${String(milliseconds)}ms`)
  }
  for (const [name, curve] of Object.entries(EASING)) {
    root.style.setProperty(`--motion-ease-${name}`, curve)
  }
}
