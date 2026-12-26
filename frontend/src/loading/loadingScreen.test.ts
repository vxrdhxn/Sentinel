import { afterEach, beforeEach, expect, it, vi } from 'vitest'

import { finishLoading } from './loadingScreen.ts'

const loading = () => document.getElementById('loading')

beforeEach(() => {
  vi.useFakeTimers()
  document.documentElement.dataset.loading = 'true'
  document.body.innerHTML = '<div id="loading"></div><div id="root"></div>'
})

afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
  document.body.innerHTML = ''
  delete document.documentElement.dataset.loading
})

it('plays the whole intro on the landing page', () => {
  document.body.insertAdjacentHTML('beforeend', '<section class="hero"></section>')
  // The last ray is 200 ms into its 980.
  const ray = {
    animationName: 'ray-grow',
    currentTime: 200,
    effect: { getComputedTiming: () => ({ endTime: 980 }) },
  }
  const turning = { ...ray, animationName: 'burst-turn', currentTime: 0 }
  Object.assign(loading() ?? {}, { getAnimations: () => [ray, turning] })
  finishLoading()
  vi.advanceTimersByTime(700)
  expect(document.documentElement).toHaveAttribute('data-loading')
  vi.advanceTimersByTime(200)
  expect(document.documentElement).not.toHaveAttribute('data-loading')
  expect(loading()).toHaveAttribute('data-state', 'leaving')
  vi.advanceTimersByTime(1000)
  expect(loading()).not.toBeInTheDocument()
})

it('opens every other page as soon as it is there', () => {
  finishLoading()
  finishLoading()
  vi.advanceTimersByTime(1)
  expect(loading()).toHaveAttribute('data-state', 'leaving')
  vi.advanceTimersByTime(1000)
  expect(loading()).not.toBeInTheDocument()
})

it('does not animate for people who prefer less motion', () => {
  vi.stubGlobal('matchMedia', () => ({ matches: true }))
  document.body.insertAdjacentHTML('beforeend', '<section class="hero"></section>')
  finishLoading()
  vi.advanceTimersByTime(1)
  expect(loading()).not.toBeInTheDocument()
})
