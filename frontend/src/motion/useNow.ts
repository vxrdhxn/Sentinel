import { useEffect, useState } from 'react'

const SECOND_MS = 1000

/** The current time, updated every second while `running` and the tab is visible. */
export function useNow(running: boolean): number {
  const [now, setNow] = useState(() => Date.now())

  useEffect(() => {
    if (!running) return
    const timer = setInterval(() => {
      if (!document.hidden) setNow(Date.now())
    }, SECOND_MS)
    return () => {
      clearInterval(timer)
    }
  }, [running])

  return now
}
