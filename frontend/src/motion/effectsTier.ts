import { useSyncExternalStore } from 'react'

/**
 * How much the device should be asked to draw.
 * high: every effect. medium: fewer moving parts. low: the designed still version.
 */
export type EffectsTier = 'high' | 'medium' | 'low'

export interface DeviceProfile {
  reducedMotion: boolean
  saveData: boolean
  coarsePointer: boolean
  /** Logical processor cores. */
  cores: number
  /** Gigabytes, where the browser reports it (Chromium only). */
  memory: number | undefined
}

const REDUCED_MOTION = '(prefers-reduced-motion: reduce)'
const COARSE_POINTER = '(pointer: coarse)'
const ASSUMED_CORES = 4

export function chooseEffectsTier(device: DeviceProfile): EffectsTier {
  const memory = device.memory ?? Infinity
  if (device.reducedMotion || device.saveData || device.cores <= 2 || memory <= 2) return 'low'
  if (device.coarsePointer || device.cores <= 4 || memory <= 4) return 'medium'
  return 'high'
}

function matches(query: string): boolean {
  return typeof window.matchMedia === 'function' && window.matchMedia(query).matches
}

/** Properties that only some browsers have. */
interface NavigatorHints {
  deviceMemory?: number
  connection?: { saveData?: boolean }
}

function readTier(): EffectsTier {
  const hints = navigator as Navigator & NavigatorHints
  return chooseEffectsTier({
    reducedMotion: matches(REDUCED_MOTION),
    saveData: hints.connection?.saveData === true,
    coarsePointer: matches(COARSE_POINTER),
    cores: navigator.hardwareConcurrency || ASSUMED_CORES,
    memory: hints.deviceMemory,
  })
}

function subscribe(onChange: () => void): () => void {
  if (typeof window.matchMedia !== 'function') return () => undefined
  const queries = [REDUCED_MOTION, COARSE_POINTER].map((query) => window.matchMedia(query))
  queries.forEach((query) => {
    query.addEventListener('change', onChange)
  })
  return () => {
    queries.forEach((query) => {
      query.removeEventListener('change', onChange)
    })
  }
}

/** The current tier; updates when the user turns reduced motion on or off. */
export function useEffectsTier(): EffectsTier {
  return useSyncExternalStore(subscribe, readTier)
}
