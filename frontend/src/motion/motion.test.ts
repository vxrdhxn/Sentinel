import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { chooseEffectsTier, type DeviceProfile } from './effectsTier.ts'
import { onFrame, type Frame } from './frameLoop.ts'
import { applyMotionTokens, DURATION, EASING } from './tokens.ts'

describe('applyMotionTokens', () => {
  it('writes every duration and easing as a CSS property', () => {
    const root = document.createElement('div')
    applyMotionTokens(root)
    expect(root.style.getPropertyValue('--motion-quick')).toBe(`${String(DURATION.quick)}ms`)
    expect(root.style.getPropertyValue('--motion-ease-standard')).toBe(EASING.standard)
  })
})

describe('chooseEffectsTier', () => {
  const laptop: DeviceProfile = {
    reducedMotion: false,
    saveData: false,
    coarsePointer: false,
    cores: 8,
    memory: 8,
  }

  it.each<[string, Partial<DeviceProfile>, string]>([
    ['a laptop', {}, 'high'],
    ['a browser that hides its memory', { memory: undefined }, 'high'],
    ['a phone', { coarsePointer: true }, 'medium'],
    ['a four-core machine', { cores: 4 }, 'medium'],
    ['a very small machine', { memory: 2 }, 'low'],
    ['data saving', { saveData: true }, 'low'],
    ['reduced motion', { reducedMotion: true }, 'low'],
  ])('%s', (_name, changes, tier) => {
    expect(chooseEffectsTier({ ...laptop, ...changes })).toBe(tier)
  })
})

describe('onFrame', () => {
  let callbacks: FrameRequestCallback[] = []

  function runFrameAt(time: number) {
    const pending = callbacks
    callbacks = []
    pending.forEach((callback) => {
      callback(time)
    })
  }

  beforeEach(() => {
    callbacks = []
    vi.stubGlobal('requestAnimationFrame', (callback: FrameRequestCallback) =>
      callbacks.push(callback),
    )
    vi.stubGlobal('cancelAnimationFrame', () => {
      callbacks = []
    })
  })

  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('shares one browser frame between listeners and stops after the last one', () => {
    const first = vi.fn()
    const second = vi.fn()
    const removeFirst = onFrame(first)
    const removeSecond = onFrame(second)
    expect(callbacks).toHaveLength(1)

    runFrameAt(16)
    expect(first).toHaveBeenCalledOnce()
    expect(second).toHaveBeenCalledOnce()

    removeFirst()
    expect(callbacks).toHaveLength(1)
    removeSecond()
    expect(callbacks).toHaveLength(0)
  })

  it('does not jump after a pause', () => {
    const deltas: number[] = []
    const remove = onFrame(({ delta }: Frame) => deltas.push(delta))
    runFrameAt(100)
    runFrameAt(116)
    runFrameAt(9000)
    remove()
    expect(deltas).toEqual([0, 16, 50])
  })
})
