import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import App from './App.tsx'
import { resolveApiBaseUrl } from './config.ts'

describe('App', () => {
  it('renders the Sentinel placeholder page', () => {
    render(<App />)

    expect(screen.getByRole('heading', { level: 1, name: 'Sentinel' })).toBeInTheDocument()
    expect(screen.getByText(/secret discovery/i)).toBeInTheDocument()
  })
})

describe('resolveApiBaseUrl', () => {
  it('falls back to the local backend when unset or blank', () => {
    expect(resolveApiBaseUrl(undefined)).toBe('http://localhost:8000')
    expect(resolveApiBaseUrl('   ')).toBe('http://localhost:8000')
  })

  it('strips trailing slashes', () => {
    expect(resolveApiBaseUrl('https://api.example.com//')).toBe('https://api.example.com')
  })
})
