import { Burst } from './Burst.tsx'

export function Logo() {
  return (
    <span className="inline-flex items-center gap-1.5 font-display text-xl font-semibold tracking-tighter">
      <Burst className="logo-burst size-5" />
      Sentinel
    </span>
  )
}
