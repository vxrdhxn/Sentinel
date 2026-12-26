/** Lengths of the lines around the one that matters, as in a real file. */
export const LINE_LENGTHS = [92, 140, 210, 168, 0, 150, 236, 120]

/** The line with the credential: the picture writes it out, so it has no bar. */
export const LEAK_LINE = LINE_LENGTHS.indexOf(0)

const LINE_HEIGHT = 40

/** The middle of a line, from the top of the picture. */
export function lineAt(line: number): number {
  return 40 + line * LINE_HEIGHT
}
