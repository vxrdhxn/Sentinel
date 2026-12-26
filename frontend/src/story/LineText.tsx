import type { ExampleLine } from './exampleFile.ts'
import type { SecretState } from './inspection.ts'

interface LineTextProps {
  line: ExampleLine
  state: SecretState | undefined
}

/** A line of the file. A credential is its own element, so it can glow or be replaced. */
export function LineText({ line, state }: LineTextProps) {
  if (!line.secret) return line.text
  const { value, replacement } = line.secret
  const fixed = state === 'rotated' || state === 'verified'
  return (
    <>
      {line.text.replace(value, '')}
      <span key={String(fixed)} className="sheet-value" data-state={state}>
        {fixed ? replacement : value}
      </span>
    </>
  )
}
