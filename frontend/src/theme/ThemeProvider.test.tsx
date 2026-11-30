import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { THEME_STORAGE_KEY, ThemeProvider } from './ThemeProvider.tsx'
import { ThemeToggle } from './ThemeToggle.tsx'

function mockSystemTheme(dark: boolean) {
  vi.stubGlobal(
    'matchMedia',
    vi.fn((query: string) => ({
      matches: dark,
      media: query,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
    })),
  )
}

function renderToggle() {
  return render(
    <ThemeProvider>
      <ThemeToggle />
    </ThemeProvider>,
  )
}

beforeEach(() => {
  window.localStorage.clear()
  delete document.documentElement.dataset.theme
})

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('ThemeProvider', () => {
  it('follows the system theme by default', () => {
    mockSystemTheme(true)

    renderToggle()

    expect(screen.getByRole('combobox', { name: 'Theme' })).toHaveValue('system')
    expect(document.documentElement.dataset.theme).toBe('dark')
  })

  it('applies and persists an explicit choice', async () => {
    mockSystemTheme(true)
    renderToggle()

    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Theme' }), 'light')

    expect(document.documentElement.dataset.theme).toBe('light')
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe('light')
  })

  it('restores a stored preference', () => {
    mockSystemTheme(false)
    window.localStorage.setItem(THEME_STORAGE_KEY, 'dark')

    renderToggle()

    expect(screen.getByRole('combobox', { name: 'Theme' })).toHaveValue('dark')
    expect(document.documentElement.dataset.theme).toBe('dark')
  })

  it('ignores invalid stored values', () => {
    mockSystemTheme(false)
    window.localStorage.setItem(THEME_STORAGE_KEY, 'neon')

    renderToggle()

    expect(screen.getByRole('combobox', { name: 'Theme' })).toHaveValue('system')
    expect(document.documentElement.dataset.theme).toBe('light')
  })

  it('works when storage is unavailable', () => {
    mockSystemTheme(false)
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new Error('blocked')
    })
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new Error('blocked')
    })

    renderToggle()

    expect(document.documentElement.dataset.theme).toBe('light')
  })
})
